"""
GradeLens v2.0 — OCR Batch Staging, Verification Workbench & Publishing Routes (/api/v1/ocr)
"""
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.file_validation import validate_upload_file as validate_and_read_upload
from database.connection import get_db
from models.database_models import Module, OCRBatch, OCRStagedRow, Result, ResultAttempt, Student
from services.audit_service import write_audit_log
from models.schemas import AuthUserContext as AuthUser
from services.auth_service import require_admin
from services.gpa_calculator import GRADE_POINTS
from services.ocr.pipeline import OCRPipeline, infer_degree_from_index, normalize_grade, normalize_module_code

router = APIRouter()
settings = get_settings()


class StagedRowUpdate(BaseModel):
    index_number: str | None = None
    normalized_grade: str | None = None
    attempt_number: int | None = None
    is_approved: bool | None = None
    create_provisional_student: bool | None = None


@router.get("/batches", dependencies=[Depends(require_admin)])
async def list_batches(db: Session = Depends(get_db)):
    batches = db.scalars(select(OCRBatch).order_by(OCRBatch.created_at.desc())).all()
    return [
        {
            "id": b.id,
            "filename": b.filename,
            "provider_used": b.provider_used,
            "detected_module_code": b.detected_module_code,
            "detected_semester": b.detected_semester,
            "page_count": b.page_count,
            "status": b.status,
            "summary_json": b.summary_json,
            "created_at": b.created_at.isoformat() if b.created_at else None,
            "published_at": b.published_at.isoformat() if b.published_at else None,
        }
        for b in batches
    ]


