"""Grounded Student Handbook advisor combining retrieved policy chunks and student metrics."""

from __future__ import annotations

import os
import re
from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, Field

from services.rag.indexer import DEFAULT_HANDBOOK_PATH, HandbookIndex, RetrievedChunk

_GRADE_POINTS: dict[str, float] = {
    "A+": 4.0,
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "C-": 1.7,
    "D+": 1.3,
    "D": 1.0,
    "E": 0.0,
    "AB": 0.0,
}

_NON_GPA_EXACT: frozenset[str] = frozenset({"IS1110", "IS1111", "IS2112"})
_NON_GPA_PREFIXES: tuple[str, ...] = ("IS-EGP-", "IS-EAP-", "IS-EBP-")


class StudentMetricSummary(BaseModel):
    """Scoped academic performance summary for a single authenticated student."""

    index_number: str
    degree_program: str | None = None
    batch_year: int | None = None
    cgpa: float = 0.0
    weighted_fgpa: float | None = None
    projected_class: str | None = None
    total_gpa_credits: float = 0.0
    completed_credits: float = 0.0
    repeat_count: int = 0
    absent_count: int = 0
    hold_count: int = 0
    medical_count: int = 0
    low_grade_modules: list[str] = Field(default_factory=list)
    year_gpas: dict[int, float] = Field(default_factory=dict)


class HandbookCitation(BaseModel):
    """Citation pointing to an authoritative section of the Student Handbook."""

    chunk_id: str
    section_path: str
    page_label: str | None = None
    score: float
    excerpt: str


class AdvisorResponse(BaseModel):
    """Structured grounded answer from the GradeLens Academic Advisor."""

    answer: str
    citations: list[HandbookCitation] = Field(default_factory=list)
    student_summary: StudentMetricSummary | None = None
    mode: Literal["gemini_grounded", "offline_extractive"] = "offline_extractive"
    grounded: bool = True


def _is_non_gpa_module(module_code: str) -> bool:
    code = module_code.strip().upper()
    return code in _NON_GPA_EXACT or code.startswith(_NON_GPA_PREFIXES)


def _classify_fgpa(fgpa: float) -> str:
    if fgpa >= 3.70:
        return "First Class"
    if fgpa >= 3.30:
        return "Second Class (Upper Division)"
    if fgpa >= 2.70:
        return "Second Class (Lower Division)"
    if fgpa >= 2.00:
        return "Pass"
    return "Below Pass (< 2.00)"


