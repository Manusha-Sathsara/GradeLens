"""Tests for Phase 5 OCR providers, fallback pipeline, normalization, and ocr-worker."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from services.ocr.models import CellBox, PageExtractionResult, PreprocessedPage
from services.ocr.pipeline import (
    OCRPipeline,
    infer_degree_from_index,
    match_roster_index,
    normalize_grade,
    normalize_module_code,
)
from services.ocr.providers.base import OCRProvider, OCRProviderError
from services.ocr.providers.gemini import GeminiOCRProvider
from services.ocr.providers.groq import GroqOCRProvider
from services.ocr.providers.mistral import MistralOCRProvider, parse_mistral_ocr_response
from services.ocr.providers.self_hosted import SelfHostedOCRProvider


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (320, 240), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _sample_preprocessed_page(expected_rows: int = 2) -> PreprocessedPage:
    cells = [
        CellBox(
            row_idx=i,
            index_bbox=(10, 20 + i * 30, 120, 25),
            grade_bbox=(135, 20 + i * 30, 60, 25),
            ink_anomaly_score=0.75 if i == 1 else 0.05,
            anomaly_reasons=["strikethrough detected"] if i == 1 else [],
            needs_review=(i == 1),
        )
        for i in range(expected_rows)
    ]
    return PreprocessedPage(
        page_number=1,
        width=320,
        height=240,
        dpi=275,
        image_bytes=_sample_png_bytes(),
        detected_cells=cells,
        expected_row_count=expected_rows,
        flagged_anomaly_rows=1 if expected_rows > 1 else 0,
    )


def test_normalization_and_degree_inference():
    assert normalize_module_code("is 2104") == "IS2104"
    assert normalize_module_code("IS EGP 1101") == "IS-EGP-1101"
    assert normalize_module_code("1S 1102") == "IS1102"
    assert normalize_grade("absent") == "AB"
    assert normalize_grade("WH") == "HOLD"
    assert normalize_grade("mc") == "MEDICAL"
    assert normalize_grade("Z+") == "INVALID"

    assert infer_degree_from_index("22FIS0447") == "IS"
    assert infer_degree_from_index("22CIS0240") == "CIS"
    assert infer_degree_from_index("20APC4567") == "APC"
    assert infer_degree_from_index("22FSE0101") == "SE"


def test_fuzzy_roster_matching_rapidfuzz_and_difflib_fallback():
    roster = {"22FIS0447": 101, "22CIS0240": 102}

    idx, sid, score, status = match_roster_index("22FIS0447", roster)
    assert (idx, sid, status) == ("22FIS0447", 101, "exact")
    assert score == 100.0

    # Single OCR typo ('1' instead of 'I') should fuzzy-match via rapidfuzz
    idx2, sid2, score2, status2 = match_roster_index("22F1S0447", roster, threshold=85.0)
    assert (idx2, sid2, status2) == ("22FIS0447", 101, "fuzzy")
    assert score2 >= 85.0

    # Force difflib fallback path
    with patch("services.ocr.pipeline._rf_process", None), patch(
        "services.ocr.pipeline._rf_fuzz", None
    ):
        idx3, sid3, score3, status3 = match_roster_index("22F1S0447", roster, threshold=85.0)
        assert (idx3, sid3, status3) == ("22FIS0447", 101, "fuzzy")
        assert score3 >= 85.0


@pytest.mark.asyncio
async def test_gemini_provider_structured_output():
    fake_payload = {
        "module_code": "IS 2104",
        "semester": 2,
        "rows": [
            {"index_number": "22FIS0447", "grade": "A-", "confidence": 0.99, "notes": ""},
        ],
    }

    async def fake_generate_content(**kwargs):
        return SimpleNamespace(parsed=None, text=json.dumps(fake_payload))

    fake_client = MagicMock()
    fake_client.aio.models.generate_content = fake_generate_content

    with patch("google.genai.Client", return_value=fake_client):
        provider = GeminiOCRProvider(api_key="test-key")
        res = await provider.extract_page(_sample_preprocessed_page(1))

    assert res.provider == "gemini"
    assert res.module_code == "IS 2104"
    assert len(res.rows) == 1
    assert res.rows[0].index_number == "22FIS0447"


@pytest.mark.asyncio
async def test_groq_provider_with_mock_http():
    response_body = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "module_code": "IS1102",
                            "semester": 1,
                            "rows": [{"index_number": "22FIS0449", "grade": "B+", "confidence": 0.94}],
                        }
                    )
                }
            }
        ]
    }
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=response_body)
    )
    provider = GroqOCRProvider(api_key="gsk-test")

    real_async_client = httpx.AsyncClient
    with patch(
        "services.ocr.providers.groq.httpx.AsyncClient",
        side_effect=lambda **kw: real_async_client(transport=transport, **kw),
    ):
        res = await provider.extract_page(_sample_preprocessed_page(1))

    assert res.provider == "groq"
    assert res.rows[0].grade == "B+"


def test_mistral_markdown_table_parser_and_http():
    payload = {
        "pages": [
            {
                "index": 0,
                "markdown": (
                    "## Result Sheet IS2104\nSemester II\n"
                    "| Index No | Grade | Index No | Grade |\n"
                    "| --- | --- | --- | --- |\n"
                    "| 22FIS0447 | A- | 22CIS0240 | B |\n"
                ),
            }
        ]
    }
    parsed = parse_mistral_ocr_response(payload, page_number=1)
    assert parsed.module_code == "IS2104"
    assert parsed.semester == 2
    assert [(r.index_number, r.grade) for r in parsed.rows] == [
        ("22FIS0447", "A-"),
        ("22CIS0240", "B"),
    ]


@pytest.mark.asyncio
async def test_mistral_and_self_hosted_providers_mock_http():
    mistral_json = {
        "pages": [{"markdown": "Module: IS1105\n| 20APC4567 | C+ |"}]
    }
    self_hosted_json = {
        "module_code": "IS1105",
        "semester": 1,
        "rows": [{"index_number": "20APC4567", "grade": "C+", "confidence": 0.91}],
    }

    real_client = httpx.AsyncClient
    m_transport = httpx.MockTransport(lambda req: httpx.Response(200, json=mistral_json))
    sh_transport = httpx.MockTransport(lambda req: httpx.Response(200, json=self_hosted_json))

    m_prov = MistralOCRProvider(api_key="m-test")
    sh_prov = SelfHostedOCRProvider(base_url="https://worker.example.com")

    with patch(
        "services.ocr.providers.mistral.httpx.AsyncClient",
        side_effect=lambda **kw: real_client(transport=m_transport, **kw),
    ):
        m_res = await m_prov.extract_page(_sample_preprocessed_page(1))
    assert m_res.rows[0].index_number == "20APC4567"

    with patch(
        "services.ocr.providers.self_hosted.httpx.AsyncClient",
        side_effect=lambda **kw: real_client(transport=sh_transport, **kw),
    ):
        sh_res = await sh_prov.extract_page(_sample_preprocessed_page(1))
    assert sh_res.provider == "self_hosted"
    assert sh_res.rows[0].grade == "C+"


class _FailingProvider(OCRProvider):
    name = "failing_primary"

    def is_configured(self) -> bool:
        return True

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        raise OCRProviderError("simulated rate limit 429")


class _StubProvider(OCRProvider):
    name = "stub_fallback"

    def __init__(self, rows: list[dict]):
        self._rows = rows

    def is_configured(self) -> bool:
        return True

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        from services.ocr.providers.base import parse_provider_payload

        return parse_provider_payload(
            {"module_code": "IS 2104", "semester": 2, "rows": self._rows},
            page_number=page.page_number,
            provider_name=self.name,
        )


@pytest.mark.asyncio
async def test_pipeline_fallback_parity_and_anomaly_propagation():
    prep_page = _sample_preprocessed_page(expected_rows=2)
    fallback = _StubProvider(
        [
            {"index_number": "22FIS0447", "grade": "A-", "confidence": 0.96},
            {"index_number": "22F1S0449", "grade": "B", "confidence": 0.92},
        ]
    )
    pipeline = OCRPipeline(providers=[_FailingProvider(), fallback])

    with patch("services.ocr.pipeline.preprocess_document", return_value=[prep_page]):
        batch = await pipeline.process_document(
            _sample_png_bytes(),
            roster={"22FIS0447": 1, "22FIS0449": 2},
        )

    assert batch.module_code == "IS2104"
    assert batch.provider_used == "stub_fallback"
    assert batch.fallback_chain_tried == ["failing_primary", "stub_fallback"]
    assert batch.cell_parity_ok is True
    assert batch.total_rows == 2
    assert batch.rows[0].inferred_degree == "IS"
    assert batch.rows[0].match_status == "exact"
    assert batch.rows[1].match_status == "fuzzy"
    assert batch.rows[1].needs_review is True
    assert batch.rows[1].ink_anomaly_score == 0.75

    # Verify parity mismatch detection when extracted rows != expected_row_count
    mismatch_fallback = _StubProvider(
        [{"index_number": "22FIS0447", "grade": "A-", "confidence": 0.96}]
    )
    pipeline_mismatch = OCRPipeline(providers=[mismatch_fallback])
    with patch("services.ocr.pipeline.preprocess_document", return_value=[prep_page]):
        bad_batch = await pipeline_mismatch.process_document(_sample_png_bytes())
    assert bad_batch.cell_parity_ok is False
    assert bad_batch.needs_review is True
    assert any("parity mismatch" in w for w in bad_batch.warnings)


def test_ocr_worker_fastapi_endpoints():
    worker_path = Path(__file__).resolve().parents[2] / "ocr-worker" / "app.py"
    spec = importlib.util.spec_from_file_location("ocr_worker_app", worker_path)
    assert spec is not None and spec.loader is not None
    worker_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker_mod)

    client = TestClient(worker_mod.app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    fake_detections = [
        (100.0, 20.0, "IS2104 Semester II", 0.99),
        (100.0, 80.0, "22FIS0447", 0.97),
        (250.0, 81.0, "A-", 0.95),
    ]
    with patch.object(worker_mod, "_run_paddle", return_value=fake_detections):
        resp = client.post(
            "/ocr/extract",
            files={"file": ("page_1.png", _sample_png_bytes(), "image/png")},
            data={"page_number": "1"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["module_code"] == "IS2104"
    assert body["semester"] == 2
    assert body["rows"][0]["index_number"] == "22FIS0447"
    assert body["rows"][0]["grade"] == "A-"
