"""Section-aware handbook chunker and hybrid BM25 + optional Gemini embedding index."""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Sequence

import numpy as np
from pydantic import BaseModel, Field

DEFAULT_HANDBOOK_PATH = (
    Path(__file__).resolve().parents[2] / "knowledge" / "FOC-SHB-2022-2023.md"
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_PAGE_MARKER_RE = re.compile(r"^\*\*\s*([ivxlcdm\d]+)\s*\|\*\*\s*P\s*a\s*g\s*e\s*$", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"</?(?:mark|sup|sub|br)\b[^>]*>", re.IGNORECASE)
_COMMENT_RE = re.compile(r"<!--.*?-->")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*|[a-e][+-]?", re.IGNORECASE)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "were",
        "will",
        "with",
    }
)


class HandbookChunk(BaseModel):
    """A section-scoped chunk extracted from the SUSL FOC Student Handbook."""

    chunk_id: str
    section_path: str
    section_title: str
    page_label: str | None = None
    content: str
    token_count: int = Field(default=0, ge=0)


class RetrievedChunk(BaseModel):
    """A ranked handbook chunk returned by lexical or hybrid search."""

    chunk: HandbookChunk
    score: float
    lexical_score: float = 0.0
    semantic_score: float = 0.0


def tokenize_text(text: str) -> list[str]:
    """Deterministic tokenizer preserving module codes and grade tokens."""
    tokens = [tok.lower() for tok in _TOKEN_RE.findall(text)]
    return [tok for tok in tokens if tok not in _STOPWORDS and len(tok) > 1 or tok in {"a", "b", "c", "d", "e"}]


def _clean_heading_text(raw: str) -> str:
    cleaned = _HTML_TAG_RE.sub("", raw)
    cleaned = cleaned.replace("**", "").replace("__", "").strip()
    return re.sub(r"\s+", " ", cleaned)


def _is_valid_section_heading(title: str) -> bool:
    """Filter out OCR equation lines mistakenly formatted with '#'."""
    if not title:
        return False
    lower = title.lower()
    if "∑" in title or "gp(i)" in lower or "cp(i)" in lower or "=" in title:
        return False
    return len(title) <= 140


def _split_long_section(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    """Split oversized section text along paragraph/newline boundaries."""
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            # Split very long tables/paragraphs by line.
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            for line in lines:
                candidate = f"{current}\n{line}".strip() if current else line
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        chunks.append(current)
                        tail = current[-overlap_chars:] if overlap_chars > 0 else ""
                        current = f"{tail}\n{line}".strip() if tail else line
                    else:
                        chunks.append(line[:max_chars])
                        current = line[max(0, max_chars - overlap_chars) :]
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap_chars:] if overlap_chars > 0 else ""
                current = f"{tail}\n\n{para}".strip() if tail else para
            else:
                current = para

    if current:
        chunks.append(current)
    return chunks


