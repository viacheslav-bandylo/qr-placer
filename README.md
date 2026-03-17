# QR Code Auto-Placement Service

A containerized web service that accepts an uploaded image and returns it with a QR code automatically placed in the optimal location using computer-vision heuristics.

## How It Works

The service analyzes uploaded images using OpenCV to find visually "safe" zones (low-variance, uniform areas like walls or sky) and places the QR code there. If no suitable zone is found, the QR falls back to a corner placement with a high-contrast border.

| Scenario | Trigger | Placement |
|----------|---------|-----------|
| **A — Smart Placement** | Safe zone detected (low-variance region) | QR centered in zone with semi-transparent white padding |
| **B — Corner Fallback** | No safe zone found | QR in bottom-right corner with high-contrast border |

## Quick Start

```bash
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000) in your browser, upload an image, and get back the result with a QR code placed automatically.

To stop:

```bash
docker compose down
```

### Local Development (without Docker)

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## API

### `POST /api/upload`

Upload an image for QR code placement.

- **Content-Type:** `multipart/form-data`
- **Field:** `file` — image file (JPEG, PNG, or WEBP)
- **Max size:** 10 MB
- **Min dimensions:** 200×200 px

**Success (200):** Returns a PNG image with `X-Placement-Scenario` header (`A` or `B`).

**Errors:**

| Status | Condition |
|--------|-----------|
| 400 | Unsupported file type, image too small, or corrupted file |
| 413 | File exceeds 10 MB |
| 500 | Unexpected processing failure |

### `GET /health`

Returns `{"status": "ok"}`.

## Tech Stack

- **Backend:** Python 3.11, FastAPI
- **Image Processing:** OpenCV (headless) + Pillow
- **QR Generation:** `qrcode[pil]`
- **Frontend:** Single vanilla HTML/JS file (no build step)
- **Container:** Docker + Compose

## Project Structure

```
├── app/
│   ├── main.py                   # FastAPI entry point
│   ├── routers/upload.py         # /api/upload endpoint
│   ├── services/
│   │   ├── compositor.py         # Orchestrates QR placement
│   │   ├── qr_generator.py       # QR code generation
│   │   └── safe_zone_detector.py # OpenCV safe-zone detection
│   ├── models/schemas.py         # Pydantic models
│   └── utils/image_validation.py # Input validation
├── frontend/index.html           # Chat-style upload UI
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Tuning

Key constants are at the top of each service file:

- `VARIANCE_THRESHOLD` (default: 200.0) — lower values require more uniform zones for Scenario A
- `QR_MIN_SIZE` / `QR_MAX_SIZE` — pixel bounds for QR code size (default: 80–300 px)
- `QR_SIZE_FRACTION` — QR size as fraction of image: `min(w,h) // 5`

## Troubleshooting

- **Container won't start:** Ensure Docker is running and port 8000 is free.
- **Out of disk space:** The service writes temporary files to `temp/`. Clear this directory if needed.
- **QR placement looks wrong:** Adjust `VARIANCE_THRESHOLD` in `app/services/safe_zone_detector.py`. Lower values are stricter (prefer Scenario B); higher values are more permissive.
