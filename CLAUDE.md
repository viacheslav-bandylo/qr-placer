# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

QR Code Auto-Placement Service — a containerized web service that accepts an uploaded image and returns it with a QR code placed in the optimal location using computer-vision heuristics. See `SPEC.md` for the full specification.

## Commands

```bash
# Build and run
docker compose up --build        # Start the service at http://localhost:8000
docker compose down              # Stop

# Local development (without Docker)
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Health check
curl http://localhost:8000/health
```

There are no tests, linter, or formatter configured in this project.

## Architecture

**Backend:** Python 3.11, FastAPI. **Frontend:** Single vanilla HTML/JS file (`frontend/index.html`), no build step.

Request flow:
1. `POST /api/upload` → `app/routers/upload.py` — receives multipart image upload
2. `app/utils/image_validation.py` — validates MIME type, file size (≤10MB), dimensions (≥200×200)
3. `app/services/compositor.py` — orchestrates processing:
   - Generates QR code via `app/services/qr_generator.py`
   - Runs safe-zone detection via `app/services/safe_zone_detector.py` (OpenCV sliding-window variance analysis on grayscale image)
   - **Scenario A:** Safe zone found → QR centered in zone with semi-transparent white padding
   - **Scenario B:** No safe zone → QR placed in bottom-right corner with high-contrast border
4. Returns processed PNG with `X-Placement-Scenario` header

Key constants are at the top of each service file (`VARIANCE_THRESHOLD`, `QR_MIN_SIZE`, etc.) — tune these to adjust placement behavior.

## Endpoints

- `GET /` — serves frontend
- `GET /health` — returns `{"status": "ok"}`
- `POST /api/upload` — image processing (multipart form, field: `file`)

## Constraints

- Pin all dependency versions exactly as listed in `requirements.txt` (per spec).
- Supported input: JPEG, PNG, WEBP only. Minimum 200×200px. Max 10MB.
- QR size: `min(w,h) // 5`, clamped to [80, 300] px.