def chunk_handbook_markdown(
    markdown_text: str,
    *,
    max_chunk_chars: int = 1200,
    overlap_chars: int = 150,
    skip_toc: bool = True,
) -> list[HandbookChunk]:
    """Parse handbook markdown into section-aware chunks with page provenance."""
    lines = markdown_text.splitlines()
    heading_stack: list[tuple[int, str]] = []
    current_lines: list[str] = []
    current_page: str | None = None
    section_page: str | None = None
    in_toc = False

    raw_sections: list[tuple[str, str, str | None, str]] = []

    def _flush_section() -> None:
        body = "\n".join(current_lines).strip()
        current_lines.clear()
        if not body:
            return
        if heading_stack:
            path = " > ".join(title for _, title in heading_stack)
            title = heading_stack[-1][1]
        else:
            path = "Front Matter"
            title = "Front Matter"
        raw_sections.append((path, title, section_page, body))

    for raw_line in lines:
        line = _COMMENT_RE.sub("", raw_line).strip()
        if not line:
            if current_lines and current_lines[-1] != "":
                current_lines.append("")
            continue

        page_match = _PAGE_MARKER_RE.match(line)
        if page_match:
            current_page = page_match.group(1)
            continue

        heading_match = _HEADING_RE.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            title = _clean_heading_text(heading_match.group(2))
            if _is_valid_section_heading(title):
                if skip_toc and title.lower().rstrip(":") == "contents":
                    _flush_section()
                    in_toc = True
                    continue
                if in_toc and level <= 5:
                    in_toc = False

                if not in_toc:
                    _flush_section()
                    while heading_stack and heading_stack[-1][0] >= level:
                        heading_stack.pop()
                    heading_stack.append((level, title))
                    section_page = current_page
                continue

        if in_toc:
            # Skip dot-leader TOC tables until the first main body heading.
            continue

        cleaned_line = _HTML_TAG_RE.sub("", line)
        current_lines.append(cleaned_line)

    _flush_section()

    chunks: list[HandbookChunk] = []
    for sec_idx, (path, title, page_label, body) in enumerate(raw_sections):
        # Ignore tiny stub sections consisting purely of a punctuation mark.
        if len(body.strip()) < 15:
            continue
        pieces = _split_long_section(body, max_chars=max_chunk_chars, overlap_chars=overlap_chars)
        for part_idx, piece in enumerate(pieces):
            chunk_id = f"shb-{sec_idx:04d}-{part_idx:02d}"
            tokens = tokenize_text(f"{path} {piece}")
            chunks.append(
                HandbookChunk(
                    chunk_id=chunk_id,
                    section_path=path,
                    section_title=title,
                    page_label=page_label,
                    content=piece,
                    token_count=len(tokens),
                )
            )

    return chunks


