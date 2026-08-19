# OCR & ML Pipeline — GradeLens v2.0

GradeLens v2.0 features a hybrid OCR and vision-language model (VLM) pipeline designed to extract structured grades from complex, imperfect university PDF scan documents found in `Results/*.pdf`.

---

## 🔍 The 8 Real PDF Scan Defects Addressed

1. **Document Skew & Rotation**: Scanners produce tilted pages; corrected via OpenCV Hough transform line detection and affine rotation.
2. **Low Contrast & Uneven Lighting**: Shadows and aged paper corrected using adaptive Gaussian thresholding and CLAHE (Contrast Limited Adaptive Histogram Equalization).
3. **Multi-Column Academic Tables**: Complex grids with merged cells parsed via bounding-box table extraction heuristics.
4. **Header / Footer Noise**: Extraneous university seals, page numbers, and confidentiality notices stripped out prior to tokenization.
5. **Handwritten Corrections / Overwrites**: Flagged by confidence scoring for human review in the verification workbench.
6. **Font Artifacts & Broken Glyphs**: Handled by resilient character n-gram matching and VLM semantic context understanding.
7. **Table Border Breaks**: Missing vertical/horizontal gridlines reconstructed using morphological closing filters.
8. **Ambiguous Grade Glyphs (`C+` vs `G`, `B` vs `8`)**: Resolved using domain-specific lexical dictionaries of valid SUSL grades (`A+`, `A`, `A-`, `B+`, `B`, `B-`, `C+`, `C`, `C-`, `D+`, `D`, `E`, `AB`).

---

## ⚖️ Free OCR API vs. Self-Hosted Comparison

| Dimension | Free Cloud OCR APIs (Tesseract/Cloud Vision) | Self-Hosted OpenCV + Google GenAI VLM Pipeline |
| :--- | :--- | :--- |
| **Data Privacy** | High risk (sending PII transcripts to 3rd party) | **Zero Leakage** (local OpenCV processing + secure API) |
| **Academic Accuracy** | Moderate on academic tables & non-standard fonts | **High** (context-aware VLM token parsing) |
| **Cost** | Metered per-page fees at scale | **Free / Self-Hosted** |
| **Auditability** | Black-box response | Full staging traceback in `ocr_batches` & `ocr_staged_rows` |

---

## 🛠️ OpenCV + VLM Pipeline Architecture

```mermaid
flowchart LR
    PDF["Raw PDF Result Scan (Results/*.pdf)"] --> PDFium["pypdfium2 Rendering"]
    PDFium --> OpenCV["OpenCV Preprocessing (Deskew / CLAHE)"]
    OpenCV --> VLM["Google GenAI VLM Structured Extraction"]
    VLM --> Staging["Staging Database (ocr_staged_rows)"]
    Staging --> Workbench["Human Admin Verification Workbench"]
    Workbench --> Published["Official Results Table"]
```

---

## 🤖 Handbook RAG Architecture

GradeLens incorporates a Retrieval-Augmented Generation (RAG) knowledge base (`backend/knowledge/FOC-SHB-2022-2023.md`) embedded using `pgvector` in PostgreSQL. When students or advisors query academic regulations, the system performs cosine similarity search over handbook chunks to deliver verified policy answers without hallucination.

---
*GradeLens v2.0 — OCR & ML Pipeline Documentation*
