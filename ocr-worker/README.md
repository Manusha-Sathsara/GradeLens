# GradeLens OCR Worker (`ocr-worker`)

Standalone FastAPI OCR microservice wrapping **PaddleOCR** (default) or **Surya OCR** (`OCR_ENGINE=surya`) as a zero-API-cost, self-hosted fallback provider for GradeLens.

## API Endpoints

- `GET /health` — Readiness check returning `{"status": "healthy", "engine": "paddle"}`
- `POST /ocr/extract` — Accepts multipart `file` (PNG/JPEG page image) and optional `page_number` form field; returns JSON matching GradeLens `PageExtractionResult` schema.

## Free Deployment on HuggingFace Spaces (16 GB RAM CPU)

1. Create a new Space on [HuggingFace Spaces](https://huggingface.co/spaces):
   - **SDK**: `Docker`
   - **Hardware**: `CPU basic · 2 vCPU · 16 GB RAM` (Free tier)
   - **Visibility**: `Private` (recommended if processing university result sheets)
2. Upload the contents of `ocr-worker/` (`Dockerfile`, `requirements.txt`, `app.py`) to the Space repository.
3. Add a Space **Secret** in **Settings → Variables and secrets**:
   - `OCR_WORKER_TOKEN`: a long random bearer secret (e.g. `openssl rand -hex 32`)
   - Optionally set `OCR_ENGINE=paddle` (default, lighter CPU footprint) or `OCR_ENGINE=surya` (uncomment `surya-ocr` in `requirements.txt`).
4. Wait for the Docker build to finish and verify `GET https://<your-space>.hf.space/health`.
5. Configure GradeLens `backend/.env`:
   ```env
   SELF_HOSTED_OCR_URL=https://<your-space>.hf.space
   SELF_HOSTED_OCR_TOKEN=<same-bearer-token>
   OCR_FALLBACK_PROVIDERS=groq,mistral,self_hosted
   ```

## Local Docker Run

```bash
cd ocr-worker
docker build -t gradelens-ocr-worker .
docker run -p 7860:7860 -e OCR_WORKER_TOKEN=dev-secret gradelens-ocr-worker
```
