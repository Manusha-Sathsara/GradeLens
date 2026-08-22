"""Authentication, RBAC, and hybrid 3-way student identity resolution."""
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.config import Settings, get_settings
from core.security import decode_bearer_token
from database.connection import get_db
from models.database_models import Profile, Student
from models.schemas import AuthUserContext

bearer_scheme = HTTPBearer(auto_error=False)
VALID_APP_ROLES = {"student", "admin", "super_admin"}


def _extract_claim_role(claims: Dict[str, Any]) -> str:
    app_meta = claims.get("app_metadata") or {}
    candidate = app_meta.get("role") or claims.get("role") or "student"
    if candidate in VALID_APP_ROLES:
        return candidate
    # Supabase sets top-level `role: "authenticated"` on regular user JWTs.
    return "student"


def _sync_profile(
    db: Session,
    *,
    auth_user_id: str,
    email: str,
    claim_role: str,
    full_name: Optional[str] = None,
) -> Profile:
    normalized_email = email.strip().lower()
    profile = db.scalar(
        select(Profile).where(
            (Profile.auth_user_id == auth_user_id) | (func.lower(Profile.email) == normalized_email)
        )
    )
    if profile is None:
        profile = Profile(
            auth_user_id=auth_user_id,
            email=normalized_email,
            full_name=full_name,
            role=claim_role,
            is_active=True,
        )
        db.add(profile)
        db.flush()
    else:
        changed = False
        if not profile.auth_user_id:
            profile.auth_user_id = auth_user_id
            changed = True
        if normalized_email and profile.email != normalized_email:
            profile.email = normalized_email
            changed = True
        if full_name and not profile.full_name:
            profile.full_name = full_name
            changed = True
        if changed:
            db.flush()
    return profile


def resolve_student_identity(
    db: Session,
    *,
    auth_user_id: str,
    email: str,
    profile: Profile,
    settings: Optional[Settings] = None,
) -> tuple[Optional[Student], str]:
    """
    Hybrid 3-way student identity resolution:
      1. Exact auth_user_id match on students
      2. Exact university_email match on students
      3. Allowed university domain prefix match against students.index_number
      4. Otherwise return (None, "claim_required")
    """
    cfg = settings or get_settings()
    normalized_email = email.strip().lower()

    # 1. Exact auth_user_id match
    student = db.scalar(select(Student).where(Student.auth_user_id == auth_user_id))
    if student is not None:
        if not student.profile_id:
            student.profile_id = profile.id
            db.flush()
        return student, "auth_user_id"

    # 2. Exact university_email match
    if normalized_email:
        student = db.scalar(
            select(Student).where(func.lower(Student.university_email) == normalized_email)
        )
        if student is not None:
            student.auth_user_id = auth_user_id
            student.profile_id = profile.id
            db.flush()
            return student, "university_email"

    # 3. Allowed university domain prefix -> index_number match
    if "@" in normalized_email:
        local_part, domain = normalized_email.split("@", 1)
        if domain in cfg.allowed_student_domains_list and local_part:
            student = db.scalar(
                select(Student).where(func.lower(Student.index_number) == local_part.lower())
            )
            if student is not None and not student.auth_user_id:
                student.auth_user_id = auth_user_id
                student.profile_id = profile.id
                if not student.university_email:
                    student.university_email = normalized_email
                db.flush()
                return student, "domain_prefix"

    # 4. Fallback: explicit claim workflow required
    return None, "claim_required"


def resolve_user_from_claims(
    db: Session,
    claims: Dict[str, Any],
    *,
    settings: Optional[Settings] = None,
) -> AuthUserContext:
    """Resolve authenticated profile & linked student context from verified JWT claims."""
    auth_user_id = str(claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    if not auth_user_id or not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing required subject or email claims",
        )

    user_meta = claims.get("user_metadata") or {}
    full_name = user_meta.get("full_name") or claims.get("name")
    claim_role = _extract_claim_role(claims)

    profile = _sync_profile(
        db,
        auth_user_id=auth_user_id,
        email=email,
        claim_role=claim_role,
        full_name=full_name,
    )
    if not profile.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    effective_role = profile.role if profile.role in VALID_APP_ROLES else claim_role

    if effective_role in ("admin", "super_admin"):
        db.commit()
        return AuthUserContext(
            auth_user_id=auth_user_id,
            email=profile.email,
            role=effective_role,  # type: ignore[arg-type]
            profile_id=profile.id,
            resolution_method="admin_profile",
            claim_required=False,
        )

    student, method = resolve_student_identity(
        db,
        auth_user_id=auth_user_id,
        email=profile.email,
        profile=profile,
        settings=settings,
    )
    db.commit()

    return AuthUserContext(
        auth_user_id=auth_user_id,
        email=profile.email,
        role="student",
        profile_id=profile.id,
        student_id=student.id if student else None,
        index_number=student.index_number if student else None,
        resolution_method=method,  # type: ignore[arg-type]
        claim_required=(student is None),
    )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthUserContext:
    """FastAPI dependency returning the authenticated user context."""
    settings = get_settings()
    if credentials is not None and credentials.credentials:
        claims = decode_bearer_token(credentials.credentials)
        return resolve_user_from_claims(db, claims)

    # Strictly gated local-development header auth (ignored completely in production)
    if settings.is_dev_auth_enabled:
        dev_role = request.headers.get("X-Dev-Role", "").strip().lower()
        dev_index = request.headers.get("X-Dev-Index", "").strip().upper()
        if dev_role in VALID_APP_ROLES:
            if dev_role in ("admin", "super_admin"):
                profile = _sync_profile(
                    db,
                    auth_user_id="dev-admin",
                    email="admin@foc.sab.ac.lk",
                    claim_role=dev_role,
                    full_name="Registry Administrator",
                )
                db.commit()
                return AuthUserContext(
                    auth_user_id="dev-admin",
                    email=profile.email,
                    role=dev_role,  # type: ignore[arg-type]
                    profile_id=profile.id,
                    resolution_method="admin_profile",
                    claim_required=False,
                )
            student = None
            if dev_index:
                student = db.scalar(select(Student).where(Student.index_number == dev_index))
            if student is None:
                student = db.scalar(select(Student).order_by(Student.index_number.asc()).limit(1))
            if student is not None:
                return AuthUserContext(
                    auth_user_id=f"dev-{student.index_number.lower()}",
                    email=student.university_email or f"{student.index_number.lower()}@ms.sab.ac.lk",
                    role="student",
                    profile_id=None,
                    student_id=student.id,
                    index_number=student.index_number,
                    resolution_method="domain_prefix",
                    claim_required=False,
                )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )


def require_admin(
    current_user: AuthUserContext = Depends(get_current_user),
) -> AuthUserContext:
    """Ensure authenticated user holds admin or super_admin role."""
    if current_user.role not in ("admin", "super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required",
        )
    return current_user


def require_super_admin(
    current_user: AuthUserContext = Depends(get_current_user),
) -> AuthUserContext:
    """Ensure authenticated user holds super_admin role."""
    if current_user.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super administrator access required",
        )
    return current_user


def assert_student_owner(
    current_user: AuthUserContext,
    target_student: Student,
) -> None:
    """Prevent IDOR: allow admins, or the student who owns target_student."""
    if current_user.role in ("admin", "super_admin"):
        return
    if current_user.student_id is not None and current_user.student_id == target_student.id:
        return
    if (
        current_user.index_number
        and current_user.index_number.lower() == target_student.index_number.lower()
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access another student's academic record",
    )