class HandbookIndex:
    """Offline-capable BM25 index with optional Gemini embedding hybrid fusion."""

    def __init__(
        self,
        chunks: Sequence[HandbookChunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        gemini_api_key: str | None = None,
        embedding_model: str | None = None,
    ) -> None:
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self.gemini_api_key = (
            gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "")
        )
        self.embedding_model = embedding_model or os.getenv(
            "GEMINI_EMBEDDING_MODEL", "text-embedding-004"
        )

        # Build BM25 statistics deterministically.
        self._doc_term_freqs: list[Counter[str]] = []
        self._title_term_sets: list[set[str]] = []
        self._doc_lengths: list[int] = []
        self._doc_freq: Counter[str] = Counter()

        for chunk in self.chunks:
            body_tokens = tokenize_text(chunk.content)
            title_tokens = tokenize_text(chunk.section_path)
            combined_tokens = body_tokens + title_tokens
            tf = Counter(combined_tokens)
            self._doc_term_freqs.append(tf)
            self._title_term_sets.append(set(title_tokens))
            self._doc_lengths.append(max(1, len(combined_tokens)))
            for term in set(combined_tokens):
                self._doc_freq[term] += 1

        self._avg_doc_len = (
            sum(self._doc_lengths) / len(self._doc_lengths) if self._doc_lengths else 1.0
        )
        self._embeddings: np.ndarray | None = None

    @classmethod
    def from_markdown_file(
        cls,
        path: Path | str = DEFAULT_HANDBOOK_PATH,
        **kwargs: object,
    ) -> HandbookIndex:
        """Load and index a handbook markdown file from disk."""
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Handbook markdown file not found: {file_path}")
        text = file_path.read_text(encoding="utf-8")
        chunks = chunk_handbook_markdown(text)
        return cls(chunks, **kwargs)  # type: ignore[arg-type]

    def _bm25_scores(self, query: str) -> list[float]:
        """Compute deterministic Okapi BM25 + section-title boost scores."""
        if not self.chunks:
            return []
        q_tokens = tokenize_text(query)
        if not q_tokens:
            return [0.0] * len(self.chunks)

        n_docs = len(self.chunks)
        scores: list[float] = []
        unique_q = set(q_tokens)

        for idx in range(n_docs):
            tf_map = self._doc_term_freqs[idx]
            doc_len = self._doc_lengths[idx]
            title_terms = self._title_term_sets[idx]
            score = 0.0
            for term in q_tokens:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                df = self._doc_freq.get(term, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self._avg_doc_len))
                score += idf * ((tf * (self.k1 + 1.0)) / denom)

            # Section-heading overlap boost prioritizes authoritative policy sections.
            title_hits = len(unique_q & title_terms)
            if title_hits:
                score *= 1.0 + min(0.6, 0.2 * title_hits)
            scores.append(score)

        return scores

    def search_lexical(self, query: str, *, top_k: int = 5) -> list[RetrievedChunk]:
        """Search handbook chunks purely offline via BM25 lexical scoring."""
        scores = self._bm25_scores(query)
        ranked = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)
        results: list[RetrievedChunk] = []
        for idx, score in ranked[:top_k]:
            if score <= 0.0:
                continue
            results.append(
                RetrievedChunk(
                    chunk=self.chunks[idx],
                    score=round(score, 4),
                    lexical_score=round(score, 4),
                    semantic_score=0.0,
                )
            )
        return results

    async def _embed_texts(self, texts: Sequence[str]) -> np.ndarray | None:
        """Compute normalized embedding vectors via ``google-genai`` when configured."""
        if not self.gemini_api_key or not self.gemini_api_key.strip():
            return None
        try:
            from google import genai
        except ImportError:
            return None

        client = genai.Client(api_key=self.gemini_api_key)
        vectors: list[list[float]] = []
        # Batch in groups of 50 to respect API request limits.
        batch_size = 50
        try:
            for start in range(0, len(texts), batch_size):
                batch = list(texts[start : start + batch_size])
                resp = await client.aio.models.embed_content(
                    model=self.embedding_model,
                    contents=batch,
                )
                for emb in resp.embeddings:
                    vectors.append(list(emb.values))
        except Exception:
            return None

        if len(vectors) != len(texts):
            return None
        mat = np.asarray(vectors, dtype=np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.maximum(norms, 1e-12)
        return mat / norms

    async def ensure_embeddings(self) -> bool:
        """Lazily build chunk embeddings if GEMINI_API_KEY is available."""
        if self._embeddings is not None:
            return True
        if not self.chunks or not self.gemini_api_key or not self.gemini_api_key.strip():
            return False
        texts = [f"{c.section_path}\n{c.content}" for c in self.chunks]
        mat = await self._embed_texts(texts)
        if mat is None:
            return False
        self._embeddings = mat
        return True

    async def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        use_embeddings: bool = True,
    ) -> list[RetrievedChunk]:
        """Hybrid search combining BM25 lexical scoring with optional Gemini embeddings."""
        lex_scores = self._bm25_scores(query)
        if not self.chunks:
            return []

        sem_scores: list[float] | None = None
        if use_embeddings and await self.ensure_embeddings():
            q_mat = await self._embed_texts([query])
            if q_mat is not None and self._embeddings is not None:
                sims = np.dot(self._embeddings, q_mat[0])
                sem_scores = [max(0.0, float(v)) for v in sims]

        if sem_scores is None:
            return self.search_lexical(query, top_k=top_k)

        max_lex = max(lex_scores) if lex_scores else 0.0
        max_lex = max(max_lex, 1e-9)

        combined: list[RetrievedChunk] = []
        for idx, chunk in enumerate(self.chunks):
            lex_norm = lex_scores[idx] / max_lex
            sem_val = sem_scores[idx]
            hybrid = 0.55 * lex_norm + 0.45 * sem_val
            if hybrid <= 0.01:
                continue
            combined.append(
                RetrievedChunk(
                    chunk=chunk,
                    score=round(hybrid, 4),
                    lexical_score=round(lex_scores[idx], 4),
                    semantic_score=round(sem_val, 4),
                )
            )

        combined.sort(key=lambda item: item.score, reverse=True)
        return combined[:top_k]
