"""
GradeLens v2.0 — Grounded Student Handbook RAG Advisor Routes (/api/v1/advisor)
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from database.connection import get_db
from models.database_models import Module, Result, Student
from models.schemas import AuthUserContext as AuthUser
from services.auth_service import get_current_user
from services.rag.advisor import AcademicAdvisor, build_student_metric_summary

router = APIRouter()
settings = get_settings()
_advisor = AcademicAdvisor()


class AdvisorAskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)


@router.post("/ask")
async def ask_advisor(
    payload: AdvisorAskRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student_metrics = None
    if user.student_id:
        student = db.get(Student, user.student_id)
        if student:
            rows = db.execute(
                select(Result, Module)
                .join(Module, Result.module_id == Module.id)
                .where(Result.student_id == student.id)
            ).all()
            records = [
                {
                    "module_code": m.code,
                    "credits": m.credits,
                    "grade": r.raw_grade,
                    "semester": r.semester,
                    "attempt_number": r.attempt_number,
                    "is_gpa": m.is_gpa,
                    "status": r.status,
                }
                for r, m in rows
            ]
            student_metrics = build_student_metric_summary(records, index_number=student.index_number)

    response = await _advisor.ask(
        question=payload.question,
        student_metrics=student_metrics,
        gemini_api_key=settings.GEMINI_API_KEY,
    )
    return response.model_dump()