@router.post("/batches")
async def upload_batch(
    request: Request,
    file: UploadFile = File(...),
    provider: str = Form(default="gemini"),
    admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    raw_bytes, mime_type = await validate_and_read_upload(
        file, max_mb=settings.MAX_PDF_UPLOAD_MB
    )
    storage_dir = Path(settings.LOCAL_STORAGE_DIR)
    storage_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "upload.pdf").name
    dest = storage_dir / f"{int(datetime.now(timezone.utc).timestamp())}_{safe_name}"
    dest.write_bytes(raw_bytes)

    batch = OCRBatch(
        filename=safe_name,
        storage_path=str(dest),
        provider_used=provider,
        status="processing",
        uploaded_by=admin.profile_id,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    roster_indexes = [s.index_number for s in db.scalars(select(Student)).all()]
    students_by_idx = {s.index_number: s for s in db.scalars(select(Student)).all()}

    try:
        pipeline = OCRPipeline()
        extraction = await pipeline.process_bytes(
            data=raw_bytes,
            filename=safe_name,
            roster_indexes=roster_indexes,
            preferred_provider=provider,
        )
        batch.page_count = extraction.page_count
        batch.detected_module_code = normalize_module_code(extraction.module_code or "") or None
        batch.detected_semester = extraction.semester
        batch.detected_exam_period = extraction.exam_period
        batch.provider_used = extraction.provider_used or provider
        batch.status = "needs_review"
        batch.summary_json = {
            "total_rows": sum(len(p.rows) for p in extraction.pages),
            "warnings": extraction.warnings,
            "mime_type": mime_type,
        }

        for page in extraction.pages:
            for row in page.rows:
                matched = students_by_idx.get(row.index_number)
                db.add(
                    OCRStagedRow(
                        batch_id=batch.id,
                        page_number=page.page_number,
                        index_number=row.index_number,
                        matched_student_id=matched.id if matched else None,
                        suggested_index_number=row.suggested_index_number,
                        raw_grade=row.raw_grade,
                        normalized_grade=row.normalized_grade,
                        status_value=row.status,
                        attempt_number=row.attempt_number,
                        degree_program_code=row.degree_program_code or infer_degree_from_index(row.index_number),
                        confidence=row.confidence,
                        handwritten_override=row.handwritten_override,
                        anomaly_reason=row.anomaly_reason,
                        is_approved=not row.handwritten_override and matched is not None,
                        create_provisional_student=matched is None,
                    )
                )
        db.commit()
    except Exception as exc:
        batch.status = "failed"
        batch.summary_json = {"error": str(exc)}
        db.commit()

    write_audit_log(
        db,
        action="ocr_batch.uploaded",
        entity_type="ocr_batch",
        entity_id=str(batch.id),
        actor_user_id=admin.profile_id,
        actor_email=admin.email,
        after_data={"filename": safe_name, "status": batch.status, "provider": batch.provider_used},
        ip_address=request.client.host if request.client else None,
    )
    return {"id": batch.id, "status": batch.status, "provider_used": batch.provider_used, "summary": batch.summary_json}


@router.get("/batches/{batch_id}", dependencies=[Depends(require_admin)])
async def get_batch_detail(batch_id: int, db: Session = Depends(get_db)):
    batch = db.get(OCRBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="OCR batch not found")

    rows = db.scalars(select(OCRStagedRow).where(OCRStagedRow.batch_id == batch_id).order_by(OCRStagedRow.page_number, OCRStagedRow.id)).all()
    out_rows = []
    for r in rows:
        student = db.get(Student, r.matched_student_id) if r.matched_student_id else None
        out_rows.append({
            "id": r.id,
            "page_number": r.page_number,
            "index_number": r.index_number,
            "student_name": student.full_name if student else None,
            "suggested_index_number": r.suggested_index_number,
            "raw_grade": r.raw_grade,
            "normalized_grade": r.normalized_grade,
            "status_value": r.status_value,
            "attempt_number": r.attempt_number,
            "degree_program_code": r.degree_program_code,
            "confidence": r.confidence,
            "handwritten_override": r.handwritten_override,
            "anomaly_reason": r.anomaly_reason,
            "is_approved": r.is_approved,
            "create_provisional_student": r.create_provisional_student,
        })
    return {
        "batch": {
            "id": batch.id,
            "filename": batch.filename,
            "provider_used": batch.provider_used,
            "detected_module_code": batch.detected_module_code,
            "detected_semester": batch.detected_semester,
            "page_count": batch.page_count,
            "status": batch.status,
            "summary_json": batch.summary_json,
        },
        "rows": out_rows,
    }


@router.patch("/batches/{batch_id}/rows/{row_id}", dependencies=[Depends(require_admin)])
async def update_staged_row(batch_id: int, row_id: int, payload: StagedRowUpdate, db: Session = Depends(get_db)):
    row = db.scalar(select(OCRStagedRow).where(OCRStagedRow.id == row_id, OCRStagedRow.batch_id == batch_id))
    if not row:
        raise HTTPException(status_code=404, detail="Staged row not found")

    if payload.index_number is not None:
        row.index_number = payload.index_number.strip().upper()
        student = db.scalar(select(Student).where(Student.index_number == row.index_number))
        row.matched_student_id = student.id if student else None
    if payload.normalized_grade is not None:
        norm, status_val = normalize_grade(payload.normalized_grade)
        row.normalized_grade = norm
        row.status_value = status_val
    if payload.attempt_number is not None:
        row.attempt_number = max(1, min(3, payload.attempt_number))
    if payload.is_approved is not None:
        row.is_approved = payload.is_approved
    if payload.create_provisional_student is not None:
        row.create_provisional_student = payload.create_provisional_student

    db.commit()
    return {"id": row.id, "index_number": row.index_number, "normalized_grade": row.normalized_grade, "is_approved": row.is_approved}


@router.post("/batches/{batch_id}/publish")
async def publish_batch(
    batch_id: int,
    request: Request,
    admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    batch = db.get(OCRBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="OCR batch not found")
    if not batch.detected_module_code:
        raise HTTPException(status_code=400, detail="Batch is missing a valid module code")

    module = db.scalar(select(Module).where(Module.code == batch.detected_module_code))
    if not module:
        raise HTTPException(status_code=404, detail=f"Module {batch.detected_module_code} not found in catalog")

    rows = db.scalars(select(OCRStagedRow).where(OCRStagedRow.batch_id == batch_id, OCRStagedRow.is_approved == True)).all()
    published_count = 0
    provisional_created = 0

    for row in rows:
        student = db.get(Student, row.matched_student_id) if row.matched_student_id else None
        if not student and row.create_provisional_student:
            degree = row.degree_program_code or infer_degree_from_index(row.index_number)
            try:
                batch_yr = 2000 + int(row.index_number[:2])
            except ValueError:
                batch_yr = 2022
            student = Student(
                index_number=row.index_number,
                degree_program_code=degree,
                batch_year=batch_yr,
                university_email=f"{row.index_number.lower()}@ms.sab.ac.lk",
                is_enrolled=True,
                name_pending=True,
            )
            db.add(student)
            db.flush()
            provisional_created += 1

        if not student:
            continue

        raw_grade = row.normalized_grade or row.raw_grade
        status_val = row.status_value or "GRADED"
        attempt_num = max(1, min(3, row.attempt_number or 1))
        is_capped = False
        effective_grade = raw_grade
        eff_gp = GRADE_POINTS.get(raw_grade, 0.0) if status_val not in ("HOLD", "MEDICAL") else None

        if attempt_num >= 2 and status_val == "GRADED" and eff_gp is not None and eff_gp > 2.0:
            effective_grade = "C"
            eff_gp = 2.0
            is_capped = True

        existing_res = db.scalar(
            select(Result).where(Result.student_id == student.id, Result.module_id == module.id)
        )
        if existing_res:
            existing_res.raw_grade = raw_grade
            existing_res.effective_grade = effective_grade
            existing_res.effective_grade_point = eff_gp
            existing_res.status = status_val
            existing_res.attempt_number = attempt_num
            existing_res.is_repeat_capped = is_capped
            existing_res.semester = batch.detected_semester or module.semester
            existing_res.source_batch_id = batch.id
        else:
            db.add(
                Result(
                    student_id=student.id,
                    module_id=module.id,
                    raw_grade=raw_grade,
                    effective_grade=effective_grade,
                    effective_grade_point=eff_gp,
                    status=status_val,
                    semester=batch.detected_semester or module.semester,
                    attempt_number=attempt_num,
                    is_repeat_capped=is_capped,
                    exam_period=batch.detected_exam_period,
                    published=True,
                    source_batch_id=batch.id,
                )
            )

        existing_attempt = db.scalar(
            select(ResultAttempt).where(
                ResultAttempt.student_id == student.id,
                ResultAttempt.module_id == module.id,
                ResultAttempt.attempt_number == attempt_num,
            )
        )
        if not existing_attempt:
            db.add(
                ResultAttempt(
                    student_id=student.id,
                    module_id=module.id,
                    attempt_number=attempt_num,
                    raw_grade=raw_grade,
                    effective_grade=effective_grade,
                    status=status_val,
                    semester=batch.detected_semester or module.semester,
                    exam_period=batch.detected_exam_period,
                    handwritten_override=row.handwritten_override,
                    source_batch_id=batch.id,
                )
            )
        published_count += 1

    batch.status = "published"
    batch.approved_by = admin.profile_id
    batch.published_at = datetime.now(timezone.utc)
    db.commit()

    write_audit_log(
        db,
        action="ocr_batch.published",
        entity_type="ocr_batch",
        entity_id=str(batch.id),
        actor_user_id=admin.profile_id,
        actor_email=admin.email,
        after_data={"published_count": published_count, "provisional_created": provisional_created},
        ip_address=request.client.host if request.client else None,
    )
    return {"status": "published", "published_count": published_count, "provisional_created": provisional_created}
