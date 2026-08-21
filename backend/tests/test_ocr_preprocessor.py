"""Tests for Phase 5 OCR preprocessing, morphological grid detection, and ink anomaly scoring."""

from __future__ import annotations

import io
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
import pytest
from PIL import Image, ImageDraw, ImageFont

from services.ocr.preprocessor import (
    crop_cell,
    crop_row_pair,
    detect_table_cells,
    preprocess_document,
    rasterize_document,
    trim_camscanner_watermark,
)


def _make_synthetic_result_sheet(
    *,
    add_watermark: bool = True,
    skew_deg: float = 0.0,
) -> bytes:
    """Create a realistic synthetic 275-DPI bordered result sheet image."""
    w, h = 1650, 2200
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)

    # Header text block
    draw.text((140, 100), "SABARAGAMUWA UNIVERSITY OF SRI LANKA", fill="black", font=font)
    draw.text((140, 145), "Module: IS2104  Semester: II", fill="black", font=font)

    # Draw bordered table: 5 data rows + 2 trailing empty Z-slash rows
    x_cols = [140, 620, 920]
    y_start = 260
    row_h = 85
    total_rows = 7
    y_end = y_start + total_rows * row_h

    for x in x_cols:
        draw.line([(x, y_start), (x, y_end)], fill="black", width=3)
    for r in range(total_rows + 1):
        y = y_start + r * row_h
        draw.line([(x_cols[0], y), (x_cols[-1], y)], fill="black", width=3)

    sample_rows = [
        ("22FIS0447", "A-"),
        ("22FIS0449", "B+"),
        ("22FIS0450", "C"),
        ("22FIS0451", "B"),
        ("22FIS0452", "A"),
    ]
    for r_idx, (idx_str, grade_str) in enumerate(sample_rows):
        cy = y_start + r_idx * row_h + 24
        draw.text((x_cols[0] + 40, cy), idx_str, fill="black", font=font)
        draw.text((x_cols[1] + 90, cy), grade_str, fill="black", font=font)

    # Simulate handwritten cross-out + override + margin initials on row 2 ("22FIS0450")
    ry = y_start + 2 * row_h
    draw.line([(x_cols[1] + 25, ry + 15), (x_cols[2] - 25, ry + row_h - 15)], fill="black", width=4)
    draw.line([(x_cols[1] + 25, ry + row_h - 15), (x_cols[2] - 25, ry + 15)], fill="black", width=4)
    draw.line([(x_cols[1] + 20, ry + row_h // 2), (x_cols[2] - 20, ry + row_h // 2)], fill="black", width=4)
    draw.text((x_cols[1] + 35, ry + 22), "B-", fill="black", font=font)
    draw.text((x_cols[2] + 15, ry + 24), "AB", fill="black", font=font)  # Margin initials

    # Draw diagonal Z-slash across trailing empty rows 5 and 6
    for r_idx in (5, 6):
        ry0 = y_start + r_idx * row_h
        draw.line([(x_cols[0] + 15, ry0 + row_h - 12), (x_cols[1] - 15, ry0 + 12)], fill="black", width=4)
        draw.line([(x_cols[1] + 15, ry0 + row_h - 12), (x_cols[2] - 15, ry0 + 12)], fill="black", width=4)

    if add_watermark:
        # Clean whitespace gap followed by CamScanner banner in bottom 4%
        draw.rectangle([(120, h - 75), (w - 120, h - 25)], fill=(70, 70, 70))
        draw.text((620, h - 60), "Scanned with CamScanner", fill="white")

    if abs(skew_deg) > 0:
        img = img.rotate(skew_deg, resample=Image.Resampling.BICUBIC, fillcolor="white")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_multipage_pdf(num_pages: int) -> bytes:
    """Build a lightweight multi-page PDF using pypdfium2."""
    doc = pdfium.PdfDocument.new()
    for _ in range(num_pages):
        doc.new_page(595, 842)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_trim_camscanner_watermark_crops_footer_safely():
    raw_png = _make_synthetic_result_sheet(add_watermark=True)
    gray = np.asarray(Image.open(io.BytesIO(raw_png)).convert("L"), dtype=np.uint8)
    trimmed, was_trimmed = trim_camscanner_watermark(gray)
    assert was_trimmed is True
    assert trimmed.shape[0] < gray.shape[0]
    assert trimmed.shape[0] > int(gray.shape[0] * 0.90)


def test_morphological_grid_rejects_z_slash_and_flags_ink_anomaly():
    raw_png = _make_synthetic_result_sheet(add_watermark=True, skew_deg=2.0)
    pages = preprocess_document(raw_png, dpi=275)
    assert len(pages) == 1
    page = pages[0]

    assert page.watermark_trimmed is True
    assert abs(page.skew_angle_deg) > 0.5
    assert page.rejected_empty_rows == 2
    assert page.expected_row_count == 5

    active_cells = [c for c in page.detected_cells if not c.is_empty_slash]
    assert len(active_cells) == 5

    # Row index 2 had cross-out + margin initials and must score high for review.
    flagged = [c for c in active_cells if c.needs_review]
    assert any(c.row_idx == 2 for c in flagged)
    assert active_cells[2].ink_anomaly_score >= 0.45

    # Verify cell crop helpers produce valid PNGs.
    cell_png = crop_cell(page, active_cells[0].grade_bbox)
    pair_png = crop_row_pair(page, active_cells[0])
    assert Image.open(io.BytesIO(cell_png)).size[0] > 10
    assert Image.open(io.BytesIO(pair_png)).size[0] > Image.open(io.BytesIO(cell_png)).size[0]


def test_rasterize_document_enforces_page_cap_and_dpi():
    pdf_bytes = _make_multipage_pdf(4)
    pages = rasterize_document(pdf_bytes, dpi=250, max_pages=5)
    assert len(pages) == 4

    with pytest.raises(ValueError, match="exceeding the limit"):
        rasterize_document(pdf_bytes, dpi=250, max_pages=3)

    with pytest.raises(ValueError, match="DPI must be between"):
        rasterize_document(pdf_bytes, dpi=60)


def test_real_result_pdf_preprocessing_smoke():
    """Verify pypdfium2 + OpenCV preprocessing runs cleanly on a local Results PDF if present."""
    sample_pdf = Path(__file__).resolve().parents[2] / "Results" / "IS2104 Database Systems.pdf"
    if not sample_pdf.is_file():
        pytest.skip("Sample PDF not present locally")

    pages = preprocess_document(sample_pdf, dpi=250, max_pages=5)
    assert len(pages) >= 1
    assert pages[0].width > 1000
    assert pages[0].height > 1000
    assert len(pages[0].image_bytes) > 10_000