def build_student_metric_summary(
    *,
    index_number: str,
    results: Sequence[Mapping[str, Any]],
    degree_program: str | None = None,
    batch_year: int | None = None,
) -> StudentMetricSummary:
    """Compute SUSL-compliant GPA, FGPA, and repeat-eligibility summary for one student."""
    total_points = 0.0
    total_gpa_credits = 0.0
    completed_credits = 0.0
    repeat_count = 0
    absent_count = 0
    hold_count = 0
    medical_count = 0
    low_grade_modules: list[str] = []

    year_points: dict[int, float] = {}
    year_credits: dict[int, float] = {}

    for item in results:
        code = str(item.get("module_code") or "").strip().upper()
        grade = str(item.get("grade") or "").strip().upper()
        credits = float(item.get("credits") or 0.0)
        semester = int(item.get("semester") or 1)
        attempt = int(item.get("attempt_number") or 1)

        if attempt >= 2:
            repeat_count += 1

        if grade == "HOLD":
            hold_count += 1
            continue
        if grade == "MEDICAL":
            medical_count += 1
            continue
        if grade == "AB":
            absent_count += 1

        if _is_non_gpa_module(code):
            if grade not in {"E", "AB", "INVALID"}:
                completed_credits += credits
            continue

        gp = _GRADE_POINTS.get(grade, 0.0)
        if attempt >= 2 and gp > 2.0:
            # SUSL repeat policy caps repeated attempt grades at C (2.00).
            gp = 2.0

        total_points += gp * credits
        total_gpa_credits += credits
        if gp >= 1.0:
            completed_credits += credits
        if gp < 2.0 and code not in low_grade_modules:
            low_grade_modules.append(f"{code} ({grade})")

        year_idx = min(4, max(1, (semester + 1) // 2))
        year_points[year_idx] = year_points.get(year_idx, 0.0) + gp * credits
        year_credits[year_idx] = year_credits.get(year_idx, 0.0) + credits

    cgpa = round(total_points / total_gpa_credits, 2) if total_gpa_credits > 0 else 0.0
    year_gpas = {
        yr: round(year_points[yr] / year_credits[yr], 2)
        for yr in sorted(year_credits)
        if year_credits[yr] > 0
    }

    weighted_fgpa: float | None = None
    projected_class: str | None = None
    if year_gpas:
        weights = {1: 0.2, 2: 0.2, 3: 0.3, 4: 0.3}
        active_weight = sum(weights[yr] for yr in year_gpas)
        if active_weight > 0:
            weighted_sum = sum(weights[yr] * year_gpas[yr] for yr in year_gpas)
            weighted_fgpa = round(weighted_sum / active_weight, 2)
            projected_class = _classify_fgpa(weighted_fgpa)

    return StudentMetricSummary(
        index_number=index_number,
        degree_program=degree_program,
        batch_year=batch_year,
        cgpa=cgpa,
        weighted_fgpa=weighted_fgpa,
        projected_class=projected_class,
        total_gpa_credits=round(total_gpa_credits, 2),
        completed_credits=round(completed_credits, 2),
        repeat_count=repeat_count,
        absent_count=absent_count,
        hold_count=hold_count,
        medical_count=medical_count,
        low_grade_modules=low_grade_modules,
        year_gpas=year_gpas,
    )


def _format_citations(retrieved: Sequence[RetrievedChunk]) -> list[HandbookCitation]:
    citations: list[HandbookCitation] = []
    for item in retrieved:
        excerpt = re.sub(r"\s+", " ", item.chunk.content).strip()
        if len(excerpt) > 260:
            excerpt = excerpt[:257].rstrip() + "..."
        citations.append(
            HandbookCitation(
                chunk_id=item.chunk.chunk_id,
                section_path=item.chunk.section_path,
                page_label=item.chunk.page_label,
                score=item.score,
                excerpt=excerpt,
            )
        )
    return citations


def _synthesize_offline_answer(
    question: str,
    retrieved: Sequence[RetrievedChunk],
    student_summary: StudentMetricSummary | None,
) -> str:
    """Build a grounded, deterministic answer without calling any external LLM."""
    parts: list[str] = []

    if student_summary is not None:
        summary_bits = [
            f"Student {student_summary.index_number}: CGPA {student_summary.cgpa:.2f} "
            f"over {student_summary.total_gpa_credits:.1f} GPA credits"
        ]
        if student_summary.weighted_fgpa is not None and student_summary.projected_class:
            summary_bits.append(
                f"projected weighted FGPA {student_summary.weighted_fgpa:.2f} ({student_summary.projected_class})"
            )
        if student_summary.low_grade_modules:
            summary_bits.append(
                "modules below C eligible for repeat (capped at C): "
                + ", ".join(student_summary.low_grade_modules)
            )
        if student_summary.hold_count or student_summary.medical_count:
            summary_bits.append(
                f"unresolved statuses excluded from GPA denominator: "
                f"{student_summary.hold_count} HOLD, {student_summary.medical_count} MEDICAL"
            )
        parts.append("Your scoped academic record: " + "; ".join(summary_bits) + ".")

    if not retrieved:
        parts.append(
            f"No matching policy excerpts were found in the SUSL FOC Student Handbook for: '{question}'."
        )
        return "\n\n".join(parts)

    parts.append("Relevant SUSL FOC Student Handbook (2022/2023) regulations:")
    for item in retrieved[:3]:
        page_note = f" (p. {item.chunk.page_label})" if item.chunk.page_label else ""
        snippet = re.sub(r"\s+", " ", item.chunk.content).strip()
        if len(snippet) > 380:
            snippet = snippet[:377].rstrip() + "..."
        parts.append(f"- [{item.chunk.section_path}{page_note}]: {snippet}")

    return "\n".join(parts)


class AcademicAdvisor:
    """RAG-grounded academic advisor scoped to a single authenticated student."""

    def __init__(
        self,
        index: HandbookIndex | None = None,
        *,
        gemini_api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self.index = index or HandbookIndex.from_markdown_file(DEFAULT_HANDBOOK_PATH)
        self.gemini_api_key = (
            gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "")
        )
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    async def ask(
        self,
        question: str,
        *,
        student_summary: StudentMetricSummary | None = None,
        top_k: int = 5,
        use_gemini_synthesis: bool = True,
    ) -> AdvisorResponse:
        """Retrieve relevant handbook sections and return a grounded, cited response."""
        cleaned_q = question.strip()
        if not cleaned_q:
            raise ValueError("Advisor question cannot be empty")

        retrieved = await self.index.search(
            cleaned_q,
            top_k=top_k,
            use_embeddings=bool(use_gemini_synthesis and self.gemini_api_key),
        )
        citations = _format_citations(retrieved)

        if use_gemini_synthesis and self.gemini_api_key and self.gemini_api_key.strip() and retrieved:
            synthesized = await self._synthesize_with_gemini(
                cleaned_q, retrieved, student_summary
            )
            if synthesized:
                return AdvisorResponse(
                    answer=synthesized,
                    citations=citations,
                    student_summary=student_summary,
                    mode="gemini_grounded",
                    grounded=True,
                )

        offline_answer = _synthesize_offline_answer(cleaned_q, retrieved, student_summary)
        return AdvisorResponse(
            answer=offline_answer,
            citations=citations,
            student_summary=student_summary,
            mode="offline_extractive",
            grounded=True,
        )

    async def _synthesize_with_gemini(
        self,
        question: str,
        retrieved: Sequence[RetrievedChunk],
        student_summary: StudentMetricSummary | None,
    ) -> str | None:
        """Synthesize a concise grounded answer using ``google-genai`` with fallback on error."""
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return None

        context_blocks = []
        for idx, item in enumerate(retrieved, start=1):
            page_info = f", p. {item.chunk.page_label}" if item.chunk.page_label else ""
            context_blocks.append(
                f"[{idx}] Section: {item.chunk.section_path}{page_info}\n{item.chunk.content}"
            )
        handbook_context = "\n\n---\n\n".join(context_blocks)

        student_block = (
            student_summary.model_dump_json(indent=2)
            if student_summary is not None
            else "No student transcript metrics provided."
        )

        prompt = (
            "You are the GradeLens Academic Advisor for Sabaragamuwa University of Sri Lanka "
            "(Faculty of Computing). Answer the student's question strictly using the provided "
            "Handbook Excerpts and the Student Metric Summary. Cite section names and page numbers "
            "in brackets like [EXAMINATION CRITERIA > Grades and Grade Points, p. 89]. "
            "If the handbook excerpts do not answer the question, state that clearly without guessing.\n\n"
            f"STUDENT METRIC SUMMARY:\n{student_block}\n\n"
            f"HANDBOOK EXCERPTS:\n{handbook_context}\n\n"
            f"QUESTION:\n{question}"
        )

        try:
            client = genai.Client(api_key=self.gemini_api_key)
            resp = await client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1),
            )
            text = getattr(resp, "text", None)
            return text.strip() if text and text.strip() else None
        except Exception:
            return None
