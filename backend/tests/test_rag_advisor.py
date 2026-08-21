"""Tests for Phase 6 Handbook RAG chunking, offline BM25 retrieval, and grounded advisor."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from services.rag.advisor import (
    AcademicAdvisor,
    build_student_metric_summary,
)
from services.rag.indexer import (
    DEFAULT_HANDBOOK_PATH,
    HandbookIndex,
    chunk_handbook_markdown,
)


def test_handbook_section_aware_chunking_excludes_toc_and_tracks_pages():
    assert DEFAULT_HANDBOOK_PATH.is_file(), "Student Handbook markdown must exist"
    text = DEFAULT_HANDBOOK_PATH.read_text(encoding="utf-8")
    chunks = chunk_handbook_markdown(text)

    assert len(chunks) > 40
    # Ensure raw Table of Contents dot-leaders were skipped
    assert not any(".........." in c.content for c in chunks)
    # Ensure Examination Criteria chunks have proper hierarchy and page numbers
    exam_chunks = [c for c in chunks if "EXAMINATION CRITERIA" in c.section_path]
    assert len(exam_chunks) >= 5
    assert any(c.page_label == "89" for c in exam_chunks)


def test_offline_bm25_retrieves_authoritative_susl_policies():
    index = HandbookIndex.from_markdown_file(DEFAULT_HANDBOOK_PATH, gemini_api_key="")

    repeat_hits = index.search_lexical("repeat examination maximum grade C twice", top_k=3)
    assert len(repeat_hits) >= 1
    assert any("maximum grade given for a repeated examination shall be C" in h.chunk.content for h in repeat_hits)

    fgpa_hits = index.search_lexical("Final GPA FGPA weighted 0.2 0.3", top_k=3)
    assert len(fgpa_hits) >= 1
    assert any("0.2, 0.2, 0.3 and 0.3" in h.chunk.content for h in fgpa_hits)

    med_hits = index.search_lexical("medical certificate absence examination 14 days", top_k=3)
    assert len(med_hits) >= 1
    assert any("14 days" in h.chunk.content for h in med_hits)


def test_student_metric_summary_enforces_susl_rules():
    summary = build_student_metric_summary(
        index_number="22FIS0447",
        degree_program="IS",
        batch_year=2022,
        results=[
            {"module_code": "IS1101", "grade": "A", "credits": 2.0, "semester": 1, "attempt_number": 1},
            {"module_code": "IS1102", "grade": "B+", "credits": 3.0, "semester": 1, "attempt_number": 2},  # Capped at C (2.0)
            {"module_code": "IS1110", "grade": "A", "credits": 2.0, "semester": 1, "attempt_number": 1},  # Non-GPA
            {"module_code": "IS-EGP-1101", "grade": "B", "credits": 2.0, "semester": 1, "attempt_number": 1},  # Non-GPA
            {"module_code": "IS2104", "grade": "HOLD", "credits": 3.0, "semester": 3, "attempt_number": 1},  # Excluded
            {"module_code": "IS2105", "grade": "MEDICAL", "credits": 2.0, "semester": 3, "attempt_number": 1},  # Excluded
            {"module_code": "IS2106", "grade": "D", "credits": 2.0, "semester": 3, "attempt_number": 1},  # Eligible for repeat
        ],
    )

    # GPA credits: IS1101 (2*4.0=8) + IS1102 (3*2.0=6, capped!) + IS2106 (2*1.0=2) = 16 / 7 = 2.29
    assert summary.total_gpa_credits == 7.0
    assert summary.cgpa == 2.29
    assert summary.repeat_count == 1
    assert summary.hold_count == 1
    assert summary.medical_count == 1
    assert summary.low_grade_modules == ["IS2106 (D)"]
    assert summary.weighted_fgpa is not None


@pytest.mark.asyncio
async def test_academic_advisor_offline_and_mocked_gemini():
    index = HandbookIndex.from_markdown_file(DEFAULT_HANDBOOK_PATH, gemini_api_key="")
    advisor_offline = AcademicAdvisor(index=index, gemini_api_key="")

    summary = build_student_metric_summary(
        index_number="22FIS0447",
        degree_program="IS",
        results=[
            {"module_code": "IS1101", "grade": "D+", "credits": 2.0, "semester": 1, "attempt_number": 1},
        ],
    )

    resp = await advisor_offline.ask(
        "What is the maximum grade I can get if I repeat a subject?",
        student_summary=summary,
        use_gemini_synthesis=True,
    )
    assert resp.mode == "offline_extractive"
    assert resp.grounded is True
    assert len(resp.citations) >= 1
    assert "22FIS0447" in resp.answer
    assert "IS1101 (D+)" in resp.answer

    # Test Gemini synthesis path with mocked google-genai client
    async def fake_generate_content(**kwargs):
        return SimpleNamespace(
            text="The maximum grade for a repeated examination is C [EXAMINATION CRITERIA > Grades and Grade Points, p. 89]."
        )

    fake_client = MagicMock()
    fake_client.aio.models.generate_content = fake_generate_content

    advisor_online = AcademicAdvisor(index=index, gemini_api_key="fake-gemini-key")
    with patch("google.genai.Client", return_value=fake_client):
        # Disable embeddings call in test by mocking ensure_embeddings -> False
        with patch.object(index, "ensure_embeddings", return_value=False):
            resp_online = await advisor_online.ask(
                "What is the maximum grade for a repeat?",
                student_summary=summary,
                use_gemini_synthesis=True,
            )

    assert resp_online.mode == "gemini_grounded"
    assert "maximum grade for a repeated examination is C" in resp_online.answer
    assert len(resp_online.citations) >= 1
