"""Standalone OCR Worker microservice wrapping PaddleOCR / Surya for GradeLens."""

from __future__ import annotations

import hmac
import io
import os
import re
from typing import Any

import numpy as np
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from PIL import Image

app = FastAPI(
    title="GradeLens OCR Worker",
    description="Self-hosted PaddleOCR / Surya fallback worker for GradeLens result sheets.",
    version="2.0.0",
)

OCR_ENGINE = os.getenv("OCR_ENGINE", "paddle").strip().lower()
OCR_WORKER_TOKEN = os.getenv("OCR_WORKER_TOKEN", "").strip()
MAX_IMAGE_BYTES = int(os.getenv("MAX_OCR_IMAGE_MB", "15")) * 1024 * 1024

_MODULE_RE = re.compile(
    r"\b((?:IS|CIS|SE|DS|APC|ICT)[-\s]?(?:EGP|EAP|EBP)?[-\s]?\d{4})\b",
    re.IGNORECASE,
)
_SEMESTER_RE = re.compile(
    r"\bSemester\s*[:\-]?\s*(VIII|VII|VI|IV|V|III|II|I|[1-8])\b",
    re.IGNORECASE,
)
_INDEX_RE = re.compile(r"\b(\d{2}[A-Z]{2,4}\d{3,5})\b", re.IGNORECASE)
_GRADE_RE = re.compile(
    r"^(A\+|A-|A|B\+|B-|B|C\+|C-|C|D\+|D|E|AB|HOLD|MEDICAL|ABSENT|WITHHELD|WH|MC)$",
    re.IGNORECASE,
)
_ROMAN_MAP = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8}

_ENGINE_CACHE: dict[str, Any] = {}


def _verify_auth(authorization: str | None) -> None:
    if not OCR_WORKER_TOKEN:
        return
    expected = f"Bearer {OCR_WORKER_TOKEN}"
    if not authorization or not hmac.compare_digest(authorization.strip(), expected):
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token")


def _get_paddle_ocr() -> Any:
    if "paddle" not in _ENGINE_CACHE:
        from paddleocr import PaddleOCR  # type: ignore

        _ENGINE_CACHE["paddle"] = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    return _ENGINE_CACHE["paddle"]


def _get_surya_predictors() -> tuple[Any, Any, Any]:
    if "surya" not in _ENGINE_CACHE:
        from surya.detection import DetectionPredictor  # type: ignore
        from surya.recognition import RecognitionPredictor  # type: ignore

        det = DetectionPredictor()
        rec = RecognitionPredictor()
        _ENGINE_CACHE["surya"] = (det, rec)
    return _ENGINE_CACHE["surya"]


def _run_paddle(img: Image.Image) -> list[tuple[float, float, str, float]]:
    """Return list of ``(x_center, y_center, text, confidence)`` detections."""
    ocr = _get_paddle_ocr()
    arr = np.asarray(img.convert("RGB"))
    result = ocr.ocr(arr, cls=True)
    detections: list[tuple[float, float, str, float]] = []
    if not result:
        return detections
    for block in result:
        if not block:
            continue
        for item in block:
            box, (text, conf) = item[0], item[1]
            xs = [pt[0] for pt in box]
            ys = [pt[1] for pt in box]
            detections.append(
                (sum(xs) / len(xs), sum(ys) / len(ys), str(text).strip(), float(conf))
            )
    return detections


def _run_surya(img: Image.Image) -> list[tuple[float, float, str, float]]:
    """Return list of ``(x_center, y_center, text, confidence)`` using Surya OCR."""
    det_predictor, rec_predictor = _get_surya_predictors()
    predictions = rec_predictor([img.convert("RGB")], [["en"]], det_predictor)
    detections: list[tuple[float, float, str, float]] = []
    if not predictions:
        return detections
    for line in predictions[0].text_lines:
        x0, y0, x1, y1 = line.bbox
        detections.append(
            (
                (x0 + x1) / 2.0,
                (y0 + y1) / 2.0,
                str(line.text).strip(),
                float(getattr(line, "confidence", 0.85)),
            )
        )
    return detections


def parse_detections_to_sheet(
    detections: list[tuple[float, float, str, float]],
) -> dict[str, Any]:
    """Assemble geometric OCR text boxes into structured SUSL result sheet rows."""
    if not detections:
        return {"module_code": None, "semester": None, "rows": []}

    full_text = "\n".join(d[2] for d in sorted(detections, key=lambda d: (d[1], d[0])))
    mod_match = _MODULE_RE.search(full_text)
    module_code = mod_match.group(1).upper().replace(" ", "") if mod_match else None

    semester: int | None = None
    sem_match = _SEMESTER_RE.search(full_text)
    if sem_match:
        tok = sem_match.group(1).upper()
        semester = _ROMAN_MAP.get(tok) or (int(tok) if tok.isdigit() else None)

    # Cluster detections into horizontal rows (within 18px vertical tolerance).
    sorted_det = sorted(detections, key=lambda d: (d[1], d[0]))
    line_groups: list[list[tuple[float, float, str, float]]] = []
    for det in sorted_det:
        if not line_groups or abs(det[1] - line_groups[-1][0][1]) > 18.0:
            line_groups.append([det])
        else:
            line_groups[-1].append(det)

    rows: list[dict[str, Any]] = []
    for group in line_groups:
        ordered = sorted(group, key=lambda d: d[0])
        i = 0
        while i < len(ordered):
            idx_match = _INDEX_RE.search(ordered[i][2])
            if idx_match:
                index_str = idx_match.group(1).upper()
                # Check remainder of the same token or the adjacent right token for the grade.
                remainder = ordered[i][2][idx_match.end() :].strip()
                if remainder and _GRADE_RE.match(remainder):
                    rows.append(
                        {
                            "index_number": index_str,
                            "grade": remainder.upper(),
                            "confidence": round(ordered[i][3], 3),
                        }
                    )
                    i += 1
                    continue
                if i + 1 < len(ordered):
                    cand_grade = ordered[i + 1][2].strip().upper()
                    if _GRADE_RE.match(cand_grade):
                        conf = min(ordered[i][3], ordered[i + 1][3])
                        rows.append(
                            {
                                "index_number": index_str,
                                "grade": cand_grade,
                                "confidence": round(conf, 3),
                            }
                        )
                        i += 2
                        continue
            i += 1

    return {
        "module_code": module_code,
        "semester": semester,
        "rows": rows,
    }


@app.get("/health")
def health() -> dict[str, Any]:
    """Readiness probe for Docker and HuggingFace Spaces."""
    return {"status": "healthy", "engine": OCR_ENGINE}


@app.post("/ocr/extract")
async def extract_page(
    file: UploadFile = File(...),
    page_number: int = Form(1),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """Extract module header and (index, grade) pairs from a preprocessed PNG page."""
    _verify_auth(authorization)
    content = await file.read()
    if not content or len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Invalid or oversized image payload")

    try:
        img = Image.open(io.BytesIO(content))
        img.load()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}") from exc

    if OCR_ENGINE == "surya":
        detections = _run_surya(img)
    else:
        detections = _run_paddle(img)

    parsed = parse_detections_to_sheet(detections)
    parsed["page_number"] = page_number
    return parsed
