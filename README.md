# AI Video Ad Generator

High-performance video ad generator supporting 4-track timeline assembly, multi-hook A/B performance variants, OpenCV quality gates, and pluggable AI backends (Fal.ai, Replicate, ElevenLabs).

## Services

| Service | Port | Description |
| :--- | :--- | :--- |
| **Agent Studio UI** | `8503` | Multi-agent studio with live DAG execution, multi-hook A/B player, and cost ledger |
| **Legacy Pipeline UI** | `8502` | Linear 4-shot storyboard workflow |
| **REST API** | `8000` | FastAPI service with batch and multi-hook video endpoints |

---

## Quickstart

### 1. Environment Setup

Create a `.env` file in the project root:

```bash
GEMINI_API_KEY=your_gemini_api_key
REPLICATE_API_TOKEN=your_replicate_token      # Optional if using Fal.ai or Mock
FAL_KEY=your_fal_key                          # Optional (Wan 2.2 / Kling Turbo)
ELEVENLABS_API_KEY=your_elevenlabs_key        # Optional
```

*Note: If API keys are omitted, the studio automatically runs in offline Mock mode for zero-cost local testing and development.*

### 2. Run with Docker Compose

```bash
docker compose up --build
```

### 3. Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run Agent Studio UI
streamlit run agent_app.py --server.port 8503

# Run REST API
python api.py
```

---

## REST API Reference

Interactive Swagger docs available at `http://localhost:8000/docs`.

### Generate Multi-Hook A/B Ad Variants

Generates 1 shared core body + 3 high-impact opening hooks (Pain Point, Curiosity, Social Proof) yielding 3 exportable ad variants in a single run.

```bash
curl -X POST "http://localhost:8000/generate-multi-hook-ad" \
  -F "product_type=HydroGlow Serum" \
  -F "brand_message=24-hour hydration with natural hyaluronic acid" \
  -F "target_audience=Skincare enthusiasts" \
  -F "language=english" \
  -F "ad_format=9:16"
```

### Standard Ad Generation

```bash
curl -X POST "http://localhost:8000/generate-ad" \
  -F "product_type=Nova Smartwatch Ultra" \
  -F "brand_message=Track heart rate, sleep, and workouts with precision" \
  -F "target_audience=Young professionals" \
  -F "language=English" \
  -F "ad_format=Vertical (9:16) - Mobile/Social Media" \
  -o output_ad.mp4
```

### Health Check

```bash
curl http://localhost:8000/health
```

---

## Testing

Run unit and integration test suites:

```bash
PYTHONPATH=. pytest tests/ -v
```

Lint and format code:

```bash
ruff check .
ruff format .
```