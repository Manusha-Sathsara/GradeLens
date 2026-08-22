"""Analytics, What-If simulator, cohort leaderboard, early warning, and Senate CSV export."""
import csv
import io
from collections import defaultdict
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.security import sanitize_csv_row
from models.database_models import Module, Result, Student
from models.schemas import (
    AtRiskStudentItem,
    LeaderboardEntry,
    LeaderboardResponse,
    ModuleDifficultyStats,
    WhatIfOverrideItem,
    WhatIfRequest,
    WhatIfResponse,
)
from services.gpa_calculator import (
    EXCLUDED_STATUSES,
    GradeRecord,
    evaluate_gpa_records,
    is_non_gpa_module,
    load_student_grade_records,
    normalize_grade,
    resolve_effective_grade,
)


def simulate_what_if_records(
    baseline_records: List[GradeRecord],
    overrides: List[WhatIfOverrideItem],
    *,
    module_catalog: Optional[Dict[str, Module]] = None,
    index_number: str = "",
    degree_program_code: str = "BScHons_IS",
    batch_year: int = 2022,
) -> WhatIfResponse:
    """Pure What-If GPA simulation over GradeRecord objects and overrides."""
    baseline_summary, _ = evaluate_gpa_records(
        baseline_records,
        index_number=index_number,
        degree_program_code=degree_program_code,
        batch_year=batch_year,
    )

    by_code: Dict[str, GradeRecord] = {
        rec.module_code.strip().upper(): rec for rec in baseline_records
    }
    applied: List[Dict] = []
    catalog = module_catalog or {}

    for ov in overrides:
        code = ov.module_code.strip().upper()
        target_grade = normalize_grade(ov.target_grade)
        # Validate grade and repeat cap rules immediately
        attempt_num = 2 if ov.is_repeat else 1
        eff_grade, eff_gp, is_capped = resolve_effective_grade(
            target_grade, attempt_num, "PUBLISHED"
        )

        if code in by_code:
            existing = by_code[code]
            next_attempt = 2 if ov.is_repeat else existing.attempt_number
            eff_grade, eff_gp, is_capped = resolve_effective_grade(
                target_grade, next_attempt, "PUBLISHED"
            )
            by_code[code] = GradeRecord(
                module_code=existing.module_code,
                module_name=existing.module_name,
                credits=existing.credits,
                semester=existing.semester,
                category=existing.category,
                is_gpa=existing.is_gpa,
                grade=target_grade,
                attempt_number=next_attempt,
                status="PUBLISHED",
            )
            applied.append(
                {
                    "module_code": code,
                    "previous_grade": existing.grade,
                    "target_grade": target_grade,
                    "effective_grade": eff_grade,
                    "effective_grade_point": eff_gp,
                    "is_repeat_capped": is_capped,
                    "action": "updated",
                }
            )
        elif code in catalog:
            mod = catalog[code]
            by_code[code] = GradeRecord(
                module_code=mod.code,
                module_name=mod.name,
                credits=mod.credits,
                semester=mod.semester,
                category=mod.category,
                is_gpa=mod.is_gpa,
                grade=target_grade,
                attempt_number=attempt_num,
                status="PUBLISHED",
            )
            applied.append(
                {
                    "module_code": code,
                    "previous_grade": None,
                    "target_grade": target_grade,
                    "effective_grade": eff_grade,
                    "effective_grade_point": eff_gp,
                    "is_repeat_capped": is_capped,
                    "action": "added",
                }
            )
        else:
            raise ValueError(f"Unknown module code '{code}' in What-If simulation")

    projected_summary, _ = evaluate_gpa_records(
        list(by_code.values()),
        index_number=index_number,
        degree_program_code=degree_program_code,
        batch_year=batch_year,
    )

    return WhatIfResponse(
        baseline_cgpa=baseline_summary.cgpa,
        projected_cgpa=projected_summary.cgpa,
        baseline_weighted_fgpa=baseline_summary.weighted_fgpa,
        projected_weighted_fgpa=projected_summary.weighted_fgpa,
        baseline_normalized_fgpa=baseline_summary.normalized_fgpa,
        projected_normalized_fgpa=projected_summary.normalized_fgpa,
        projected_award_class=projected_summary.award_class,
        cgpa_delta=round(projected_summary.cgpa - baseline_summary.cgpa, 2),
        projected_fgpa_delta=round(
            projected_summary.weighted_fgpa - baseline_summary.weighted_fgpa, 2
        ),
        applied_overrides=applied,
    )


