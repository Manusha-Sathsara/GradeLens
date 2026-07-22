"""Image and PDF preprocessing for scanned GradeLens result sheets.

Uses ``pypdfium2`` for multi-page PDF rasterization, ``Pillow`` and ``numpy`` for
image handling, and OpenCV (``cv2``) when available with pure numpy/Pillow
fallbacks.
"""

from __future__ import annotations

import io
import math
import os
from pathlib import Path
from typing import Sequence, Union

import numpy as np
from PIL import Image, ImageFilter, ImageOps

try:
    import cv2  # type: ignore
except ImportError:  # pragma: no cover - exercised only when opencv is absent
    cv2 = None  # type: ignore

try:
    import pypdfium2 as pdfium  # type: ignore
except ImportError:  # pragma: no cover
    pdfium = None  # type: ignore

from services.ocr.models import CellBox, PreprocessedPage

PDF_MAGIC = b"%PDF"
DEFAULT_DPI = 275
MIN_DPI = 150
MAX_DPI = 400


def _read_input_bytes(source: Union[bytes, str, Path]) -> bytes:
    """Load raw bytes from a file path or pass through bytes."""
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Input document not found: {path}")
    return path.read_bytes()


def _is_pdf(data: bytes) -> bool:
    """Detect PDF payload by magic bytes."""
    return data.lstrip()[:4] == PDF_MAGIC


def rasterize_document(
    source: Union[bytes, str, Path],
    *,
    dpi: int = DEFAULT_DPI,
    max_pages: int | None = None,
) -> list[Image.Image]:
    """Rasterize a PDF or load an image into RGB PIL images.

    Args:
        source: Raw document bytes or filesystem path to a PDF/image.
        dpi: Target rasterization DPI (recommended 250-300).
        max_pages: Maximum allowed PDF pages (defaults to ``MAX_PDF_PAGES`` env or 25).

    Raises:
        ValueError: If DPI is out of bounds, the PDF exceeds ``max_pages``, or the
            payload is invalid/corrupted.
    """
    if dpi < MIN_DPI or dpi > MAX_DPI:
        raise ValueError(f"DPI must be between {MIN_DPI} and {MAX_DPI}, got {dpi}")

    page_cap = max_pages if max_pages is not None else int(os.getenv("MAX_PDF_PAGES", "25"))
    data = _read_input_bytes(source)
    if not data:
        raise ValueError("Empty document payload")

    if _is_pdf(data):
        if pdfium is None:
            raise RuntimeError("pypdfium2 is required to rasterize PDF documents")
        doc = pdfium.PdfDocument(data)
        try:
            total_pages = len(doc)
            if total_pages == 0:
                raise ValueError("PDF contains zero pages")
            if total_pages > page_cap:
                raise ValueError(
                    f"PDF has {total_pages} pages, exceeding the limit of {page_cap} pages"
                )
            scale = dpi / 72.0
            pages: list[Image.Image] = []
            for idx in range(total_pages):
                page = doc[idx]
                try:
                    bitmap = page.render(scale=scale)
                    pil_img = bitmap.to_pil().convert("RGB")
                    pages.append(pil_img)
                finally:
                    page.close()
            return pages
        finally:
            doc.close()

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            # Handle multi-frame TIFFs gracefully while respecting page_cap.
            frames: list[Image.Image] = []
            n_frames = getattr(img, "n_frames", 1)
            if n_frames > page_cap:
                raise ValueError(
                    f"Image has {n_frames} frames, exceeding the limit of {page_cap} pages"
                )
            for frame_idx in range(n_frames):
                img.seek(frame_idx)
                frames.append(img.convert("RGB"))
            return frames
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Unsupported or corrupted image/PDF input: {exc}") from exc


