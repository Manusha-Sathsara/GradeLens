"""Official SUSL FOC Student Handbook (2022/2023) GPA & Graduation Audit Engine."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database_models import Module, Result, Student
from models.schemas import (
    GPASummaryResponse,
    GraduationAuditResponse,
    SGPAItem,
    StudentResultDetail,
    StudentTranscriptResponse,
    YGPAItem,
)

# Official SUSL FOC Grade Point Scale (Handbook p. 89)
GRADE_POINTS: Dict[str, float] = {
    "A+": 4.00,
    "A": 4.00,
    "A-": 3.70,
    "B+": 3.30,
    "B": 3.00,
    "B-": 2.70,
    "C+": 2.30,
    "C": 2.00,
    "C-": 1.70,
    "D+": 1.30,
    "D": 1.00,
    "E": 0.00,
    "AB": 0.00,
}

EXCLUDED_STATUSES = {"HOLD", "MEDICAL", "WITHHELD"}
EXCLUDED_GRADES = {"HOLD", "MEDICAL", "WITHHELD"}
UNRESOLVED_GRADES = {"E", "AB", "HOLD", "MEDICAL", "WITHHELD"}

NON_GPA_EXACT_CODES = {
    "IS1110",
    "IS1111",
    "IS2112",
    "SE1108",
    "SE1109",
    "SE2109",
    "DS1109",
    "DS1110",
    "DS2109",
}
NON_GPA_PREFIXES = (
    "IS-EGP-",
    "IS-EAP-",
    "IS-EBP-",
    "SE-EGP-",
    "SE-EAP-",
    "SE-EBP-",
    "DS-EGP-",
    "DS-EAP-",
    "DS-EBP-",
)

YEAR_WEIGHTS: Dict[int, float] = {
    1: 0.2,
    2: 0.2,
    3: 0.3,
    4: 0.3,
}

REPEAT_CAP_GRADE = "C"
REPEAT_CAP_POINT = 2.00
MAX_TOTAL_ATTEMPTS = 3  # 1 initial + max 2 repeats


@dataclass(frozen=True)
class GradeRecord:
    """Normalized record input for pure GPA computation and What-If simulation."""

    module_code: str
    module_name: str
    credits: float
    semester: int
    category: str
    is_gpa: bool
    grade: str
    attempt_number: int = 1
    status: str = "PUBLISHED"


def _truncate_2dp(numerator: Decimal, denominator: Decimal) -> float:
    if denominator <= 0:
        return 0.0
    val = (numerator / denominator).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return float(val)


def _round_2dp(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def is_non_gpa_module(code: str, *, category: str = "", is_gpa: bool = True) -> bool:
    """Determine if a module is Non-GPA per SUSL FOC curriculum rules."""
    normalized = code.strip().upper().replace(" ", "")
    if not is_gpa or category == "non_gpa":
        return True
    if normalized in NON_GPA_EXACT_CODES:
        return True
    return normalized.startswith(NON_GPA_PREFIXES)


def normalize_grade(raw_grade: str) -> str:
    return raw_grade.strip().upper().replace(" ", "")


def resolve_effective_grade(
    raw_grade: str,
    attempt_number: int = 1,
    status: str = "PUBLISHED",
) -> Tuple[str, Optional[float], bool]:
    """
    Apply SUSL grade scale, HOLD/MEDICAL exclusion, and repeat C-cap (attempt >= 2).
    Returns: (effective_grade, effective_grade_point_or_None, is_repeat_capped).
    """
    norm_status = status.strip().upper()
    norm_grade = normalize_grade(raw_grade)

    if norm_status in EXCLUDED_STATUSES or norm_grade in EXCLUDED_GRADES:
        return norm_grade, None, False

    if norm_grade not in GRADE_POINTS:
        raise ValueError(f"Unsupported grade value: '{raw_grade}'")

    if attempt_number < 1 or attempt_number > MAX_TOTAL_ATTEMPTS:
        raise ValueError(
            f"attempt_number must be between 1 and {MAX_TOTAL_ATTEMPTS} (got {attempt_number})"
        )

    gp = GRADE_POINTS[norm_grade]
    if attempt_number >= 2 and gp > REPEAT_CAP_POINT:
        return REPEAT_CAP_GRADE, REPEAT_CAP_POINT, True

    return norm_grade, gp, False


def classify_award(fgpa: float) -> str:
    """Award of Classes per SUSL FOC Student Handbook p. 91."""
    if fgpa >= 3.70:
        return "First Class"
    if fgpa >= 3.30:
        return "Second Class (Upper Division)"
    if fgpa >= 2.70:
        return "Second Class (Lower Division)"
    if fgpa >= 2.00:
        return "Pass"
    return "Probation / Repeat Required"


def semester_to_year(semester: int) -> int:
    return ((semester - 1) // 2) + 1


def _compute_graduation_audit(
    records: Sequence[GradeRecord],
    *,
    weighted_fgpa: float,
) -> GraduationAuditResponse:
    compulsory_gpa_credits = Decimal("0")
    elective_sem5 = Decimal("0")
    elective_sem7 = Decimal("0")
    elective_sem8 = Decimal("0")
    non_gpa_credits = Decimal("0")
    industrial_credits = Decimal("0")
    industrial_done = False
    research_credits = Decimal("0")
    research_done = False
    unresolved: List[str] = []

    for rec in records:
        eff_grade, gp, _ = resolve_effective_grade(
            rec.grade, rec.attempt_number, rec.status
        )
        norm_status = rec.status.strip().upper()
        code = rec.module_code.strip().upper()
        non_gpa = is_non_gpa_module(code, category=rec.category, is_gpa=rec.is_gpa)
        credits_dec = Decimal(str(rec.credits))

        # Check unresolved status or failing/absent grades
        if norm_status in EXCLUDED_STATUSES or eff_grade in UNRESOLVED_GRADES:
            unresolved.append(f"{code} ({eff_grade if eff_grade in UNRESOLVED_GRADES else norm_status})")
            continue

        if gp is None:
            unresolved.append(f"{code} ({norm_status})")
            continue

        if non_gpa:
            # Handbook p. 40: Non-GPA courses require at least D+ (1.30)
            if gp >= 1.30:
                non_gpa_credits += credits_dec
            else:
                unresolved.append(f"{code} ({eff_grade} < D+)")
            continue

        # GPA course requires at least D (1.00)
        if gp < 1.00:
            unresolved.append(f"{code} ({eff_grade})")
            continue

        if code == "IS6101" or rec.category == "industrial_training":
            industrial_done = True
            industrial_credits += credits_dec
            compulsory_gpa_credits += credits_dec
        elif code == "IS8101" or rec.category == "research_project":
            research_done = True
            research_credits += credits_dec
            compulsory_gpa_credits += credits_dec
        elif rec.category == "elective":
            if rec.semester == 5:
                elective_sem5 += credits_dec
            elif rec.semester == 7:
                elective_sem7 += credits_dec
            elif rec.semester == 8:
                elective_sem8 += credits_dec
        else:
            compulsory_gpa_credits += credits_dec

    elective_total = elective_sem5 + elective_sem7 + elective_sem8
    missing_reasons: List[str] = []

    if float(compulsory_gpa_credits) < 110.0:
        missing_reasons.append(
            f"Compulsory GPA credits: {float(compulsory_gpa_credits):.1f}/110.0"
        )
    if float(elective_sem5) < 6.0:
        missing_reasons.append(f"Semester 5 electives: {float(elective_sem5):.1f}/6.0")
    if float(elective_sem7) < 4.0:
        missing_reasons.append(f"Semester 7 electives: {float(elective_sem7):.1f}/4.0")
    if float(elective_sem8) < 4.0:
        missing_reasons.append(f"Semester 8 electives: {float(elective_sem8):.1f}/4.0")
    if not industrial_done:
        missing_reasons.append("IS6101 Industrial Training (6 cr) incomplete")
    if not research_done:
        missing_reasons.append("IS8101 Research Project (8 cr) incomplete")
    if float(non_gpa_credits) < 15.0:
        missing_reasons.append(f"Non-GPA credits: {float(non_gpa_credits):.1f}/15.0")
    if unresolved:
        missing_reasons.append(f"Unresolved modules: {', '.join(unresolved)}")
    if weighted_fgpa < 2.00:
        missing_reasons.append(f"Weighted FGPA {weighted_fgpa:.2f} below 2.00 minimum")

    return GraduationAuditResponse(
        eligible=(len(missing_reasons) == 0),
        compulsory_gpa_credits_earned=float(compulsory_gpa_credits),
        elective_credits_earned=float(elective_total),
        elective_sem5_earned=float(elective_sem5),
        elective_sem7_earned=float(elective_sem7),
        elective_sem8_earned=float(elective_sem8),
        industrial_training_completed=industrial_done,
        industrial_training_credits=float(industrial_credits),
        research_project_completed=research_done,
        research_project_credits=float(research_credits),
        non_gpa_credits_earned=float(non_gpa_credits),
        unresolved_modules=unresolved,
        missing_reasons=missing_reasons,
    )


def evaluate_gpa_records(
    records: Iterable[GradeRecord],
    *,
    index_number: str = "",
    degree_program_code: str = "BScHons_IS",
    batch_year: int = 2022,
) -> Tuple[GPASummaryResponse, List[StudentResultDetail]]:
    """
    Pure, deterministic SUSL FOC GPA computation from GradeRecord items.
    Used both by live DB GPA calculation and the What-If simulator.
    """
    record_list = list(records)
    total_gpa_points = Decimal("0")
    total_gpa_credits = Decimal("0")
    total_non_gpa_credits = Decimal("0")

    sem_gpa_points: Dict[int, Decimal] = {}
    sem_gpa_credits: Dict[int, Decimal] = {}
    sem_non_gpa_credits: Dict[int, Decimal] = {}
    sem_counts: Dict[int, int] = {}

    year_gpa_points: Dict[int, Decimal] = {1: Decimal("0"), 2: Decimal("0"), 3: Decimal("0"), 4: Decimal("0")}
    year_gpa_credits: Dict[int, Decimal] = {1: Decimal("0"), 2: Decimal("0"), 3: Decimal("0"), 4: Decimal("0")}

    result_details: List[StudentResultDetail] = []

    for rec in record_list:
        eff_grade, gp, is_capped = resolve_effective_grade(
            rec.grade, rec.attempt_number, rec.status
        )
        non_gpa = is_non_gpa_module(
            rec.module_code, category=rec.category, is_gpa=rec.is_gpa
        )
        credits_dec = Decimal(str(rec.credits))
        sem = rec.semester
        yr = semester_to_year(sem)

        sem_counts[sem] = sem_counts.get(sem, 0) + 1
        sem_gpa_points.setdefault(sem, Decimal("0"))
        sem_gpa_credits.setdefault(sem, Decimal("0"))
        sem_non_gpa_credits.setdefault(sem, Decimal("0"))

        if gp is not None:
            if non_gpa:
                total_non_gpa_credits += credits_dec
                sem_non_gpa_credits[sem] += credits_dec
            else:
                gp_dec = Decimal(str(gp))
                weighted_pts = gp_dec * credits_dec
                total_gpa_points += weighted_pts
                total_gpa_credits += credits_dec

                sem_gpa_points[sem] += weighted_pts
                sem_gpa_credits[sem] += credits_dec

                if yr in year_gpa_points:
                    year_gpa_points[yr] += weighted_pts
                    year_gpa_credits[yr] += credits_dec

        result_details.append(
            StudentResultDetail(
                module_code=rec.module_code,
                module_name=rec.module_name,
                credits=rec.credits,
                semester=rec.semester,
                category="non_gpa" if non_gpa else rec.category,
                is_gpa=not non_gpa,
                grade=eff_grade,
                grade_point=gp,
                attempt_number=rec.attempt_number,
                is_repeat_capped=is_capped,
                status=rec.status,
            )
        )

    cgpa = _truncate_2dp(total_gpa_points, total_gpa_credits)

    sgpa_by_semester: List[SGPAItem] = []
    for sem in sorted(sem_counts.keys()):
        s_credits = sem_gpa_credits[sem]
        sgpa_by_semester.append(
            SGPAItem(
                semester=sem,
                sgpa=_truncate_2dp(sem_gpa_points[sem], s_credits),
                gpa_credits=float(s_credits),
                non_gpa_credits=float(sem_non_gpa_credits[sem]),
                modules_count=sem_counts[sem],
            )
        )

    ygpa_by_year: List[YGPAItem] = []
    weighted_sum = Decimal("0")
    completed_weight_sum = Decimal("0")

    for yr in (1, 2, 3, 4):
        weight = Decimal(str(YEAR_WEIGHTS[yr]))
        y_credits = year_gpa_credits[yr]
        completed = y_credits > 0
        ygpa = _truncate_2dp(year_gpa_points[yr], y_credits) if completed else 0.0
        ygpa_dec = Decimal(str(ygpa))
        if completed:
            weighted_sum += weight * ygpa_dec
            completed_weight_sum += weight
        ygpa_by_year.append(
            YGPAItem(
                year=yr,
                weight=float(weight),
                ygpa=ygpa,
                gpa_credits=float(y_credits),
                completed=completed,
            )
        )

    weighted_fgpa = _round_2dp(weighted_sum)
    normalized_fgpa = (
        _round_2dp(weighted_sum / completed_weight_sum)
        if completed_weight_sum > 0
        else 0.0
    )

    # Award class reflects completed 4-year FGPA when all 4 years exist, else normalized standing
    class_basis = weighted_fgpa if completed_weight_sum == Decimal("1.0") else normalized_fgpa
    award_class = classify_award(class_basis)

    audit = _compute_graduation_audit(record_list, weighted_fgpa=weighted_fgpa)

    summary = GPASummaryResponse(
        index_number=index_number,
        degree_program_code=degree_program_code,
        batch_year=batch_year,
        cgpa=cgpa,
        weighted_fgpa=weighted_fgpa,
        normalized_fgpa=normalized_fgpa,
        award_class=award_class,
        total_gpa_credits=float(total_gpa_credits),
        total_non_gpa_credits=float(total_non_gpa_credits),
        sgpa_by_semester=sgpa_by_semester,
        ygpa_by_year=ygpa_by_year,
        graduation_audit=audit,
    )
    return summary, result_details


def load_student_grade_records(db: Session, student_id: int) -> List[GradeRecord]:
    """Load persisted results joined with module metadata for a student."""
    rows = db.execute(
        select(Result, Module)
        .join(Module, Result.module_id == Module.id)
        .where(Result.student_id == student_id)
        .order_by(Result.semester.asc(), Module.code.asc())
    ).all()

    return [
        GradeRecord(
            module_code=mod.code,
            module_name=mod.name,
            credits=mod.credits,
            semester=res.semester or mod.semester,
            category=mod.category,
            is_gpa=mod.is_gpa,
            grade=res.grade,
            attempt_number=res.attempt_number,
            status=res.status,
        )
        for res, mod in rows
    ]


def calculate_student_gpa(db: Session, student_id: int) -> StudentTranscriptResponse:
    """Compute official SUSL GPA summary, audit, and transcript for a student."""
    student = db.get(Student, student_id)
    if student is None:
        raise ValueError(f"Student with id {student_id} not found")

    records = load_student_grade_records(db, student_id)
    summary, details = evaluate_gpa_records(
        records,
        index_number=student.index_number,
        degree_program_code=student.degree_program_code,
        batch_year=student.batch_year,
    )
    return StudentTranscriptResponse(
        **summary.model_dump(),
        full_name=student.full_name,
        initials=student.initials,
        results=details,
    )


def calculate_gpa(db: Session, student_id: int) -> Dict:
    """Backward-compatible wrapper returning dict summary."""
    transcript = calculate_student_gpa(db, student_id)
    return transcript.model_dump()
