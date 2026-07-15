"""Tests for official SUSL FOC 2022/2023 GPA engine, graduation audit, and What-If simulator."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from database.connection import Base
from models.database_models import Module, Result, Student
from models.schemas import WhatIfOverrideItem, WhatIfRequest
from services.analytics_service import simulate_what_if, simulate_what_if_records
from services.gpa_calculator import (
    GradeRecord,
    calculate_student_gpa,
    classify_award,
    evaluate_gpa_records,
    resolve_effective_grade,
)


def test_handbook_example_65_30_over_19_equals_3_43():
    """Verify official SUSL FOC Student Handbook p. 90 example: 65.30 / 19 = 3.43."""
    records = [
        GradeRecord("IS1101", "Sub I", 2.0, 1, "compulsory", True, "A+"),    # 8.00
        GradeRecord("IS1103", "Sub II", 1.0, 1, "compulsory", True, "B-"),   # 2.70
        GradeRecord("IS1102", "Sub III", 2.0, 1, "compulsory", True, "A+"),  # 8.00
        GradeRecord("IS1104", "Sub IV", 2.0, 1, "compulsory", True, "C"),    # 4.00
        GradeRecord("IS1107", "Sub V", 1.0, 1, "compulsory", True, "B"),     # 3.00 -> total 65.30 / 19
        GradeRecord("IS1105", "Sub VI", 2.0, 1, "compulsory", True, "B+"),   # 6.60
        GradeRecord("IS2101", "Sub VII", 3.0, 2, "compulsory", True, "B"),   # 9.00
        GradeRecord("IS2104", "Sub VIII", 3.0, 2, "compulsory", True, "A"),  # 12.00
        GradeRecord("IS2108", "Sub IX", 3.0, 2, "compulsory", True, "A"),    # 12.00
    ]
    summary, _ = evaluate_gpa_records(records, index_number="22FIS0001")
    assert summary.total_gpa_credits == 19.0
    assert summary.cgpa == 3.43
    assert summary.ygpa_by_year[0].ygpa == 3.43


def test_weighted_fgpa_and_normalized_fgpa():
    """Verify Weighted FGPA = 0.2*Y1 + 0.2*Y2 + 0.3*Y3 + 0.3*Y4."""
    records = [
        # Year 1 (Sem 1): A (4.00) -> 0.2 * 4.0 = 0.80
        GradeRecord("IS1101", "Y1", 2.0, 1, "compulsory", True, "A"),
        # Year 2 (Sem 3): B (3.00) -> 0.2 * 3.0 = 0.60
        GradeRecord("IS3101", "Y2", 2.0, 3, "compulsory", True, "B"),
        # Year 3 (Sem 5): A- (3.70) -> 0.3 * 3.7 = 1.11
        GradeRecord("IS5101", "Y3", 2.0, 5, "compulsory", True, "A-"),
        # Year 4 (Sem 7): A+ (4.00) -> 0.3 * 4.0 = 1.20
        GradeRecord("IS7101", "Y4", 2.0, 7, "compulsory", True, "A+"),
    ]
    summary, _ = evaluate_gpa_records(records)
    # 0.80 + 0.60 + 1.11 + 1.20 = 3.71
    assert summary.weighted_fgpa == 3.71
    assert summary.normalized_fgpa == 3.71
    assert summary.award_class == "First Class"

    # Partial completion (only Year 1 & Year 2 completed):
    partial_summary, _ = evaluate_gpa_records(records[:2])
    # weighted_fgpa = 0.2*4.0 + 0.2*3.0 = 1.40; normalized = 1.40 / 0.4 = 3.50
    assert partial_summary.weighted_fgpa == 1.40
    assert partial_summary.normalized_fgpa == 3.50
    assert partial_summary.award_class == "Second Class (Upper Division)"


def test_repeat_c_cap_and_max_attempts():
    """Repeat attempts (attempt >= 2) are capped at C (2.00); max 3 total attempts."""
    eff_grade, eff_gp, capped = resolve_effective_grade("A+", attempt_number=2)
    assert eff_grade == "C"
    assert eff_gp == 2.00
    assert capped is True

    # Lower than C stays as earned
    eff_grade_low, eff_gp_low, capped_low = resolve_effective_grade("D+", attempt_number=2)
    assert eff_grade_low == "D+"
    assert eff_gp_low == 1.30
    assert capped_low is False

    # Max 3 total attempts (initial + 2 repeats)
    eff_grade_3, eff_gp_3, capped_3 = resolve_effective_grade("B+", attempt_number=3)
    assert eff_grade_3 == "C"
    assert eff_gp_3 == 2.00
    assert capped_3 is True

    with pytest.raises(ValueError):
        resolve_effective_grade("A", attempt_number=4)


def test_non_gpa_exclusion_and_tracking():
    """Non-GPA modules (IS1110, IS1111, IS2112, IS-EGP/EAP/EBP-*) are excluded from GPA."""
    records = [
        GradeRecord("IS1101", "Fund IS", 2.0, 1, "compulsory", True, "B"),       # 3.00 * 2
        GradeRecord("IS1110", "Comm Skills I", 2.0, 1, "non_gpa", False, "A+"),
        GradeRecord("IS1111", "Acad Integrity", 1.0, 1, "non_gpa", False, "A"),
        GradeRecord("IS-EGP-1101", "Gen Eng I", 2.0, 1, "non_gpa", False, "A+"),
        GradeRecord("IS2112", "Comm Skills II", 2.0, 2, "non_gpa", False, "B"),
        GradeRecord("IS-EAP-2101", "Acad Eng I", 2.0, 3, "compulsory", True, "A+"),  # code-detected non-GPA
    ]
    summary, _ = evaluate_gpa_records(records)
    assert summary.cgpa == 3.00
    assert summary.total_gpa_credits == 2.0
    assert summary.total_non_gpa_credits == 9.0


def test_hold_medical_excluded_and_ab_preserved():
    """HOLD and MEDICAL are excluded from denominator; AB is 0.00 in denominator."""
    records = [
        GradeRecord("IS1101", "Sub 1", 2.0, 1, "compulsory", True, "A", status="PUBLISHED"),   # 8.0
        GradeRecord("IS1102", "Sub 2", 2.0, 1, "compulsory", True, "HOLD", status="HOLD"),     # excluded
        GradeRecord("IS1104", "Sub 3", 2.0, 1, "compulsory", True, "A", status="MEDICAL"),     # excluded
        GradeRecord("IS1105", "Sub 4", 2.0, 1, "compulsory", True, "AB", status="AB"),         # 0.0 / 2 cr
    ]
    summary, details = evaluate_gpa_records(records)
    # 8.0 / (2.0 + 2.0) = 2.00
    assert summary.total_gpa_credits == 4.0
    assert summary.cgpa == 2.00
    assert details[1].grade_point is None
    assert details[2].grade_point is None
    assert details[3].grade_point == 0.00
    assert len(summary.graduation_audit.unresolved_modules) == 3


@pytest.mark.parametrize(
    "fgpa,expected",
    [
        (4.00, "First Class"),
        (3.70, "First Class"),
        (3.69, "Second Class (Upper Division)"),
        (3.30, "Second Class (Upper Division)"),
        (3.29, "Second Class (Lower Division)"),
        (2.70, "Second Class (Lower Division)"),
        (2.69, "Pass"),
        (2.00, "Pass"),
        (1.99, "Probation / Repeat Required"),
        (0.00, "Probation / Repeat Required"),
    ],
)
def test_award_class_cutoffs(fgpa: float, expected: str):
    assert classify_award(fgpa) == expected


def test_what_if_simulator_with_repeat_cap_and_new_module():
    """Verify What-If simulation applies repeat C-cap and adds catalog modules."""
    baseline = [
        GradeRecord("IS1101", "Fund IS", 2.0, 1, "compulsory", True, "E", attempt_number=1),
        GradeRecord("IS1102", "Prog Tech", 2.0, 1, "compulsory", True, "A", attempt_number=1),
    ]
    future_mod = Module(
        code="IS1104",
        name="Theories of IS",
        credits=2.0,
        semester=1,
        category="compulsory",
        is_gpa=True,
    )
    overrides = [
        WhatIfOverrideItem(module_code="IS1101", target_grade="A+", is_repeat=True),
        WhatIfOverrideItem(module_code="IS1104", target_grade="A", is_repeat=False),
    ]
    sim = simulate_what_if_records(
        baseline,
        overrides,
        module_catalog={"IS1104": future_mod},
    )
    # Baseline: (0 + 8) / 4 = 2.00
    assert sim.baseline_cgpa == 2.00
    # Projected: IS1101 capped at C (2.0*2=4.0), IS1102=8.0, IS1104=8.0 -> 20/6 = 3.33
    assert sim.projected_cgpa == 3.33
    assert sim.cgpa_delta == 1.33
    assert sim.applied_overrides[0]["effective_grade"] == "C"
    assert sim.applied_overrides[0]["is_repeat_capped"] is True


def test_db_backed_gpa_and_what_if():
    """Verify SQLAlchemy 2.0 persistence integration with calculate_student_gpa & simulate_what_if."""
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)

    with TestingSession() as db:
        m1 = Module(code="IS1101", name="Fundamentals of IS", credits=2.0, semester=1, category="compulsory", is_gpa=True)
        m2 = Module(code="IS1110", name="Communication Skills I", credits=2.0, semester=1, category="non_gpa", is_gpa=False)
        m3 = Module(code="IS1102", name="Structured Programming", credits=2.0, semester=1, category="compulsory", is_gpa=True)
        s = Student(index_number="22FIS0447", full_name="Test Student", batch_year=2022)
        db.add_all([m1, m2, m3, s])
        db.flush()

        db.add_all([
            Result(student_id=s.id, module_id=m1.id, grade="B+", grade_point=3.3, semester=1, attempt_number=1),
            Result(student_id=s.id, module_id=m2.id, grade="A+", grade_point=4.0, semester=1, attempt_number=1),
        ])
        db.commit()

        transcript = calculate_student_gpa(db, s.id)
        assert transcript.cgpa == 3.30
        assert transcript.total_gpa_credits == 2.0
        assert transcript.total_non_gpa_credits == 2.0

        sim = simulate_what_if(
            db,
            s.id,
            WhatIfRequest(overrides=[WhatIfOverrideItem(module_code="IS1102", target_grade="A")]),
        )
        assert sim.projected_cgpa == 3.65