def trim_camscanner_watermark(gray: np.ndarray) -> tuple[np.ndarray, bool]:
    """Trim bottom CamScanner banner strip if separated by a clean whitespace gap.

    Inspects only the bottom 9% of the page so real table content is never clipped.
    """
    h, w = gray.shape[:2]
    if h < 400 or w < 200:
        return gray, False

    band_start = int(h * 0.90)
    bottom_band = gray[band_start:, :]
    # Dark pixel ratio per horizontal scanline.
    dark_row_ratio = np.mean(bottom_band < 185, axis=1)

    # Find a footer ink cluster near the very bottom preceded by a whitespace gap.
    ink_rows = np.where(dark_row_ratio > 0.008)[0]
    if len(ink_rows) == 0:
        return gray, False

    first_footer_ink = int(ink_rows[0])
    # Require a clean white band (>= 1.2% of page height) above the footer strip.
    min_gap_rows = max(12, int(h * 0.012))
    if first_footer_ink < min_gap_rows:
        return gray, False

    gap_slice = dark_row_ratio[first_footer_ink - min_gap_rows : first_footer_ink]
    if float(np.max(gap_slice)) > 0.003:
        return gray, False

    # Confirm the ink strip is relatively narrow (typical CamScanner banner <= 6% height).
    footer_height = len(dark_row_ratio) - first_footer_ink
    if footer_height > int(h * 0.065):
        return gray, False

    cut_y = band_start + max(0, first_footer_ink - 6)
    return gray[:cut_y, :], True