def simulate_what_if(
    db: Session,
    student_id: int,
    request: WhatIfRequest,
) -> WhatIfResponse:
    """Run What-If grade simulation for a persisted student."""
    student = db.get(Student, student_id)
    if student is None:
        raise ValueError(f"Student with id {student_id} not found")

    baseline_records = load_student_grade_records(db, student_id)
    codes_needed = [ov.module_code.strip().upper() for ov in request.overrides]
    catalog: Dict[str, Module] = {}
    if codes_needed:
        mods = db.scalars(select(Module).where(Module.code.in_(codes_needed))).all()
        catalog = {m.code.upper(): m for m in mods}

    return simulate_what_if_records(
        baseline_records,
        request.overrides,
        module_catalog=catalog,
        index_number=student.index_number,
        degree_program_code=student.degree_program_code,
        batch_year=student.batch_year,
    )


def _fetch_cohort_records(
    db: Session,
    *,
    batch_year: Optional[int] = None,
    degree_program_code: Optional[str] = None,
):
    """
    Single-query aggregated loader for cohort analytics and leaderboard.
    Explicitly avoids selecting student PII (full_name, initials, university_email).
    """
    stmt = (
        select(
            Student.id,
            Student.index_number,
            Student.full_name,
            Student.initials,
            Student.degree_program_code,
            Student.batch_year,
            Student.leaderboard_opt_in,
            Student.leaderboard_alias,
            Result.grade,
            Result.semester,
            Result.attempt_number,
            Result.status,
            Module.code,
            Module.name,
            Module.credits,
            Module.category,
            Module.is_gpa,
        )
        .join(Result, Result.student_id == Student.id)
        .join(Module, Module.id == Result.module_id)
        .where(Student.is_enrolled.is_(True))
    )

    if batch_year is not None:
        stmt = stmt.where(Student.batch_year == batch_year)
    if degree_program_code:
        stmt = stmt.where(Student.degree_program_code == degree_program_code)

    rows = db.execute(stmt).all()

    grouped: Dict[int, Dict] = {}
    for row in rows:
        sid = row.id
        if sid not in grouped:
            grouped[sid] = {
                "student_id": sid,
                "index_number": row.index_number,
                "full_name": row.full_name,
                "initials": row.initials,
                "degree_program_code": row.degree_program_code,
                "batch_year": row.batch_year,
                "leaderboard_opt_in": row.leaderboard_opt_in,
                "leaderboard_alias": row.leaderboard_alias,
                "records": [],
            }
        grouped[sid]["records"].append(
            GradeRecord(
                module_code=row.code,
                module_name=row.name,
                credits=row.credits,
                semester=row.semester,
                category=row.category,
                is_gpa=row.is_gpa,
                grade=row.grade,
                attempt_number=row.attempt_number,
                status=row.status,
            )
        )
    return grouped


def get_cohort_leaderboard(
    db: Session,
    *,
    batch_year: Optional[int] = None,
    degree_program_code: Optional[str] = None,
    sort_by: str = "weighted_fgpa",
    limit: int = 100,
) -> LeaderboardResponse:
    """
    Single-query aggregated cohort leaderboard.
    Shows real full_name/initials for opted-in students unless an anonymous alias is set.
    Privacy rule: NEVER exposes university_email or individual module grades.
    """
    grouped = _fetch_cohort_records(
        db, batch_year=batch_year, degree_program_code=degree_program_code
    )

    entries: List[LeaderboardEntry] = []
    for item in grouped.values():
        summary, _ = evaluate_gpa_records(
            item["records"],
            index_number=item["index_number"],
            degree_program_code=item["degree_program_code"],
            batch_year=item["batch_year"],
        )
        if summary.total_gpa_credits <= 0:
            continue

        if item["leaderboard_alias"]:
            display_id = item["leaderboard_alias"]
            full_name = None
            initials = None
        elif item["leaderboard_opt_in"]:
            display_id = item["index_number"]
            full_name = item["full_name"]
            initials = item["initials"]
        else:
            display_id = f"ANON-{item['student_id']:04d}"
            full_name = None
            initials = None

        entries.append(
            LeaderboardEntry(
                rank=0,
                display_id=display_id,
                full_name=full_name,
                initials=initials,
                degree_program_code=item["degree_program_code"],
                batch_year=item["batch_year"],
                cgpa=summary.cgpa,
                weighted_fgpa=summary.weighted_fgpa,
                total_gpa_credits=summary.total_gpa_credits,
            )
        )

    if sort_by == "cgpa":
        entries.sort(
            key=lambda e: (-e.cgpa, -e.weighted_fgpa, -e.total_gpa_credits, e.display_id)
        )
    else:
        entries.sort(
            key=lambda e: (-e.weighted_fgpa, -e.cgpa, -e.total_gpa_credits, e.display_id)
        )
    total = len(entries)
    sliced = entries[:limit]
    for idx, entry in enumerate(sliced, start=1):
        entry.rank = idx

    return LeaderboardResponse(leaderboard=sliced, total_students=total)


