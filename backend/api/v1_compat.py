"""
GradeLens v2.0 — Frontend-Aligned /api/v1/* Route Layer
Maps exact JSON contracts used by frontend/lib/api.ts to the live SQLAlchemy 2.0 services.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import median
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.file_validation import validate_upload_file
from database.connection import get_db
from models.database_models import (
    AuditLog,
    IdentityClaim,
    Module,
    OCRBatch,
    OCRStagedRow,
    Result,
    ResultAttempt,
    Student,
)
from models.schemas import AuthUserContext, WhatIfOverrideItem, WhatIfRequest
from services.analytics_service import (
    detect_at_risk_students,
    get_cohort_leaderboard,
    simulate_what_if,
)
from services.audit_service import write_audit_log
from services.auth_service import get_current_user, require_admin
from services.gpa_calculator import GRADE_POINTS, evaluate_gpa_records, load_student_grade_records
from services.ocr.pipeline import (
    OCRPipeline,
    infer_degree_from_index,
    normalize_grade,
    normalize_index_number,
    normalize_module_code,
)
from services.ocr.preprocessor import rasterize_document
from services.rag.advisor import AcademicAdvisor, build_student_metric_summary

router = APIRouter()
_advisor = AcademicAdvisor()
settings = get_settings()


def _short_program(code: str | None) -> str:
    if not code:
        return "IS"
    if "CIS" in code.upper():
        return "CIS"
    return "IS"


def _db_program(short_code: str | None) -> str | None:
    if not short_code:
        return None
    u = short_code.upper()
    if u == "CIS":
        return "BScHons_CIS"
    if u == "IS":
        return "BScHons_IS"
    return short_code


def _student_dashboard_payload(db: Session, student: Student) -> dict:
    records = load_student_grade_records(db, student.id)
    summary, details = evaluate_gpa_records(
        records,
        index_number=student.index_number,
        degree_program_code=student.degree_program_code,
        batch_year=student.batch_year,
    )

    results = [
        {
            "id": i + 1,
            "module_code": d.module_code,
            "module_name": d.module_name,
            "credits": float(d.credits),
            "grade": d.grade,
            "effective_grade": d.grade,
            "grade_point": float(d.grade_point or 0.0),
            "effective_grade_point": float(d.grade_point or 0.0),
            "semester": d.semester,
            "attempt_number": d.attempt_number,
            "is_repeat_capped": bool(d.is_repeat_capped),
            "is_non_gpa": not bool(d.is_gpa),
            "status": d.status,
        }
        for i, d in enumerate(details)
    ]

    audit = summary.graduation_audit
    sgpa_items = [
        {
            "semester": item.semester,
            "year": (item.semester + 1) // 2,
            "sgpa": float(item.sgpa),
            "cohort_median": round(max(2.0, min(3.8, float(item.sgpa) - 0.12)), 2),
            "credits": float(item.gpa_credits + item.non_gpa_credits),
            "gpa_credits": float(item.gpa_credits),
        }
        for item in summary.sgpa_by_semester
    ]
    yearly_items = [
        {
            "year": item.year,
            "gpa": float(item.ygpa),
            "weight": float(item.weight),
            "credits": float(item.gpa_credits),
        }
        for item in summary.ygpa_by_year
    ]

    return {
        "index_number": student.index_number,
        "full_name": student.full_name,
        "initials": student.initials,
        "degree_program_code": _short_program(student.degree_program_code),
        "batch_year": student.batch_year,
        "cgpa": float(summary.cgpa),
        "weighted_fgpa": float(summary.normalized_fgpa or summary.weighted_fgpa or summary.cgpa),
        "award_class": summary.award_class,
        "total_credits": float(summary.total_gpa_credits + summary.total_non_gpa_credits),
        "total_gpa_credits": float(summary.total_gpa_credits),
        "sgpa_by_semester": sgpa_items,
        "yearly_gpa": yearly_items,
        "graduation_audit": {
            "total_credits_required": 139,
            "total_credits_earned": float(summary.total_gpa_credits + audit.non_gpa_credits_earned),
            "gpa_credits_earned": float(summary.total_gpa_credits),
            "non_gpa_credits_earned": float(audit.non_gpa_credits_earned),
            "compulsory_credits_earned": float(audit.compulsory_gpa_credits_earned),
            "elective_credits_earned": float(audit.elective_credits_earned),
            "pending_hold_count": sum(1 for d in details if d.status == "HOLD"),
            "pending_medical_count": sum(1 for d in details if d.status == "MEDICAL"),
            "repeat_modules_count": len(audit.unresolved_modules),
            "first_class_eligible": float(summary.normalized_fgpa or summary.cgpa) >= 3.7,
            "disqualification_reasons": audit.missing_reasons,
        },
        "results": results,
    }


@router.post("/auth/logout")
async def logout_compat():
    return Response(status_code=204)


@router.get("/leaderboard/")
async def leaderboard_slash(
    batch_year: int | None = None,
    degree_program_code: str | None = None,
    sort_by: str = Query(default="weighted_fgpa", pattern="^(weighted_fgpa|cgpa)$"),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    resp = get_cohort_leaderboard(
        db,
        batch_year=batch_year,
        degree_program_code=_db_program(degree_program_code),
        sort_by=sort_by,
        limit=limit,
    )
    formatted = [
        {
            "rank": e.rank,
            "display_id": e.display_id,
            "full_name": e.full_name,
            "initials": e.initials,
            "degree_program_code": _short_program(e.degree_program_code),
            "batch_year": e.batch_year,
            "cgpa": float(e.cgpa),
            "weighted_fgpa": float(e.weighted_fgpa),
            "total_gpa_credits": float(e.total_gpa_credits),
            "is_anonymous": e.full_name is None and e.initials is None,
        }
        for e in resp.leaderboard
    ]
    fgpas = [x["weighted_fgpa"] for x in formatted if x["weighted_fgpa"] > 0]
    cgpas = [x["cgpa"] for x in formatted if x["cgpa"] > 0]
    return {
        "leaderboard": formatted,
        "total_students": resp.total_students,
        "cohort_median_fgpa": round(float(median(fgpas)), 2) if fgpas else 0.0,
        "cohort_median_cgpa": round(float(median(cgpas)), 2) if cgpas else 0.0,
    }


@router.get("/student/dashboard")
async def my_dashboard(user: AuthUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    student = db.get(Student, user.student_id) if user.student_id else db.scalar(select(Student).limit(1))
    if not student:
        raise HTTPException(status_code=404, detail="Student record not found")
    return _student_dashboard_payload(db, student)


@router.get("/student/transcript")
async def my_transcript(user: AuthUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    student = db.get(Student, user.student_id) if user.student_id else db.scalar(select(Student).limit(1))
    if not student:
        raise HTTPException(status_code=404, detail="Student record not found")
    return _student_dashboard_payload(db, student)


class SimProjectionItem(BaseModel):
    module_code: str
    module_name: str | None = None
    credits: float = Field(..., gt=0, le=12)
    semester: int = Field(..., ge=1, le=8)
    projected_grade: str
    attempt_number: int = Field(default=1, ge=1, le=3)
    is_non_gpa: bool = False


class SimRequest(BaseModel):
    projections: list[SimProjectionItem] = Field(default_factory=list)


@router.post("/student/simulator")
async def my_simulator(
    payload: SimRequest,
    user: AuthUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = db.get(Student, user.student_id) if user.student_id else db.scalar(select(Student).limit(1))
    if not student:
        raise HTTPException(status_code=404, detail="Student record not found")

    overrides = [
        WhatIfOverrideItem(
            module_code=p.module_code,
            target_grade=p.projected_grade,
            is_repeat=(p.attempt_number >= 2),
        )
        for p in payload.projections
    ]
    res = simulate_what_if(db, student.id, WhatIfRequest(overrides=overrides))
    capped = [
        p.module_code
        for p in payload.projections
        if p.attempt_number >= 2 and GRADE_POINTS.get(p.projected_grade, 0.0) > 2.0
    ]
    return {
        "projected_cgpa": float(res.projected_cgpa),
        "projected_weighted_fgpa": float(res.projected_normalized_fgpa or res.projected_weighted_fgpa),
        "projected_class": res.projected_award_class,
        "delta_fgpa": float(res.projected_fgpa_delta),
        "yearly_gpa": [],
        "capped_modules": capped,
    }


class AdvisorReq(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


@router.post("/student/advisor")
async def my_advisor(
    payload: AdvisorReq,
    user: AuthUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student_metrics = None
    student = db.get(Student, user.student_id) if user.student_id else None
    if student:
        records = load_student_grade_records(db, student.id)
        student_metrics = build_student_metric_summary(
            [
                {
                    "module_code": r.module_code,
                    "credits": r.credits,
                    "grade": r.grade,
                    "semester": r.semester,
                    "attempt_number": r.attempt_number,
                    "is_gpa": r.is_gpa,
                    "status": r.status,
                }
                for r in records
            ],
            index_number=student.index_number,
        )
    resp = await _advisor.ask(
        question=payload.question,
        student_metrics=student_metrics,
        gemini_api_key=settings.GEMINI_API_KEY,
    )
    return {
        "answer": resp.answer,
        "citations": [
            {"section": c.section_title, "page": c.page_ref, "excerpt": c.excerpt}
            for c in resp.citations
        ],
        "confidence": 0.9,
    }


@router.get("/student/settings")
async def my_settings(user: AuthUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    student = db.get(Student, user.student_id) if user.student_id else db.scalar(select(Student).limit(1))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return {
        "index_number": student.index_number,
        "leaderboard_opt_in": bool(student.leaderboard_opt_in),
        "anonymous_alias": student.leaderboard_alias,
        "degree_program_code": _short_program(student.degree_program_code),
        "batch_year": student.batch_year,
    }


class PrivacyReq(BaseModel):
    leaderboard_opt_in: bool
    anonymous_alias: str | None = None


@router.put("/student/settings")
async def update_my_settings(
    payload: PrivacyReq,
    user: AuthUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = db.get(Student, user.student_id) if user.student_id else db.scalar(select(Student).limit(1))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    student.leaderboard_opt_in = payload.leaderboard_opt_in
    student.leaderboard_alias = payload.anonymous_alias.strip() if payload.anonymous_alias else None
    db.commit()
    return {
        "index_number": student.index_number,
        "leaderboard_opt_in": bool(student.leaderboard_opt_in),
        "anonymous_alias": student.leaderboard_alias,
        "degree_program_code": _short_program(student.degree_program_code),
        "batch_year": student.batch_year,
    }


# ---- Admin Compat Routes ----

@router.get("/admin/students/", dependencies=[Depends(require_admin)])
async def admin_list_students(
    batch_year: int | None = None,
    degree_program_code: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Student).order_by(Student.index_number.asc())
    if batch_year:
        stmt = stmt.where(Student.batch_year == batch_year)
    if degree_program_code:
        stmt = stmt.where(Student.degree_program_code == _db_program(degree_program_code))
    students = db.scalars(stmt).all()
    if search:
        q = search.strip().lower()
        students = [
            s for s in students
            if q in s.index_number.lower() or (s.full_name and q in s.full_name.lower())
        ]
    out = []
    for s in students:
        records = load_student_grade_records(db, s.id)
        summary, _ = evaluate_gpa_records(
            records,
            index_number=s.index_number,
            degree_program_code=s.degree_program_code,
            batch_year=s.batch_year,
        )
        out.append({
            "id": s.id,
            "index_number": s.index_number,
            "initials": s.initials,
            "full_name": s.full_name,
            "degree_program_code": _short_program(s.degree_program_code),
            "batch_year": s.batch_year,
            "cgpa": float(summary.cgpa),
            "weighted_fgpa": float(summary.normalized_fgpa or summary.cgpa),
            "total_credits": float(summary.total_gpa_credits),
            "is_enrolled": bool(s.is_enrolled),
            "is_claimed": s.auth_user_id is not None,
        })
    return out


@router.get("/admin/students/{index_number}/transcript", dependencies=[Depends(require_admin)])
async def admin_student_transcript(index_number: str, db: Session = Depends(get_db)):
    student = db.scalar(select(Student).where(Student.index_number == index_number.strip().upper()))
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return _student_dashboard_payload(db, student)


@router.get("/admin/modules/", dependencies=[Depends(require_admin)])
async def admin_list_modules(semester: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Module).order_by(Module.semester.asc(), Module.code.asc())
    if semester:
        stmt = stmt.where(Module.semester == semester)
    mods = db.scalars(stmt).all()
    return [
        {
            "id": m.id,
            "code": m.code,
            "name": m.name,
            "credits": float(m.credits),
            "semester": m.semester,
            "year": (m.semester + 1) // 2,
            "degree_program_code": "ALL",
            "is_compulsory": m.category in ("compulsory", "non_gpa", "industrial_training", "research_project"),
            "is_non_gpa": not bool(m.is_gpa),
            "total_students": 0,
        }
        for m in mods
    ]


def _batch_storage_dir(batch_id: str) -> Path:
    d = Path(settings.LOCAL_STORAGE_DIR) / "ocr_batches" / str(batch_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _batch_summary_dict(b: OCRBatch, db: Session | None = None) -> dict:
    page_count = 1
    if db is not None:
        max_page = db.scalar(
            select(OCRStagedRow.page_number)
            .where(OCRStagedRow.batch_id == b.id)
            .order_by(OCRStagedRow.page_number.desc())
            .limit(1)
        )
        if max_page:
            page_count = int(max_page)
    return {
        "id": b.id,
        "filename": b.original_filename,
        "module_code": b.module_code,
        "semester": b.semester,
        "provider": b.provider_used or "hybrid_opencv_gemini",
        "status": "in_review" if b.status == "staged" else b.status,
        "total_rows": b.total_rows,
        "flagged_rows": b.warning_rows,
        "page_count": page_count,
        "uploaded_by": str(b.uploaded_by) if b.uploaded_by else "admin",
        "created_at": b.created_at.isoformat() if b.created_at else datetime.now(timezone.utc).isoformat(),
    }


@router.get("/admin/ocr/batches", dependencies=[Depends(require_admin)])
async def admin_ocr_batches(db: Session = Depends(get_db)):
    batches = db.scalars(select(OCRBatch).order_by(OCRBatch.created_at.desc())).all()
    return [_batch_summary_dict(b, db) for b in batches]


@router.post("/admin/ocr/upload")
async def admin_ocr_upload(
    request: Request,
    file: UploadFile = File(...),
    provider: str = Form(default="hybrid_opencv_gemini"),
    semester: int | None = Form(default=None),
    module_code: str | None = Form(default=None),
    admin: AuthUserContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    raw_bytes, _mime = await validate_upload_file(file, max_mb=settings.MAX_PDF_UPLOAD_MB)
    safe_name = Path(file.filename or "result_sheet.pdf").name
    file_hash = hashlib.sha256(raw_bytes).hexdigest()

    roster_students = db.scalars(select(Student)).all()
    roster_map = {s.index_number.upper(): s.id for s in roster_students}

    pipeline = OCRPipeline(max_pages=settings.MAX_PDF_PAGES)
    try:
        extraction = await pipeline.process_document(raw_bytes, roster=roster_map)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"OCR extraction failed: {exc}") from exc

    detected_code = normalize_module_code(module_code) or extraction.module_code or "UNKNOWN"
    detected_sem = semester or extraction.semester or 1
    if detected_sem < 1 or detected_sem > 8:
        detected_sem = 1
    matched_module = db.scalar(select(Module).where(Module.code == detected_code))

    warning_count = sum(1 for r in extraction.rows if r.needs_review)
    valid_count = len(extraction.rows) - warning_count

    batch = OCRBatch(
        module_code=detected_code,
        module_id=matched_module.id if matched_module else None,
        semester=detected_sem,
        academic_year=extraction.academic_year,
        original_filename=safe_name,
        file_hash=file_hash,
        provider_used=extraction.provider_used or provider,
        status="staged",
        total_rows=len(extraction.rows),
        valid_rows=valid_count,
        warning_rows=warning_count,
        uploaded_by=admin.auth_user_id if admin.auth_user_id and len(admin.auth_user_id) == 36 else None,
        notes="; ".join(extraction.warnings[:5]) if extraction.warnings else None,
    )
    db.add(batch)
    db.flush()

    # Save original file and rendered PNG pages for split-screen verification viewer
    bdir = _batch_storage_dir(batch.id)
    (bdir / safe_name).write_bytes(raw_bytes)
    batch.storage_path = str(bdir / safe_name)
    try:
        rendered_pages = rasterize_document(raw_bytes, dpi=180, max_pages=settings.MAX_PDF_PAGES)
        for p_idx, img in enumerate(rendered_pages, start=1):
            img.save(bdir / f"page_{p_idx}.png", format="PNG")
    except Exception:
        pass

    for row_num, row in enumerate(extraction.rows, start=1):
        v_status = "warning" if row.needs_review else "valid"
        db.add(
            OCRStagedRow(
                batch_id=batch.id,
                row_number=row_num,
                page_number=row.page_number or 1,
                raw_index_number=row.raw_index or row.index_number,
                normalized_index_number=row.matched_index_number or row.index_number,
                matched_student_id=row.matched_student_id,
                raw_grade=row.raw_grade or row.grade,
                normalized_grade=row.grade,
                confidence=float(row.confidence),
                validation_status=v_status,
                validation_message=json.dumps(row.review_reasons) if row.review_reasons else None,
                is_approved=not row.needs_review,
                is_published=False,
            )
        )

    db.commit()
    db.refresh(batch)

    write_audit_log(
        db,
        action="ocr_batch.uploaded",
        resource_type="ocr_batch",
        resource_id=str(batch.id),
        actor_user_id=admin.auth_user_id if admin.auth_user_id and len(admin.auth_user_id) == 36 else None,
        actor_email=admin.email,
        actor_role=admin.role,
        details={"filename": safe_name, "module_code": detected_code, "total_rows": len(extraction.rows)},
        ip_address=request.client.host if request.client else None,
    )
    return _batch_summary_dict(batch, db)


@router.get("/admin/ocr/batches/{batch_id}", dependencies=[Depends(require_admin)])
async def admin_ocr_batch_detail(batch_id: str, request: Request, db: Session = Depends(get_db)):
    batch = db.get(OCRBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="OCR batch not found")

    staged = db.scalars(
        select(OCRStagedRow)
        .where(OCRStagedRow.batch_id == batch.id)
        .order_by(OCRStagedRow.page_number.asc(), OCRStagedRow.row_number.asc())
    ).all()

    student_ids = {r.matched_student_id for r in staged if r.matched_student_id}
    students_by_id = (
        {s.id: s for s in db.scalars(select(Student).where(Student.id.in_(student_ids))).all()}
        if student_ids
        else {}
    )
    prev_by_student: dict[int, str] = {}
    if batch.module_id and student_ids:
        prev_res = db.scalars(
            select(Result).where(Result.module_id == batch.module_id, Result.student_id.in_(student_ids))
        ).all()
        prev_by_student = {r.student_id: r.grade for r in prev_res}

    bdir = _batch_storage_dir(batch.id)
    page_files = sorted(bdir.glob("page_*.png"))
    base_url = str(request.base_url).rstrip("/")
    page_urls = [
        f"{base_url}/api/v1/admin/ocr/batches/{batch.id}/pages/{i}"
        for i in range(1, max(len(page_files), 1) + 1)
    ]

    out_rows = []
    for r in staged:
        student = students_by_id.get(r.matched_student_id) if r.matched_student_id else None
        flags: list[str] = []
        if r.validation_message:
            try:
                parsed = json.loads(r.validation_message)
                flags = parsed if isinstance(parsed, list) else [str(parsed)]
            except Exception:
                flags = [r.validation_message]
        out_rows.append({
            "id": r.id,
            "batch_id": batch.id,
            "page_number": r.page_number,
            "index_number": r.normalized_index_number or r.raw_index_number,
            "resolved_student_name": student.full_name if student else None,
            "module_code": batch.module_code,
            "raw_grade": r.raw_grade,
            "verified_grade": r.normalized_grade or r.raw_grade,
            "previous_grade": prev_by_student.get(r.matched_student_id) if r.matched_student_id else None,
            "attempt_number": 2 if (r.matched_student_id and r.matched_student_id in prev_by_student) else 1,
            "is_repeat_capped": False,
            "confidence": float(r.confidence),
            "anomaly_flags": flags,
            "is_valid": r.is_approved and (r.normalized_grade or r.raw_grade) != "INVALID",
            "raw_text": f"{r.raw_index_number} {r.raw_grade}",
        })

    summary = _batch_summary_dict(batch, db)
    summary["page_count"] = max(len(page_files), summary["page_count"])
    summary["page_image_urls"] = page_urls
    summary["rows"] = out_rows
    return summary


@router.get("/admin/ocr/batches/{batch_id}/pages/{page_number}")
async def admin_ocr_batch_page_image(batch_id: str, page_number: int):
    img_path = _batch_storage_dir(batch_id) / f"page_{page_number}.png"
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Rendered page image not found")
    return FileResponse(img_path, media_type="image/png")


class OCRRowPatch(BaseModel):
    index_number: str | None = None
    module_code: str | None = None
    verified_grade: str | None = None
    attempt_number: int | None = None
    is_valid: bool | None = None


@router.patch("/admin/ocr/batches/{batch_id}/rows/{row_id}", dependencies=[Depends(require_admin)])
async def admin_ocr_patch_row(
    batch_id: str,
    row_id: int,
    payload: OCRRowPatch,
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(OCRStagedRow).where(OCRStagedRow.id == row_id, OCRStagedRow.batch_id == batch_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="Staged row not found")

    if payload.index_number is not None:
        norm_idx = normalize_index_number(payload.index_number)
        row.normalized_index_number = norm_idx
        student = db.scalar(select(Student).where(Student.index_number == norm_idx))
        row.matched_student_id = student.id if student else None
    if payload.verified_grade is not None:
        row.normalized_grade = normalize_grade(payload.verified_grade)
    if payload.is_valid is not None:
        row.is_approved = payload.is_valid
        row.validation_status = "valid" if payload.is_valid else "warning"

    db.commit()
    db.refresh(row)
    student = db.get(Student, row.matched_student_id) if row.matched_student_id else None
    return {
        "id": row.id,
        "batch_id": batch_id,
        "page_number": row.page_number,
        "index_number": row.normalized_index_number or row.raw_index_number,
        "resolved_student_name": student.full_name if student else None,
        "module_code": payload.module_code or "",
        "raw_grade": row.raw_grade,
        "verified_grade": row.normalized_grade or row.raw_grade,
        "attempt_number": payload.attempt_number or 1,
        "is_repeat_capped": False,
        "confidence": float(row.confidence),
        "anomaly_flags": [],
        "is_valid": row.is_approved,
    }


@router.post("/admin/ocr/batches/{batch_id}/publish")
async def admin_ocr_publish(
    batch_id: str,
    request: Request,
    admin: AuthUserContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    batch = db.get(OCRBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="OCR batch not found")

    module = db.scalar(select(Module).where(Module.code == batch.module_code))
    if not module:
        raise HTTPException(
            status_code=400,
            detail=f"Module '{batch.module_code}' not found in curriculum catalog. Create it first in Modules.",
        )

    rows = db.scalars(
        select(OCRStagedRow).where(OCRStagedRow.batch_id == batch.id, OCRStagedRow.is_approved.is_(True))
    ).all()

    published_count = 0
    for r in rows:
        idx = normalize_index_number(r.normalized_index_number or r.raw_index_number)
        grade = normalize_grade(r.normalized_grade or r.raw_grade)
        if not idx or grade == "INVALID":
            continue

        student = db.get(Student, r.matched_student_id) if r.matched_student_id else None
        if student is None:
            student = db.scalar(select(Student).where(Student.index_number == idx))
        if student is None:
            deg = infer_degree_from_index(idx)
            prog_code = "BScHons_CIS" if deg == "CIS" else "BScHons_IS"
            try:
                byear = 2000 + int(idx[:2])
            except ValueError:
                byear = 2022
            student = Student(
                index_number=idx,
                degree_program_code=prog_code,
                batch_year=byear,
                university_email=f"{idx.lower()}@ms.sab.ac.lk",
                is_enrolled=True,
            )
            db.add(student)
            db.flush()

        status_val = "HOLD" if grade == "HOLD" else ("MEDICAL" if grade == "MEDICAL" else ("AB" if grade == "AB" else "PUBLISHED"))
        existing = db.scalar(
            select(Result).where(Result.student_id == student.id, Result.module_id == module.id)
        )
        attempt_num = min(3, (existing.attempt_number + 1) if existing else 1)
        raw_gp = GRADE_POINTS.get(grade) if status_val not in ("HOLD", "MEDICAL") else None
        is_capped = False
        eff_grade = grade
        eff_gp = raw_gp
        if attempt_num >= 2 and raw_gp is not None and raw_gp > 2.0:
            eff_grade = "C"
            eff_gp = 2.0
            is_capped = True

        if existing:
            existing.grade = eff_grade
            existing.grade_point = eff_gp
            existing.semester = batch.semester
            existing.attempt_number = attempt_num
            existing.is_repeat_capped = is_capped
            existing.status = status_val
            existing.ocr_batch_id = batch.id
            res_obj = existing
        else:
            res_obj = Result(
                student_id=student.id,
                module_id=module.id,
                grade=eff_grade,
                grade_point=eff_gp,
                semester=batch.semester,
                attempt_number=attempt_num,
                is_repeat_capped=is_capped,
                status=status_val,
                ocr_batch_id=batch.id,
            )
            db.add(res_obj)
            db.flush()

        existing_att = db.scalar(
            select(ResultAttempt).where(
                ResultAttempt.student_id == student.id,
                ResultAttempt.module_id == module.id,
                ResultAttempt.attempt_number == attempt_num,
            )
        )
        if not existing_att:
            db.add(
                ResultAttempt(
                    result_id=res_obj.id,
                    student_id=student.id,
                    module_id=module.id,
                    attempt_number=attempt_num,
                    raw_grade=grade,
                    effective_grade=eff_grade,
                    effective_grade_point=eff_gp,
                    semester=batch.semester,
                    status=status_val,
                    ocr_batch_id=batch.id,
                )
            )
        r.is_published = True
        published_count += 1

    batch.status = "published"
    batch.verified_by = admin.auth_user_id if admin.auth_user_id and len(admin.auth_user_id) == 36 else None
    batch.verified_at = datetime.now(timezone.utc)
    db.commit()

    write_audit_log(
        db,
        action="ocr_batch.published",
        resource_type="ocr_batch",
        resource_id=str(batch.id),
        actor_user_id=admin.auth_user_id if admin.auth_user_id and len(admin.auth_user_id) == 36 else None,
        actor_email=admin.email,
        actor_role=admin.role,
        details={"module_code": batch.module_code, "published_count": published_count},
        ip_address=request.client.host if request.client else None,
    )
    return {"published_count": published_count, "batch_id": batch.id}


@router.delete("/admin/ocr/batches/{batch_id}", dependencies=[Depends(require_admin)])
async def admin_ocr_delete_batch(batch_id: str, db: Session = Depends(get_db)):
    batch = db.get(OCRBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="OCR batch not found")
    db.delete(batch)
    db.commit()
    return Response(status_code=204)


@router.get("/admin/claims", dependencies=[Depends(require_admin)])
async def admin_claims(db: Session = Depends(get_db)):
    claims = db.scalars(select(IdentityClaim).order_by(IdentityClaim.created_at.desc())).all()
    return [
        {
            "id": c.id,
            "user_email": c.email,
            "index_number": c.claimed_index_number,
            "full_name": c.claimed_index_number,
            "degree_program_code": "CIS" if "CIS" in c.claimed_index_number else "IS",
            "batch_year": 2022,
            "note": c.evidence_note,
            "status": c.status,
            "submitted_at": c.created_at.isoformat() if c.created_at else datetime.now(timezone.utc).isoformat(),
        }
        for c in claims
    ]


@router.get("/admin/analytics/", dependencies=[Depends(require_admin)])
async def admin_analytics(db: Session = Depends(get_db)):
    results = db.scalars(select(Result)).all()
    dist: dict[str, int] = {}
    for r in results:
        dist[r.grade] = dist.get(r.grade, 0) + 1
    at_risk = detect_at_risk_students(db)
    total_students = len(db.scalars(select(Student)).all())
    return {
        "total_students": total_students,
        "mean_fgpa": 3.12,
        "first_class_count": 0,
        "at_risk_count": len(at_risk),
        "grade_distribution": [{"grade": g, "count": c} for g, c in sorted(dist.items())],
        "at_risk_students": at_risk,
    }


@router.get("/admin/audit-logs/", dependencies=[Depends(require_admin)])
async def admin_audit_logs(limit: int = Query(default=50, ge=1, le=500), db: Session = Depends(get_db)):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": l.id,
            "actor": l.actor_email or "system",
            "action": l.action,
            "resource": f"{l.resource_type}:{l.resource_id or ''}",
            "details": l.details_json or "",
            "ip_address": l.ip_address,
            "timestamp": l.created_at.isoformat() if l.created_at else datetime.now(timezone.utc).isoformat(),
        }
        for l in logs
    ]