def normalize_illumination(gray: np.ndarray) -> np.ndarray:
    """Correct uneven scanner/camera lighting and enhance local contrast."""
    if cv2 is not None:
        h, w = gray.shape[:2]
        ksize = max(31, (min(h, w) // 25) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
        background = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
        background = np.maximum(background, 1).astype(np.float32)
        normalized = np.clip((gray.astype(np.float32) / background) * 255.0, 0, 255).astype(
            np.uint8
        )
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        return clahe.apply(normalized)

    pil_gray = Image.fromarray(gray, mode="L")
    radius = max(12, min(gray.shape[:2]) // 40)
    bg = np.asarray(pil_gray.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32)
    bg = np.maximum(bg, 1.0)
    flat = np.clip((gray.astype(np.float32) / bg) * 245.0, 0, 255).astype(np.uint8)
    return np.asarray(ImageOps.autocontrast(Image.fromarray(flat, mode="L"), cutoff=0.5))


def despeckle(gray: np.ndarray) -> np.ndarray:
    """Reduce scanner noise while preserving crisp '+', '-', and thin character edges."""
    if cv2 is not None:
        return cv2.bilateralFilter(gray, d=5, sigmaColor=35, sigmaSpace=35)
    return np.asarray(Image.fromarray(gray, mode="L").filter(ImageFilter.MedianFilter(size=3)))


def estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate dominant page skew angle in degrees within [-12, 12]."""
    if cv2 is None:
        return 0.0

    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = bw.shape[:2]
    # Prefer long horizontal lines (table borders) for reliable skew estimation.
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, w // 18), 1))
    h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel)
    lines = cv2.HoughLinesP(
        h_lines,
        rho=1,
        theta=np.pi / 1800.0,
        threshold=max(60, w // 10),
        minLineLength=max(80, w // 6),
        maxLineGap=20,
    )
    angles: list[float] = []
    if lines is not None:
        for line in np.asarray(lines).reshape(-1, 4):
            x1, y1, x2, y2 = map(int, line)
            dx = x2 - x1
            dy = y2 - y1
            if dx == 0:
                continue
            deg = math.degrees(math.atan2(dy, dx))
            if abs(deg) <= 12.0:
                angles.append(deg)

    if angles:
        return float(np.median(angles))

    # Fallback: minAreaRect on foreground text mask.
    coords = np.column_stack(np.where(bw > 0))
    if len(coords) < 200:
        return 0.0
    # Subsample for speed on large 300 DPI images.
    if len(coords) > 25000:
        coords = coords[:: len(coords) // 25000]
    rect = cv2.minAreaRect(coords[:, ::-1].astype(np.float32))
    angle = float(rect[-1])
    if angle < -45.0:
        angle += 90.0
    elif angle > 45.0:
        angle -= 90.0
    if abs(angle) > 12.0:
        return 0.0
    return angle


def deskew(gray: np.ndarray) -> tuple[np.ndarray, float]:
    """Rotate page to correct skew when angle exceeds 0.25 degrees."""
    angle = estimate_skew_angle(gray)
    if abs(angle) < 0.25:
        return gray, 0.0

    h, w = gray.shape[:2]
    if cv2 is not None:
        center = (w / 2.0, h / 2.0)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            gray,
            matrix,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=255,
        )
        return rotated, round(angle, 3)

    rotated_pil = Image.fromarray(gray, mode="L").rotate(
        angle, resample=Image.Resampling.BICUBIC, fillcolor=255
    )
    return np.asarray(rotated_pil), round(angle, 3)


def _binarize_inv(gray: np.ndarray) -> np.ndarray:
    """Return inverted binary image (foreground ink = 255, background = 0)."""
    if cv2 is not None:
        return cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            31,
            12,
        )
    threshold = max(90, int(np.mean(gray) - 0.5 * np.std(gray)))
    return np.where(gray < threshold, 255, 0).astype(np.uint8)


def _is_diagonal_slash_cell(bw_inv: np.ndarray, bbox: tuple[int, int, int, int]) -> bool:
    """Detect empty cells crossed out with a single diagonal Z-slash stroke."""
    x, y, w, h = bbox
    pad_x = max(3, min(8, w // 10))
    pad_y = max(3, min(8, h // 6))
    x0, y0 = x + pad_x, y + pad_y
    x1, y1 = x + w - pad_x, y + h - pad_y
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return False

    roi = bw_inv[y0:y1, x0:x1]
    ink_ratio = float(np.mean(roi > 0))
    if ink_ratio < 0.004:
        # Completely blank cell.
        return True

    if cv2 is None:
        return False

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    # Exclude background label 0.
    sig_components = [
        stats[i]
        for i in range(1, num_labels)
        if stats[i, cv2.CC_STAT_AREA] >= max(8, (roi.shape[0] * roi.shape[1]) // 400)
    ]

    # A valid index number (e.g., 22FIS0447) has 6+ character components; a Z-slash has 1-3.
    roi_h, roi_w = roi.shape[:2]
    lines = cv2.HoughLinesP(
        roi,
        rho=1,
        theta=np.pi / 180.0,
        threshold=max(15, min(roi_h, roi_w) // 2),
        minLineLength=max(14, int(math.hypot(roi_w, roi_h) * 0.35)),
        maxLineGap=10,
    )
    if lines is not None and len(sig_components) <= 4:
        diag_len = math.hypot(roi_w, roi_h)
        for line in np.asarray(lines).reshape(-1, 4):
            lx1, ly1, lx2, ly2 = map(int, line)
            dx = abs(lx2 - lx1)
            dy = abs(ly2 - ly1)
            if dx == 0 or dy == 0:
                continue
            angle = abs(math.degrees(math.atan2(dy, dx)))
            length = math.hypot(dx, dy)
            if 5.0 <= angle <= 82.0 and dy >= 0.45 * roi_h and length >= 0.38 * diag_len:
                return True

    return False


def compute_ink_anomaly_score(
    bw_inv: np.ndarray,
    grade_bbox: tuple[int, int, int, int],
) -> tuple[float, list[str]]:
    """Score likelihood [0, 1] of handwritten override, cross-out, or initials in a grade cell."""
    x, y, w, h = grade_bbox
    pad_x = max(2, min(6, w // 12))
    pad_y = max(2, min(6, h // 8))
    x0, y0 = x + pad_x, y + pad_y
    x1, y1 = x + w - pad_x, y + h - pad_y
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return 0.0, []

    roi = bw_inv[y0:y1, x0:x1]
    roi_h, roi_w = roi.shape[:2]
    ink_ratio = float(np.mean(roi > 0))
    reasons: list[str] = []
    score = 0.0

    # 1. Excessive ink density suggests cross-out + handwritten rewrite.
    if ink_ratio > 0.22:
        score += min(0.45, (ink_ratio - 0.18) * 1.8)
        reasons.append(f"high ink density ({ink_ratio:.2f})")

    if cv2 is not None:
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
        char_comps = [
            stats[i]
            for i in range(1, num_labels)
            if stats[i, cv2.CC_STAT_AREA] >= 10
        ]
        # Printed grade has 1-3 connected strokes; rewrite + initials produce >= 5.
        if len(char_comps) >= 5:
            score += min(0.35, 0.08 * (len(char_comps) - 3))
            reasons.append(f"multiple ink strokes ({len(char_comps)} components)")

        # 2. Long horizontal or diagonal strikethrough line inside grade cell.
        lines = cv2.HoughLinesP(
            roi,
            rho=1,
            theta=np.pi / 180.0,
            threshold=max(12, roi_w // 3),
            minLineLength=max(12, int(roi_w * 0.45)),
            maxLineGap=4,
        )
        if lines is not None:
            for line in np.asarray(lines).reshape(-1, 4):
                lx1, ly1, lx2, ly2 = map(int, line)
                seg_len = math.hypot(lx2 - lx1, ly2 - ly1)
                angle = abs(math.degrees(math.atan2(ly2 - ly1, lx2 - lx1)))
                if seg_len >= roi_w * 0.48 and angle <= 75.0:
                    score += 0.42
                    reasons.append("strikethrough or override line detected")
                    break

    # 3. Margin ink just outside the right border (common for examiner initials).
    page_w = bw_inv.shape[1]
    margin_x0 = min(page_w, x + w + 5)
    margin_x1 = min(page_w, x + w + max(18, w // 2))
    if margin_x1 > margin_x0 + 6:
        margin_roi = bw_inv[y0:y1, margin_x0:margin_x1]
        margin_pixels = int(np.count_nonzero(margin_roi))
        margin_ink = float(np.mean(margin_roi > 0))
        if margin_ink > 0.012 and margin_pixels >= 20:
            score += min(0.35, margin_ink * 6.0)
            reasons.append("ink detected in right margin (possible initials)")

    return round(min(1.0, score), 3), reasons


def _group_cells_into_rows(
    cells: list[tuple[int, int, int, int]],
) -> list[list[tuple[int, int, int, int]]]:
    """Cluster detected rectangles into horizontal rows sorted top-to-bottom, left-to-right."""
    if not cells:
        return []
    median_h = float(np.median([c[3] for c in cells]))
    y_tol = max(6.0, median_h * 0.45)

    sorted_cells = sorted(cells, key=lambda c: (c[1] + c[3] / 2.0, c[0]))
    rows: list[list[tuple[int, int, int, int]]] = []
    current_row: list[tuple[int, int, int, int]] = [sorted_cells[0]]
    current_y = sorted_cells[0][1] + sorted_cells[0][3] / 2.0

    for cell in sorted_cells[1:]:
        cy = cell[1] + cell[3] / 2.0
        if abs(cy - current_y) <= y_tol:
            current_row.append(cell)
            current_y = float(np.mean([c[1] + c[3] / 2.0 for c in current_row]))
        else:
            rows.append(sorted(current_row, key=lambda c: c[0]))
            current_row = [cell]
            current_y = cy

    rows.append(sorted(current_row, key=lambda c: c[0]))
    return rows


def _extract_pair_candidates(
    row_cells: Sequence[tuple[int, int, int, int]],
    page_w: int,
) -> list[tuple[tuple[int, int, int, int], tuple[int, int, int, int]]]:
    """Extract (index_bbox, grade_bbox) pairs from one horizontal row of table cells."""
    pairs: list[tuple[tuple[int, int, int, int], tuple[int, int, int, int]]] = []
    idx = 0
    while idx < len(row_cells) - 1:
        left = row_cells[idx]
        right = row_cells[idx + 1]
        gap = right[0] - (left[0] + left[2])
        # Adjacent cells within the same table sub-column pair.
        if -12 <= gap <= max(24, int(page_w * 0.03)):
            # Skip leading serial-number column if [SrNo (narrow), Index (wide), Grade (narrow)].
            if (
                idx + 2 < len(row_cells)
                and left[2] < right[2] * 0.65
                and row_cells[idx + 2][0] - (right[0] + right[2]) <= max(24, int(page_w * 0.03))
                and row_cells[idx + 2][2] <= right[2] * 1.05
            ):
                pairs.append((right, row_cells[idx + 2]))
                idx += 3
                continue

            # Standard (Index, Grade) pair: index cell is typically wider or comparable to grade.
            if left[2] >= right[2] * 0.85 and right[2] >= max(24, int(page_w * 0.025)):
                pairs.append((left, right))
                idx += 2
                continue
        idx += 1
    return pairs


def detect_table_cells(gray: np.ndarray) -> tuple[list[CellBox], int, int]:
    """Detect bordered (index, grade) cell pairs using morphological line extraction.

    Returns:
        Tuple of ``(cells, expected_active_rows, rejected_empty_rows)``.
    """
    bw_inv = _binarize_inv(gray)
    h, w = gray.shape[:2]

    if cv2 is None:
        return [], 0, 0

    h_len = max(25, w // 35)
    v_len = max(20, h // 45)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_len, 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_len))

    h_lines = cv2.morphologyEx(bw_inv, cv2.MORPH_OPEN, h_kernel)
    v_lines = cv2.morphologyEx(bw_inv, cv2.MORPH_OPEN, v_kernel)

    grid = cv2.bitwise_or(h_lines, v_lines)
    grid = cv2.dilate(grid, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)

    # Interior regions enclosed by grid lines appear as foreground in ~grid.
    contours, _ = cv2.findContours(cv2.bitwise_not(grid), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    min_w = max(24, int(w * 0.03))
    max_w = int(w * 0.48)
    min_h = max(16, int(h * 0.011))
    max_h = int(h * 0.085)

    rect_cells: list[tuple[int, int, int, int]] = []
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        if min_w <= cw <= max_w and min_h <= ch <= max_h:
            area_ratio = cv2.contourArea(cnt) / float(cw * ch)
            if area_ratio >= 0.72:
                rect_cells.append((x, y, cw, ch))

    if not rect_cells:
        return [], 0, 0

    rows = _group_cells_into_rows(rect_cells)
    detected: list[CellBox] = []
    expected_active = 0
    rejected_empty = 0

    for row_cells in rows:
        for index_bbox, grade_bbox in _extract_pair_candidates(row_cells, w):
            index_empty = _is_diagonal_slash_cell(bw_inv, index_bbox)
            grade_empty = _is_diagonal_slash_cell(bw_inv, grade_bbox)
            is_empty = index_empty and grade_empty

            if is_empty:
                rejected_empty += 1
                detected.append(
                    CellBox(
                        row_idx=len(detected),
                        index_bbox=index_bbox,
                        grade_bbox=grade_bbox,
                        is_empty_slash=True,
                        ink_anomaly_score=0.0,
                        anomaly_reasons=["diagonal slash or blank cell"],
                        needs_review=False,
                    )
                )
                continue

            anomaly_score, reasons = compute_ink_anomaly_score(bw_inv, grade_bbox)
            expected_active += 1
            detected.append(
                CellBox(
                    row_idx=len(detected),
                    index_bbox=index_bbox,
                    grade_bbox=grade_bbox,
                    is_empty_slash=False,
                    ink_anomaly_score=anomaly_score,
                    anomaly_reasons=reasons,
                    needs_review=anomaly_score >= 0.45,
                )
            )

    return detected, expected_active, rejected_empty


def crop_cell(
    page_image: Union[bytes, PreprocessedPage, Image.Image],
    bbox: tuple[int, int, int, int],
    *,
    padding: int = 4,
) -> bytes:
    """Crop a bounding box ``(x, y, w, h)`` from a preprocessed page into PNG bytes."""
    if isinstance(page_image, PreprocessedPage):
        pil_img = Image.open(io.BytesIO(page_image.image_bytes))
    elif isinstance(page_image, (bytes, bytearray)):
        pil_img = Image.open(io.BytesIO(page_image))
    else:
        pil_img = page_image

    x, y, w, h = bbox
    left = max(0, x - padding)
    top = max(0, y - padding)
    right = min(pil_img.width, x + w + padding)
    bottom = min(pil_img.height, y + h + padding)
    cropped = pil_img.crop((left, top, right, bottom))

    buf = io.BytesIO()
    cropped.save(buf, format="PNG")
    return buf.getvalue()


def crop_row_pair(
    page_image: Union[bytes, PreprocessedPage, Image.Image],
    cell_box: CellBox,
    *,
    padding: int = 6,
) -> bytes:
    """Crop the combined horizontal strip covering both index and grade cells."""
    ix, iy, iw, ih = cell_box.index_bbox
    gx, gy, gw, gh = cell_box.grade_bbox
    x0 = min(ix, gx)
    y0 = min(iy, gy)
    x1 = max(ix + iw, gx + gw)
    y1 = max(iy + ih, gy + gh)
    return crop_cell(page_image, (x0, y0, x1 - x0, y1 - y0), padding=padding)


def preprocess_document(
    source: Union[bytes, str, Path],
    *,
    dpi: int = DEFAULT_DPI,
    max_pages: int | None = None,
) -> list[PreprocessedPage]:
    """Full preprocessing pipeline from PDF/image input to ``PreprocessedPage`` list."""
    pil_pages = rasterize_document(source, dpi=dpi, max_pages=max_pages)
    results: list[PreprocessedPage] = []

    for page_num, pil_img in enumerate(pil_pages, start=1):
        gray = np.asarray(pil_img.convert("L"), dtype=np.uint8)
        gray, watermark_trimmed = trim_camscanner_watermark(gray)
        gray = normalize_illumination(gray)
        gray = despeckle(gray)
        gray, skew_angle = deskew(gray)

        detected_cells, expected_rows, rejected_empty = detect_table_cells(gray)
        flagged_anomaly = sum(1 for c in detected_cells if c.needs_review)

        warnings: list[str] = []
        if flagged_anomaly > 0:
            warnings.append(
                f"Page {page_num}: {flagged_anomaly} row(s) flagged for possible handwritten override/cross-out."
            )
        if expected_rows == 0 and cv2 is not None:
            warnings.append(
                f"Page {page_num}: morphological grid detector found 0 active rows; relying solely on vision extraction."
            )

        out_buf = io.BytesIO()
        Image.fromarray(gray, mode="L").convert("RGB").save(out_buf, format="PNG")
        h, w = gray.shape[:2]

        results.append(
            PreprocessedPage(
                page_number=page_num,
                width=w,
                height=h,
                dpi=dpi,
                image_bytes=out_buf.getvalue(),
                skew_angle_deg=skew_angle,
                watermark_trimmed=watermark_trimmed,
                detected_cells=detected_cells,
                expected_row_count=expected_rows,
                rejected_empty_rows=rejected_empty,
                flagged_anomaly_rows=flagged_anomaly,
                warnings=warnings,
            )
        )

    return results
