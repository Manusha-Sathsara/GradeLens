"""Grounded Student Handbook RAG indexer and academic advisor."""

from services.rag.advisor import (
    AcademicAdvisor,
    AdvisorResponse,
    HandbookCitation,
    StudentMetricSummary,
    build_student_metric_summary,
)
from services.rag.indexer import (
    DEFAULT_HANDBOOK_PATH,
    HandbookChunk,
    HandbookIndex,
    RetrievedChunk,
    chunk_handbook_markdown,
)

__all__ = [
    "AcademicAdvisor",
    "AdvisorResponse",
    "DEFAULT_HANDBOOK_PATH",
    "HandbookChunk",
    "HandbookCitation",
    "HandbookIndex",
    "RetrievedChunk",
    "StudentMetricSummary",
    "build_student_metric_summary",
    "chunk_handbook_markdown",
]