def get_module_difficulty_stats(
    db: Session,
    *,
    semester: Optional[int] = None,
    batch_year: Optional[int] = None,
) -> List[ModuleDifficultyStats]:
    """Aggregate pass rates, average grade points, and grade distributions per module."""
    stmt = (
        select(
            Module.code,
            Module.name,
            Module.semester,
            Module.credits,
            Module.category,
            Module.is_gpa,
            Result.grade,
            Result.attempt_number,
            Result.status,
        )
        .join(Result, Result.module_id == Module.id)
        .join(Student, Student.id == Result.student_id)
    )
    if semester is not None:
        stmt = stmt.where(Module.semester == semester)
    if batch_year is not None:
        stmt = stmt.where(Student.batch_year == batch_year)

    rows = db.execute(stmt).all()
    buckets: Dict[str, Dict] = {}

    for row in rows:
        code = row.code
        if code not in buckets:
            non_gpa = is_non_gpa_module(
                code, category=row.category, is_gpa=row.is_gpa
            )
            buckets[code] = {
                "module_code": code,
                "module_name": row.name,
                "semester": row.semester,
                "credits": row.credits,
                "is_gpa": not non_gpa,
                "non_gpa": non_gpa,
                "total": 0,
                "pass_count": 0,
                "fail_or_absent": 0,
                "hold_or_medical": 0,
                "gp_sum": 0.0,
                "gp_count": 0,
                "dist": defaultdict(int),
            }

        b = buckets[code]
        b["total"] += 1
        eff_grade, gp, _ = resolve_effective_grade(
            row.grade, row.attempt_number, row.status
        )
        norm_status = row.status.strip().upper()
        if norm_status in EXCLUDED_STATUSES or gp is None:
            b["hold_or_medical"] += 1
            b["dist"][norm_status if norm_status in EXCLUDED_STATUSES else eff_grade] += 1
            continue

        b["dist"][eff_grade] += 1
        b["gp_sum"] += gp
        b["gp_count"] += 1
        pass_threshold = 1.30 if b["non_gpa"] else 1.00
        if eff_grade != "AB" and gp >= pass_threshold:
            b["pass_count"] += 1
        else:
            b["fail_or_absent"] += 1

    stats: List[ModuleDifficultyStats] = []
    for b in sorted(buckets.values(), key=lambda x: (x["semester"], x["module_code"])):
        graded = b["gp_count"]
        pass_rate = round((b["pass_count"] / graded) * 100.0, 2) if graded > 0 else 0.0
        avg_gp = round(b["gp_sum"] / graded, 2) if graded > 0 else 0.0
        stats.append(
            ModuleDifficultyStats(
                module_code=b["module_code"],
                module_name=b["module_name"],
                semester=b["semester"],
                credits=b["credits"],
                is_gpa=b["is_gpa"],
                total_attempts=b["total"],
                pass_count=b["pass_count"],
                fail_or_absent_count=b["fail_or_absent"],
                hold_or_medical_count=b["hold_or_medical"],
                pass_rate_pct=pass_rate,
                average_grade_point=avg_gp,
                grade_distribution=dict(b["dist"]),
            )
        )
    return stats


