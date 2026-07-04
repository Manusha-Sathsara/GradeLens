"""Idempotent migration from legacy backend/gradelens.db into v2 schema."""
from pathlib import Path
import sqlite3
import sys
from typing import Dict, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import SessionLocal, create_all_tables  # noqa: E402
from models.database_models import (  # noqa: E402
    DegreeProgram,
    Module,
    Result,
    ResultAttempt,
    Student,
)
from scripts.seed_curriculum import seed_curriculum  # noqa: E402
from services.audit_service import write_audit_log  # noqa: E402
from services.gpa_calculator import is_non_gpa_module, resolve_effective_grade  # noqa: E402


def _infer_program_code(index_number: str) -> str:
    upper = index_number.strip().upper()
    if "CIS" in upper:
        return "BScHons_CIS"
    return "BScHons_IS"


def _derive_university_email(index_number: str) -> str:
    return f"{index_number.strip().lower()}@std.foc.sab.ac.lk"


def migrate_legacy_db(
    db: Session,
    *,
    legacy_db_path: Optional[Path] = None,
) -> Dict[str, int]:
    """Migrate students, extra modules, and results from legacy gradelens.db safely."""
    source_path = legacy_db_path or (BACKEND_ROOT / "gradelens.db")
    if not source_path.exists():
        raise FileNotFoundError(f"Legacy database not found at {source_path}")

    # Ensure official curriculum & degree programs exist first
    seed_curriculum(db)

    prog_is = db.scalar(select(DegreeProgram).where(DegreeProgram.code == "BScHons_IS"))
    prog_cis = db.scalar(select(DegreeProgram).where(DegreeProgram.code == "BScHons_CIS"))
    prog_map = {
        "BScHons_IS": prog_is.id if prog_is else None,
        "BScHons_CIS": prog_cis.id if prog_cis else None,
    }

    legacy = sqlite3.connect(str(source_path))
    legacy.row_factory = sqlite3.Row
    try:
        legacy_modules = legacy.execute(
            "SELECT id, code, name, credits FROM modules"
        ).fetchall()
        legacy_students = legacy.execute(
            "SELECT id, index_number, initials, full_name, batch_year, is_enrolled FROM students"
        ).fetchall()
        legacy_results = legacy.execute(
            "SELECT id, student_id, module_id, grade, semester FROM results"
        ).fetchall()
    finally:
        legacy.close()

    # 1. Map legacy module_id -> v2 Module
    module_id_map: Dict[int, Module] = {}
    extra_modules = 0
    for row in legacy_modules:
        code = str(row["code"]).strip().upper()
        mod = db.scalar(select(Module).where(Module.code == code))
        if mod is None:
            non_gpa = is_non_gpa_module(code)
            mod = Module(
                code=code,
                name=str(row["name"]).strip(),
                credits=float(row["credits"]),
                semester=1,
                category="non_gpa" if non_gpa else "compulsory",
                is_gpa=not non_gpa,
                degree_program_id=prog_map["BScHons_IS"],
            )
            db.add(mod)
            db.flush()
            extra_modules += 1
        module_id_map[int(row["id"])] = mod

    # 2. Migrate students idempotently
    student_id_map: Dict[int, Student] = {}
    students_created = 0
    students_updated = 0
    for row in legacy_students:
        index_no = str(row["index_number"]).strip().upper()
        program_code = _infer_program_code(index_no)
        uni_email = _derive_university_email(index_no)

        student = db.scalar(select(Student).where(Student.index_number == index_no))
        if student is None:
            student = Student(
                index_number=index_no,
                initials=row["initials"],
                full_name=row["full_name"],
                university_email=uni_email,
                degree_program_id=prog_map.get(program_code),
                degree_program_code=program_code,
                batch_year=int(row["batch_year"]),
                is_enrolled=bool(row["is_enrolled"]),
            )
            db.add(student)
            db.flush()
            students_created += 1
        else:
            if not student.university_email:
                student.university_email = uni_email
            if not student.degree_program_code:
                student.degree_program_code = program_code
            if student.degree_program_id is None:
                student.degree_program_id = prog_map.get(program_code)
            students_updated += 1
        student_id_map[int(row["id"])] = student

    # 3. Migrate results + initial attempt rows idempotently
    results_created = 0
    results_skipped = 0
    for row in legacy_results:
        student = student_id_map.get(int(row["student_id"]))
        mod = module_id_map.get(int(row["module_id"]))
        if student is None or mod is None:
            results_skipped += 1
            continue

        raw_grade = str(row["grade"]).strip().upper()
        semester = int(row["semester"]) if row["semester"] else mod.semester
        status = "AB" if raw_grade == "AB" else "PUBLISHED"
        eff_grade, eff_gp, is_capped = resolve_effective_grade(
            raw_grade, attempt_number=1, status="PUBLISHED"
        )

        existing_res = db.scalar(
            select(Result).where(
                Result.student_id == student.id, Result.module_id == mod.id
            )
        )
        if existing_res is None:
            res = Result(
                student_id=student.id,
                module_id=mod.id,
                grade=eff_grade,
                grade_point=eff_gp,
                semester=semester,
                attempt_number=1,
                is_repeat_capped=is_capped,
                status=status,
            )
            db.add(res)
            db.flush()

            attempt = ResultAttempt(
                result_id=res.id,
                student_id=student.id,
                module_id=mod.id,
                attempt_number=1,
                raw_grade=raw_grade,
                effective_grade=eff_grade,
                effective_grade_point=eff_gp,
                semester=semester,
                status=status,
            )
            db.add(attempt)
            results_created += 1
        else:
            results_skipped += 1

    summary = {
        "extra_modules_created": extra_modules,
        "students_created": students_created,
        "students_updated": students_updated,
        "results_created": results_created,
        "results_skipped": results_skipped,
    }
    write_audit_log(
        db,
        action="MIGRATE_LEGACY_DATA",
        resource_type="database",
        resource_id=str(source_path.name),
        actor_role="system",
        details=summary,
    )
    db.commit()
    return summary


def main() -> None:
    create_all_tables()
    with SessionLocal() as db:
        summary = migrate_legacy_db(db)
        print(f"Legacy migration complete: {summary}")


if __name__ == "__main__":
    main()
