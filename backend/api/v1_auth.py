"""
GradeLens v2.0 — Authentication & Identity Resolution Routes (/api/v1/auth)
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import create_dev_token
from database.connection import get_db
from models.database_models import IdentityClaim, Profile, Student
from services.audit_service import write_audit_log
from models.schemas import AuthUserContext as AuthUser
from services.auth_service import get_current_user, require_admin, resolve_student_identity as resolve_student_for_profile

router = APIRouter()
settings = get_settings()


class DevLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    role: str = Field(default="student", pattern="^(student|admin|super_admin)$")


class ClaimIndexRequest(BaseModel):
    claimed_index_number: str = Field(..., min_length=5, max_length=24)
    note: str | None = Field(default=None, max_length=500)


class ReviewClaimRequest(BaseModel):
    status: str = Field(..., pattern="^(approved|rejected)$")
    review_note: str | None = Field(default=None, max_length=500)


@router.get("/me")
async def get_me(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    student = None
    if user.student_id:
        student = db.get(Student, user.student_id)
    elif user.profile_id:
        profile = db.get(Profile, user.profile_id)
        if profile:
            student = resolve_student_for_profile(db, profile, email_verified=True)

    return {
        "profile_id": user.profile_id,
        "email": user.email,
        "role": user.role,
        "student_id": student.id if student else None,
        "index_number": student.index_number if student else None,
        "full_name": student.full_name if student else None,
        "degree_program_code": student.degree_program_code if student else None,
        "batch_year": student.batch_year if student else None,
        "claim_required": (user.role == "student" and student is None),
    }


@router.post("/dev-login")
async def dev_login(payload: DevLoginRequest, db: Session = Depends(get_db)):
    """Strictly gated local development login endpoint. Returns 404 in production."""
    if not settings.is_dev_auth_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    email = payload.email.strip().lower()
    profile = db.scalar(select(Profile).where(Profile.email == email))
    if not profile:
        profile = Profile(email=email, role=payload.role, is_active=True)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    elif profile.role != payload.role:
        profile.role = payload.role
        db.commit()
        db.refresh(profile)

    student = resolve_student_for_profile(db, profile, email_verified=True) if payload.role == "student" else None
    token = create_dev_token(user_id=profile.id, email=profile.email, role=profile.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": profile.role,
        "email": profile.email,
        "index_number": student.index_number if student else None,
    }


@router.post("/claim-index")
async def submit_index_claim(
    payload: ClaimIndexRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    idx = payload.claimed_index_number.strip().upper()
    existing = db.scalar(
        select(IdentityClaim).where(
            IdentityClaim.auth_user_id == user.profile_id,
            IdentityClaim.claimed_index_number == idx,
            IdentityClaim.status == "pending",
        )
    )
    if existing:
        return {"id": existing.id, "status": existing.status, "claimed_index_number": existing.claimed_index_number}

    claim = IdentityClaim(
        auth_user_id=user.profile_id,
        email=user.email,
        claimed_index_number=idx,
        status="pending",
        review_note=payload.note,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)

    write_audit_log(
        db,
        action="identity_claim.submitted",
        entity_type="identity_claim",
        entity_id=str(claim.id),
        actor_user_id=user.profile_id,
        actor_email=user.email,
        after_data={"claimed_index_number": idx},
        ip_address=request.client.host if request.client else None,
    )
    return {"id": claim.id, "status": claim.status, "claimed_index_number": claim.claimed_index_number}


@router.get("/claims", dependencies=[Depends(require_admin)])
async def list_identity_claims(status_filter: str | None = None, db: Session = Depends(get_db)):
    stmt = select(IdentityClaim).order_by(IdentityClaim.created_at.desc())
    if status_filter:
        stmt = stmt.where(IdentityClaim.status == status_filter)
    claims = db.scalars(stmt).all()
    return [
        {
            "id": c.id,
            "auth_user_id": c.auth_user_id,
            "email": c.email,
            "claimed_index_number": c.claimed_index_number,
            "status": c.status,
            "review_note": c.review_note,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "reviewed_at": c.reviewed_at.isoformat() if c.reviewed_at else None,
        }
        for c in claims
    ]


@router.patch("/claims/{claim_id}")
async def review_identity_claim(
    claim_id: int,
    payload: ReviewClaimRequest,
    request: Request,
    admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    claim = db.get(IdentityClaim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Identity claim not found")

    claim.status = payload.status
    claim.review_note = payload.review_note
    claim.reviewed_by = admin.profile_id
    claim.reviewed_at = datetime.now(timezone.utc)

    if payload.status == "approved":
        student = db.scalar(select(Student).where(Student.index_number == claim.claimed_index_number))
        if not student:
            raise HTTPException(status_code=404, detail=f"Student {claim.claimed_index_number} not found in roster")
        student.auth_user_id = claim.auth_user_id
        student.university_email = claim.email
        student.name_pending = False

    db.commit()
    write_audit_log(
        db,
        action=f"identity_claim.{payload.status}",
        entity_type="identity_claim",
        entity_id=str(claim.id),
        actor_user_id=admin.profile_id,
        actor_email=admin.email,
        after_data={"status": payload.status, "claimed_index_number": claim.claimed_index_number},
        ip_address=request.client.host if request.client else None,
    )
    return {"id": claim.id, "status": claim.status}