def detect_at_risk_students(
    db: Session,
    *,
    batch_year: Optional[int] = None,
    degree_program_code: Optional[str] = None,
) -> List[AtRiskStudentItem]:
    """Identify students below 2.70 CGPA or carrying failed/absent/held modules."""
    grouped = _fetch_cohort_records(
        db, batch_year=batch_year, degree_program_code=degree_program_code
    )
    flagged: List[AtRiskStudentItem] = []

    for item in grouped.values():
        summary, details = evaluate_gpa_records(
            item["records"],
            index_number=item["index_number"],
            degree_program_code=item["degree_program_code"],
            batch_year=item["batch_year"],
        )
        fail_or_ab = sum(1 for d in details if d.grade in {"E", "AB"})
        hold_or_med = sum(
            1
            for d in details
            if d.status in EXCLUDED_STATUSES or d.grade in EXCLUDED_STATUSES
        )

        reasons: List[str] = []
        if summary.total_gpa_credits > 0 and summary.cgpa < 2.00:
            reasons.append(f"CGPA {summary.cgpa:.2f} below 2.00 pass threshold")
        elif summary.total_gpa_credits > 0 and summary.cgpa < 2.70:
            reasons.append(f"CGPA {summary.cgpa:.2f} below Second Lower (2.70)")
        if fail_or_ab > 0:
            reasons.append(f"{fail_or_ab} failed or absent (E/AB) module(s)")
        if hold_or_med > 0:
            reasons.append(f"{hold_or_med} unresolved HOLD/MEDICAL module(s)")

        if not reasons:
            continue

        if (summary.total_gpa_credits > 0 and summary.cgpa < 2.00) or fail_or_ab >= 3:
            risk_level = "critical"
        elif (summary.total_gpa_credits > 0 and summary.cgpa < 2.50) or fail_or_ab >= 2:
            risk_level = "high"
        else:
            risk_level = "watch"

        flagged.append(
            AtRiskStudentItem(
                student_id=item["student_id"],
                index_number=item["index_number"],
                batch_year=item["batch_year"],
                degree_program_code=item["degree_program_code"],
                cgpa=summary.cgpa,
                failed_or_absent_count=fail_or_ab,
                hold_or_medical_count=hold_or_med,
                risk_level=risk_level,
                reasons=reasons,
            )
        )

    severity_rank = {"critical": 0, "high": 1, "watch": 2}
    flagged.sort(key=lambda x: (severity_rank[x.risk_level], x.cgpa, x.index_number))
    return flagged


def export_senate_csv(
    db: Session,
    *,
    batch_year: Optional[int] = None,
    degree_program_code: Optional[str] = None,
) -> str:
    """Generate formula-injection-sanitized Senate summary CSV for cohort results."""
    grouped = _fetch_cohort_records(
        db, batch_year=batch_year, degree_program_code=degree_program_code
    )

    computed = []
    for item in grouped.values():
        summary, _ = evaluate_gpa_records(
            item["records"],
            index_number=item["index_number"],
            degree_program_code=item["degree_program_code"],
            batch_year=item["batch_year"],
        )
        computed.append(summary)

    computed.sort(
        key=lambda s: (
            -s.weighted_fgpa,
            -s.cgpa,
            -s.total_gpa_credits,
            s.index_number,
        )
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        sanitize_csv_row(
            [
                "Rank",
                "Index Number",
                "Degree Program",
                "Batch Year",
                "CGPA",
                "Weighted FGPA",
                "Normalized FGPA",
                "Award Class",
                "GPA Credits",
                "Non-GPA Credits",
                "Graduation Eligible",
                "Unresolved Modules",
            ]
        )
    )

    for idx, summary in enumerate(computed, start=1):
        writer.writerow(
            sanitize_csv_row(
                [
                    idx,
                    summary.index_number,
                    summary.degree_program_code,
                    summary.batch_year,
                    f"{summary.cgpa:.2f}",
                    f"{summary.weighted_fgpa:.2f}",
                    f"{summary.normalized_fgpa:.2f}",
                    summary.award_class,
                    f"{summary.total_gpa_credits:.1f}",
                    f"{summary.total_non_gpa_credits:.1f}",
                    "YES" if summary.graduation_audit.eligible else "NO",
                    "; ".join(summary.graduation_audit.unresolved_modules),
                ]
            )
        )

    return buf.getvalue()
