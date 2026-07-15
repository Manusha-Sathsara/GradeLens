"""
GradeLens v2.0 — Registry, Transcript, GPA, Leaderboard & Analytics Routes (/api/v1)
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_db
from models.database_models import AuditLog, Module, Result, Student
from services.analytics_service import (
    detect_at_risk_students,
    export_senate_csv,
    get_cohort_leaderboard,
    get_module_difficulty_stats,
    simulate_what_if,
)
from services.audit_service import write_audit_log
from models.schemas import AuthUserContext as AuthUser
from services.auth_service import assert_student_owner, get_current_user, require_admin
from services.gpa_calculator import calculate_student_gpa

router = APIRouter()


class PrivacyUpdateRequest(BaseModel):
    leaderboard_anonymous: bool
    anonymous_alias: str | None = Field(default=None, max_length=40)


class WhatIfItem(BaseModel):
    module_code: str
    credits: float = Field(..., gt=0, le=12)
    target_grade: str
    semester: int = Field(..., ge=1, le=8)
    attempt_number: int = Field(default=1, ge=1, le=3)
    is_gpa: bool = True


class WhatIfRequest(BaseModel):
    hypothetical_grades: list[WhatIfItem] = Field(default_factory=list)


class ModulePayload(BaseModel):
    code: str = Field(..., min_length=3, max_length=20)
    name: str = Field(..., min_length=2, max_length=255)
    credits: float = Field(..., gt=0, le=12)
    semester: int = Field(default=1, ge=1, le=8)
    academic_year: int = Field(default=1, ge=1, le=4)
    is_gpa: bool = True
    course_type: str = "compulsory"


@router.get("/leaderboard")
async def leaderboard(
    batch_year: int | None = None,
    degree_program_code: str | None = None,
    metric: str = Query(default="weighted_fgpa", pattern="^(weighted_fgpa|cgpa)$"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Privacy-preserving cohort leaderboard. NEVER exposes full_name, initials, or email."""
    rows = get_cohort_leaderboard(
        db,
        batch_year=batch_year,
        degree_program_code=degree_program_code,
        metric=metric,
        limit=limit,
    )
    return {"leaderboard": rows, "total_students": len(rows), "metric": metric}


