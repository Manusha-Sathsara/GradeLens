"""Tests for security controls, file validation, 3-way identity resolution, and privacy."""
from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import Settings
from core.file_validation import validate_upload_bytes
from core.security import create_dev_token, decode_bearer_token, sanitize_csv_cell
from database.connection import Base
from models.database_models import Module, Result, Student
from services.analytics_service import export_senate_csv, get_cohort_leaderboard
from services.auth_service import assert_student_owner, resolve_user_from_claims


def test_csv_formula_injection_sanitizer():
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert sanitize_csv_cell("\t=1+1") == "'\t=1+1"
    assert sanitize_csv_cell("  =1+1") == "'  =1+1"
    assert sanitize_csv_cell("22FIS0447") == "22FIS0447"


def test_dev_token_strictly_gated():
    prod_settings = Settings(
        ENV="production",
        DEV_AUTH_MODE=True,
        DEV_JWT_SECRET="super-long-dev-secret-at-least-32-bytes",
    )
    with pytest.raises(RuntimeError):
        create_dev_token(sub="u1", email="22fis0447@std.foc.sab.ac.lk", settings=prod_settings)

    dev_settings = Settings(
        ENV="development",
        DEV_AUTH_MODE=True,
        DEV_JWT_SECRET="super-long-dev-secret-at-least-32-bytes",
    )
    token = create_dev_token(
        sub="11111111-1111-1111-1111-111111111111",
        email="22fis0447@std.foc.sab.ac.lk",
        role="student",
        settings=dev_settings,
    )
    claims = decode_bearer_token(token, settings=dev_settings)
    assert claims["email"] == "22fis0447@std.foc.sab.ac.lk"

    with pytest.raises(HTTPException):
        decode_bearer_token(token, settings=prod_settings)


def test_magic_byte_file_validation():
    pdf = validate_upload_bytes(b"%PDF-1.7\n%test", filename="sheet.pdf")
    assert pdf.content_type == "application/pdf"

    png = validate_upload_bytes(b"\x89PNG\r\n\x1a\nrest", filename="scan.png")
    assert png.content_type == "image/png"

    jpg = validate_upload_bytes(b"\xff\xd8\xff\xe0rest", filename="scan.jpg")
    assert jpg.content_type == "image/jpeg"

    with pytest.raises(HTTPException) as exc:
        validate_upload_bytes(b"MZ\x90\x00fake-exe", filename="sheet.pdf")
    assert exc.value.status_code == 415

    with pytest.raises(HTTPException) as exc_big:
        validate_upload_bytes(b"%PDF-" + b"x" * 100, filename="big.pdf", max_bytes=50)
    assert exc_big.value.status_code == 413


def test_hybrid_identity_resolution_and_idor_and_leaderboard_privacy():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)

    dev_settings = Settings(
        ENV="development",
        DEV_AUTH_MODE=True,
        DEV_JWT_SECRET="super-long-dev-secret-at-least-32-bytes",
        ALLOWED_STUDENT_DOMAINS="ms.sab.ac.lk,std.foc.sab.ac.lk,appsc.sab.ac.lk",
    )

    with TestingSession() as db:
        s1 = Student(
            index_number="22FIS0447",
            initials="PIYARATNE D.G.S.",
            full_name="SENSITIVE FULL NAME ONE",
            university_email="custom.student@ms.sab.ac.lk",
            batch_year=2022,
            is_enrolled=True,
        )
        s2 = Student(
            index_number="22FIS0448",
            initials="PINTO M.I.U.",
            full_name="SENSITIVE FULL NAME TWO",
            batch_year=2022,
            is_enrolled=True,
            leaderboard_opt_in=False,
        )
        m1 = Module(code="IS1101", name="Fundamentals of IS", credits=2.0, semester=1, category="compulsory", is_gpa=True)
        db.add_all([s1, s2, m1])
        db.flush()
        db.add_all([
            Result(student_id=s1.id, module_id=m1.id, grade="A", grade_point=4.0, semester=1),
            Result(student_id=s2.id, module_id=m1.id, grade="B", grade_point=3.0, semester=1),
        ])
        db.commit()

        # Way 2: exact university_email match
        ctx1 = resolve_user_from_claims(
            db,
            {"sub": "00000000-0000-0000-0000-000000000001", "email": "custom.student@ms.sab.ac.lk", "role": "authenticated"},
            settings=dev_settings,
        )
        assert ctx1.resolution_method == "university_email"
        assert ctx1.student_id == s1.id

        # Way 1: exact auth_user_id match on subsequent call
        ctx1_again = resolve_user_from_claims(
            db,
            {"sub": "00000000-0000-0000-0000-000000000001", "email": "custom.student@ms.sab.ac.lk"},
            settings=dev_settings,
        )
        assert ctx1_again.resolution_method == "auth_user_id"

        # Way 3: allowed domain prefix -> index_number match
        ctx2 = resolve_user_from_claims(
            db,
            {"sub": "00000000-0000-0000-0000-000000000002", "email": "22fis0448@std.foc.sab.ac.lk"},
            settings=dev_settings,
        )
        assert ctx2.resolution_method == "domain_prefix"
        assert ctx2.student_id == s2.id

        # Way 4: unknown personal gmail -> claim_required
        ctx3 = resolve_user_from_claims(
            db,
            {"sub": "00000000-0000-0000-0000-000000000003", "email": "random@gmail.com"},
            settings=dev_settings,
        )
        assert ctx3.resolution_method == "claim_required"
        assert ctx3.claim_required is True

        # IDOR protection check
        assert_student_owner(ctx1, s1)
        with pytest.raises(HTTPException) as exc:
            assert_student_owner(ctx1, s2)
        assert exc.value.status_code == 403

        # Leaderboard privacy check: real name shown for opted-in student, hidden for opted-out, email NEVER exposed
        lb = get_cohort_leaderboard(db)
        assert lb.total_students == 2
        serialized = lb.model_dump_json()
        assert "SENSITIVE FULL NAME ONE" in serialized
        assert "SENSITIVE FULL NAME TWO" not in serialized
        assert "ANON-0002" in serialized
        assert "custom.student@ms.sab.ac.lk" not in serialized
        assert lb.leaderboard[0].display_id == "22FIS0447"
        assert lb.leaderboard[1].display_id.startswith("ANON-")

        # Sanitized Senate CSV export check
        csv_text = export_senate_csv(db)
        assert "22FIS0447" in csv_text
        assert "4.00" in csv_text