@router.get("/students")
async def list_students(
    batch_year: int | None = None,
    degree_program_code: str | None = None,
    search: str | None = None,
    _admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(Student).order_by(Student.index_number.asc())
    if batch_year:
        stmt = stmt.where(Student.batch_year == batch_year)
    if degree_program_code:
        stmt = stmt.where(Student.degree_program_code == degree_program_code.upper())
    students = db.scalars(stmt).all()
    if search:
        q = search.strip().lower()
        students = [
            s for s in students
            if q in s.index_number.lower() or (s.full_name and q in s.full_name.lower())
        ]
    out = []
    for s in students:
        gpa = calculate_student_gpa(db, s.id)
        out.append({
            "id": s.id,
            "index_number": s.index_number,
            "initials": s.initials,
            "full_name": s.full_name,
            "degree_program_code": s.degree_program_code,
            "batch_year": s.batch_year,
            "university_email": s.university_email,
            "is_enrolled": s.is_enrolled,
            "name_pending": s.name_pending,
            "cgpa": gpa["cgpa"],
            "weighted_fgpa": gpa["weighted_fgpa"],
            "total_gpa_credits": gpa["total_gpa_credits"],
            "honours_standing": gpa["honours_standing"],
        })
    return {"students": out, "total": len(out)}


@router.get("/students/{index_number}/transcript")
async def student_transcript(
    index_number: str,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    idx = index_number.strip().upper()
    assert_student_owner(user, idx, db)
    student = db.scalar(select(Student).where(Student.index_number == idx))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    gpa = calculate_student_gpa(db, student.id)
    rows = db.execute(
        select(Result, Module)
        .join(Module, Result.module_id == Module.id)
        .where(Result.student_id == student.id)
        .order_by(Result.semester.asc(), Module.code.asc())
    ).all()

    return {
        "student": {
            "index_number": student.index_number,
            "initials": student.initials,
            "full_name": student.full_name,
            "degree_program_code": student.degree_program_code,
            "batch_year": student.batch_year,
            "leaderboard_anonymous": student.leaderboard_anonymous,
            "anonymous_alias": student.anonymous_alias,
        },
        "gpa": gpa,
        "results": [
            {
                "module_code": mod.code,
                "module_name": mod.name,
                "credits": mod.credits,
                "is_gpa": mod.is_gpa,
                "course_type": mod.course_type,
                "semester": res.semester,
                "raw_grade": res.raw_grade,
                "effective_grade": res.effective_grade,
                "effective_grade_point": res.effective_grade_point,
                "status": res.status,
                "attempt_number": res.attempt_number,
                "is_repeat_capped": res.is_repeat_capped,
                "exam_period": res.exam_period,
            }
            for res, mod in rows
        ],
    }


@router.patch("/students/{index_number}/privacy")
async def update_privacy(
    index_number: str,
    payload: PrivacyUpdateRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    idx = index_number.strip().upper()
    assert_student_owner(user, idx, db)
    student = db.scalar(select(Student).where(Student.index_number == idx))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    student.leaderboard_anonymous = payload.leaderboard_anonymous
    student.anonymous_alias = payload.anonymous_alias.strip() if payload.anonymous_alias else None
    db.commit()
    return {
        "index_number": student.index_number,
        "leaderboard_anonymous": student.leaderboard_anonymous,
        "anonymous_alias": student.anonymous_alias,
    }


@router.post("/students/{index_number}/simulate")
async def simulate(
    index_number: str,
    payload: WhatIfRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    idx = index_number.strip().upper()
    assert_student_owner(user, idx, db)
    student = db.scalar(select(Student).where(Student.index_number == idx))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    result = simulate_what_if(
        db,
        student.id,
        [item.model_dump() for item in payload.hypothetical_grades],
    )
    return result


@router.get("/modules")
async def list_modules(semester: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Module).order_by(Module.semester.asc(), Module.code.asc())
    if semester:
        stmt = stmt.where(Module.semester == semester)
    modules = db.scalars(stmt).all()
    return [
        {
            "id": m.id,
            "code": m.code,
            "name": m.name,
            "credits": m.credits,
            "semester": m.semester,
            "academic_year": m.academic_year,
            "is_gpa": m.is_gpa,
            "course_type": m.course_type,
            "repeat_cap_grade": m.repeat_cap_grade,
        }
        for m in modules
    ]


@router.post("/modules")
async def create_module(
    payload: ModulePayload,
    request: Request,
    admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.scalar(select(Module).where(Module.code == code)):
        raise HTTPException(status_code=400, detail=f"Module {code} already exists")
    mod = Module(
        code=code,
        name=payload.name.strip(),
        credits=payload.credits,
        semester=payload.semester,
        academic_year=payload.academic_year,
        is_gpa=payload.is_gpa,
        course_type=payload.course_type,
    )
    db.add(mod)
    db.commit()
    db.refresh(mod)
    write_audit_log(
        db,
        action="module.created",
        entity_type="module",
        entity_id=str(mod.id),
        actor_user_id=admin.profile_id,
        actor_email=admin.email,
        after_data={"code": mod.code, "credits": mod.credits, "is_gpa": mod.is_gpa},
        ip_address=request.client.host if request.client else None,
    )
    return {"id": mod.id, "code": mod.code, "name": mod.name, "credits": mod.credits}


@router.get("/modules/{module_id}/results", dependencies=[Depends(require_admin)])
async def module_results(module_id: int, db: Session = Depends(get_db)):
    mod = db.get(Module, module_id)
    if not mod:
        raise HTTPException(status_code=404, detail="Module not found")
    rows = db.execute(
        select(Result, Student)
        .join(Student, Result.student_id == Student.id)
        .where(Result.module_id == module_id)
        .order_by(Student.index_number.asc())
    ).all()
    return {
        "module": {"id": mod.id, "code": mod.code, "name": mod.name, "credits": mod.credits, "is_gpa": mod.is_gpa},
        "total_students": len(rows),
        "results": [
            {
                "index_number": s.index_number,
                "full_name": s.full_name,
                "raw_grade": r.raw_grade,
                "effective_grade": r.effective_grade,
                "status": r.status,
                "attempt_number": r.attempt_number,
                "semester": r.semester,
            }
            for r, s in rows
        ],
    }


@router.get("/analytics/overview", dependencies=[Depends(require_admin)])
async def analytics_overview(db: Session = Depends(get_db)):
    return {
        "module_difficulty": get_module_difficulty_stats(db),
        "at_risk_students": detect_at_risk_students(db),
    }


@router.get("/analytics/export/senate-csv", dependencies=[Depends(require_admin)])
async def export_csv(batch_year: int | None = None, db: Session = Depends(get_db)):
    csv_text = export_senate_csv(db, batch_year=batch_year)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="gradelens-senate-report.csv"'},
    )


@router.get("/audit-logs", dependencies=[Depends(require_admin)])
async def list_audit_logs(limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": l.id,
            "actor_email": l.actor_email,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "after_json": l.after_json,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]
