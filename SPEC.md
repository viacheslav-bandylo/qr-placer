# SPEC.md — QR Code Auto-Placement System

> **Target Agent:** Claude Code (or any AI coding agent)
> **Prototype Tier:** Functional MVP — monolithic, containerized, zero external cloud dependencies
> **Last Updated:** 2026-03-16

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [API Documentation](#3-api-documentation)
4. [Implementation Plan](#4-implementation-plan)
5. [Edge Case Handling](#5-edge-case-handling)

---

## 1. Project Overview

### 1.1 Goal

Build a containerized web service that accepts an uploaded image and returns a new image with a QR code automatically placed in the optimal location. The placement engine uses computer-vision heuristics to find the largest visually "safe" zone in the image. If no safe zone is found, a fallback corner-placement strategy is used.

### 1.2 User Journey

```
User opens browser → uploads image via chat-like UI
         ↓
Backend receives image → generates QR code → runs placement analysis
         ↓
Scenario A: safe zone found  →  QR placed inside safe zone, semi-transparent blend
Scenario B: no safe zone     →  QR placed bottom-right corner with high-contrast border
         ↓
Processed image returned inline in the UI for immediate download
```

### 1.3 Scope & Non-Goals

| In Scope | Out of Scope |
|---|---|
| Single-image upload & processing | Batch processing |
| QR code generation (static URL/text) | Dynamic QR content per user |
| Safe-zone detection via OpenCV | ML-based semantic segmentation |
| Chat-style single-page frontend | Auth, user accounts |
| Docker-based local deployment | Cloud hosting / CI/CD pipeline |
| JPEG, PNG, WEBP input formats | GIF, SVG, TIFF, RAW |

### 1.4 Acceptance Criteria

- [ ] Container starts with `docker compose up` and is ready within 30 seconds.
- [ ] Upload an image via the browser UI and receive a processed image in response.
- [ ] Scenario A fires when a qualifying safe zone exists.
- [ ] Scenario B fires as fallback when no safe zone qualifies.
- [ ] Unsupported file types return a user-facing error message (no server crash).
- [ ] Images smaller than 200×200 px return a user-facing error message.

---

## 2. System Architecture

### 2.1 File Tree

```
qr-placement/
│
├── app/
│   ├── main.py                  # FastAPI app entry point
│   ├── routers/
│   │   └── upload.py            # /upload and /result endpoints
│   ├── services/
│   │   ├── qr_generator.py      # QR code generation logic
│   │   ├── safe_zone_detector.py # Scenario A: image analysis
│   │   └── compositor.py        # Overlay & blending logic (A + B)
│   ├── models/
│   │   └── schemas.py           # Pydantic request/response models
│   └── utils/
│       └── image_validation.py  # File type + size guards
│
├── frontend/
│   └── index.html               # Single-file chat-style UI (vanilla JS)
│
├── temp/                        # Runtime temp storage (gitignored, Docker volume)
│
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── SPEC.md                      # This file
```

### 2.2 `requirements.txt`

```text
fastapi==0.111.0
uvicorn[standard]==0.29.0
python-multipart==0.0.9       # Required for FastAPI file uploads
Pillow==10.3.0                 # Image I/O and manipulation
opencv-python-headless==4.9.0.80  # Safe-zone analysis (no GUI deps)
qrcode[pil]==7.4.2             # QR code generation
numpy==1.26.4                  # Array ops for OpenCV
aiofiles==23.2.1               # Async file I/O for temp writes
```

> **Agent note:** Pin all versions exactly as listed. Do not upgrade unless a build error requires it.

### 2.3 Tech Stack Summary

| Layer | Technology | Rationale |
|---|---|---|
| Backend | Python 3.11 + FastAPI | Async, fast prototyping, good file upload support |
| Image Processing | OpenCV (headless) + Pillow | OpenCV for analysis, Pillow for compositing |
| QR Generation | `qrcode[pil]` | Native Pillow output, no extra deps |
| Frontend | Vanilla HTML/JS (single file) | Zero build step, served as a static file by FastAPI |
| Container | Docker + Compose | Reproducible environment, single command startup |

---

## 3. API Documentation

### 3.1 `POST /api/upload`

Accepts a multipart image upload, processes it, and returns the result image.

**Request**

```
Content-Type: multipart/form-data

Field name : file
Field type : image file (JPEG, PNG, WEBP)
Max size   : 10 MB
```

**Success Response — `200 OK`**

```
Content-Type: image/png

Body: raw PNG bytes of the processed image
```

The response image is returned directly as binary, allowing the frontend to display it inline via a Blob URL.

**Error Responses**

| Status | Condition | Body (JSON) |
|---|---|---|
| `400 Bad Request` | Unsupported file type | `{"detail": "Unsupported file type. Upload JPEG, PNG, or WEBP."}` |
| `400 Bad Request` | Image too small | `{"detail": "Image must be at least 200×200 pixels."}` |
| `413 Request Entity Too Large` | File > 10 MB | `{"detail": "File size exceeds 10 MB limit."}` |
| `500 Internal Server Error` | Unexpected processing failure | `{"detail": "Processing failed. See server logs."}` |

### 3.2 `GET /`

Serves `frontend/index.html` as the root page. FastAPI should mount this via `StaticFiles` or a simple root route handler.

### 3.3 `GET /health`

Returns `{"status": "ok"}`. Used by Docker health check.

---

## 4. Implementation Plan

Follow these steps **in order**. Complete each step fully before proceeding.

---

### Step 1 — Project Scaffold

1. Create the directory structure exactly as shown in §2.1.
2. Create an empty `temp/` directory and add a `.gitkeep` file inside it.
3. Create `requirements.txt` with the exact contents from §2.2.
4. Create `app/__init__.py` (empty) and `app/routers/__init__.py` (empty) and `app/services/__init__.py` (empty) and `app/models/__init__.py` (empty) and `app/utils/__init__.py` (empty).

---

### Step 2 — Pydantic Schemas (`app/models/schemas.py`)

Define the following:

```python
from pydantic import BaseModel

class ProcessingResult(BaseModel):
    scenario: str        # "A" or "B"
    zone_coords: tuple   # (x, y, w, h) of detected zone, or None for scenario B
    qr_size: int         # pixel dimensions of QR code placed
```

This schema is used internally for logging/debugging only. The HTTP response is always raw image bytes.

---

### Step 3 — Image Validation (`app/utils/image_validation.py`)

Implement a function `validate_upload(file: UploadFile) -> bytes` that:

1. **Checks MIME type** from `file.content_type`. Allow: `image/jpeg`, `image/png`, `image/webp`. Raise `HTTPException(400)` for anything else.
2. **Reads raw bytes** via `await file.read()`.
3. **Checks file size**: if `len(bytes) > 10 * 1024 * 1024`, raise `HTTPException(413)`.
4. **Opens with Pillow** (`Image.open(io.BytesIO(raw_bytes))`) and checks dimensions. If either dimension < 200px, raise `HTTPException(400)`.
5. Returns `raw_bytes`.

---

### Step 4 — QR Code Generator (`app/services/qr_generator.py`)

Implement `generate_qr(content: str, size: int) -> PIL.Image.Image`:

1. Use `qrcode.QRCode` with `error_correction=qrcode.constants.ERROR_CORRECT_H`, `box_size=10`, `border=2`.
2. Add `content` (hardcode `"https://example.com/invite"` for prototype).
3. Call `.make(fit=True)` then `.make_image(fill_color="black", back_color="white")`.
4. Convert to RGBA.
5. Resize the output to `(size, size)` using `Image.LANCZOS`.
6. Return the PIL Image.

`size` will be passed in by the compositor. Default recommended: `min(image_w, image_h) // 5`, clamped to range `[80, 300]` px.

---

### Step 5 — Safe Zone Detector (`app/services/safe_zone_detector.py`)

This is the core logic. Implement `find_safe_zone(img_array: np.ndarray) -> tuple | None`.

#### 5.1 Preprocessing

1. Convert the image to **grayscale**.
2. Apply a **Gaussian blur** (`ksize=(5,5), sigmaX=0`) to suppress noise.

#### 5.2 Sliding Window Scan

1. Define `WINDOW_SIZES = [0.25, 0.20, 0.15]` as fractions of the smaller image dimension.
2. Define `STRIDE_FRACTION = 0.05` (stride = 5% of image dimension).
3. Define `VARIANCE_THRESHOLD = 200.0` (empirically chosen; low variance = visually flat area).
4. For each window size fraction (largest first):
   - Compute `w = h = int(min(img_w, img_h) * fraction)`.
   - Compute `stride = max(1, int(min(img_w, img_h) * STRIDE_FRACTION))`.
   - Slide the window across the entire image with the given stride (nested loops over `x` and `y`).
   - For each window position, extract the ROI from the grayscale array.
   - Compute `variance = np.var(roi)`.
   - If `variance < VARIANCE_THRESHOLD`, record the candidate: `(x, y, w, h, variance)`.
5. If any candidates were found, return the one with the **lowest variance** (most uniform).
6. If no candidates found across all window sizes, return `None`.

#### 5.3 Return Value

- Returns `(x, y, w, h)` of the best zone if found.
- Returns `None` if no zone found → triggers Scenario B.

---

### Step 6 — Compositor (`app/services/compositor.py`)

Implement `composite_image(raw_bytes: bytes) -> tuple[bytes, ProcessingResult]`.

#### 6.1 Setup

1. Open image from `raw_bytes` with Pillow. Convert to `RGBA`.
2. Compute `qr_size = max(80, min(300, min(img_w, img_h) // 5))`.
3. Generate QR: `qr_img = generate_qr("https://example.com/invite", qr_size)`.

#### 6.2 Scenario A — Smart Placement

1. Convert PIL image to numpy array (`np.array(image)`).
2. Call `find_safe_zone(img_array)`.
3. If a zone `(x, y, w, h)` is returned:
   - Center the QR within the zone: `paste_x = x + (w - qr_size) // 2`, `paste_y = y + (h - qr_size) // 2`.
   - Clamp coordinates to be within image bounds.
   - Create a **semi-transparent white padding** around the QR:
     - Draw a white rectangle 8px larger on each side at the paste position.
     - Set alpha of that rectangle to 180 (out of 255).
   - Paste the QR code onto the RGBA image using `image.paste(qr_img, (paste_x, paste_y), qr_img)`.
   - Set `scenario = "A"`.

#### 6.3 Scenario B — Corner Fallback

If `find_safe_zone` returns `None`:

1. Compute `margin = 16` (px from edge).
2. Compute `paste_x = img_w - qr_size - margin`, `paste_y = img_h - qr_size - margin`.
3. Draw a **high-contrast border** around the QR placement area:
   - Outer rectangle: black, 4px thick, from `(paste_x - 6, paste_y - 6)` to `(paste_x + qr_size + 6, paste_y + qr_size + 6)`.
   - Inner rectangle: white, 2px thick, offset 2px inside the outer.
4. Paste QR code at `(paste_x, paste_y)`.
5. Set `scenario = "B"`.

#### 6.4 Output

1. Convert final RGBA image back to RGB (for JPEG compat): `image.convert("RGB")`.
2. Save to a `BytesIO` buffer as PNG (PNG is lossless and preserves any blending).
3. Return `(buffer.getvalue(), ProcessingResult(...))`.

---

### Step 7 — Router (`app/routers/upload.py`)

```python
from fastapi import APIRouter, UploadFile, File
from fastapi.responses import Response
from app.utils.image_validation import validate_upload
from app.services.compositor import composite_image

router = APIRouter()

@router.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    raw_bytes = await validate_upload(file)
    processed_bytes, result = composite_image(raw_bytes)
    return Response(
        content=processed_bytes,
        media_type="image/png",
        headers={"X-Placement-Scenario": result.scenario}
    )
```

Include `X-Placement-Scenario` header so the frontend can display which scenario fired.

---

### Step 8 — FastAPI Entry Point (`app/main.py`)

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.routers.upload import router

app = FastAPI(title="QR Placement Service")
app.include_router(router)
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
async def root():
    return FileResponse("frontend/index.html")

@app.get("/health")
async def health():
    return {"status": "ok"}
```

---

### Step 9 — Frontend (`frontend/index.html`)

Build a **single self-contained HTML file** with embedded CSS and JS. No frameworks, no build step.

#### Layout Requirements

- Full-viewport dark background (`#1a1a2e`).
- Centered card (max-width: 600px) with rounded corners and subtle shadow.
- **"Chat-like" message list** (`<div id="messages">`) that grows downward.
- **Drag-and-drop upload zone** that also opens a file picker on click.
- A **"Send" button** (or Enter key) to submit.
- After upload, show:
  - A user bubble with the filename and file size.
  - A loading indicator ("Processing…") as an assistant bubble.
  - On success: replace the loading indicator with the processed image inline (as an `<img>` tag with a `src` set to an `ObjectURL`), a scenario badge (`Scenario A — Smart Placement` or `Scenario B — Corner Fallback`), and a **"Download"** button.
  - On error: show the error message in red inside an assistant bubble.

#### JS Logic

```javascript
// Pseudocode — implement fully in vanilla JS

async function submitImage(file) {
  appendUserMessage(file.name, file.size);
  const loadingId = appendAssistantMessage("Processing...", "loading");

  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch("/api/upload", { method: "POST", body: formData });

    if (!response.ok) {
      const err = await response.json();
      replaceMessage(loadingId, `Error: ${err.detail}`, "error");
      return;
    }

    const scenario = response.headers.get("X-Placement-Scenario");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    replaceMessage(loadingId, { imageUrl: url, scenario }, "result");
  } catch (e) {
    replaceMessage(loadingId, "Network error. Is the server running?", "error");
  }
}
```

---

### Step 10 — Dockerfile

```dockerfile
FROM python:3.11-slim

# System deps for OpenCV headless
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY frontend/ ./frontend/

RUN mkdir -p temp

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

### Step 11 — docker-compose.yml

```yaml
version: "3.9"

services:
  qr-placement:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./temp:/app/temp
    environment:
      - PYTHONUNBUFFERED=1
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
    restart: unless-stopped
```

---

### Step 12 — Final Integration Checklist

After writing all files, verify the following before declaring done:

- [ ] `docker compose build` completes without error.
- [ ] `docker compose up` starts the container and `/health` returns `{"status": "ok"}`.
- [ ] Uploading a photo with a clear sky or wall triggers **Scenario A** (`X-Placement-Scenario: A`).
- [ ] Uploading a busy, high-texture image (e.g., a dense crowd photo) triggers **Scenario B**.
- [ ] Uploading a `.pdf` file returns a `400` error visible in the UI.
- [ ] Uploading a 100×100 px PNG returns a `400` error visible in the UI.
- [ ] The processed image downloads correctly with the "Download" button.
- [ ] No temporary files are left in `temp/` after the request completes (cleanup handled in the router with `try/finally` if temp files are ever written).

---

## 5. Edge Case Handling

All guards must return **user-facing JSON error messages** — never expose stack traces to the client.

### 5.1 Input Validation Matrix

| Condition | Detection Point | HTTP Status | User Message |
|---|---|---|---|
| Non-image MIME type (e.g., PDF, text) | `image_validation.py` — MIME check | 400 | "Unsupported file type. Upload JPEG, PNG, or WEBP." |
| MIME spoofing (extension mismatch) | `image_validation.py` — Pillow `open()` fails | 400 | "Could not read image. The file may be corrupted." |
| File too large (> 10 MB) | `image_validation.py` — byte length check | 413 | "File size exceeds 10 MB limit." |
| Image too small (< 200×200 px) | `image_validation.py` — dimension check | 400 | "Image must be at least 200×200 pixels." |
| Empty file (0 bytes) | `image_validation.py` — byte length == 0 | 400 | "Uploaded file is empty." |
| No file attached | FastAPI built-in multipart validation | 422 | FastAPI default 422 response (acceptable) |

### 5.2 Processing Edge Cases

| Condition | Handling |
|---|---|
| QR code would be larger than the detected safe zone | Clamp `qr_size` to `min(qr_size, zone_w * 0.9, zone_h * 0.9)` |
| Safe zone is at image edge (paste would go OOB) | Clamp `paste_x` and `paste_y` to `[0, img_w - qr_size]` and `[0, img_h - qr_size]` |
| Very small image passes minimum (200×200) but QR would exceed it | Enforce minimum QR size of 80px; if image is ≤ 200px in either dimension after clamping, use Scenario B corner placement |
| Grayscale or single-channel input image | Convert to RGB via Pillow before processing: `image.convert("RGBA")` — this handles 1-channel, L, P modes gracefully |
| Animated WEBP or multi-frame input | Use `Image.open().convert("RGBA")` on frame 0 only — subsequent frames are discarded |
| OpenCV or Pillow throws unexpected exception | Wrap `composite_image()` call in `try/except Exception` in the router; return `HTTPException(500)` |

### 5.3 Operational Edge Cases

| Condition | Handling |
|---|---|
| `temp/` directory does not exist on startup | Create it at startup in `main.py` using `os.makedirs("temp", exist_ok=True)` |
| Container out of disk space | Let the OS error propagate; FastAPI returns 500. Add a disk-space health tip to the README. |
| Concurrent uploads | FastAPI's async model handles this natively; no shared mutable state exists in the processing pipeline |

### 5.4 Constants Reference

Centralise all tuneable constants at the top of each service file for easy adjustment:

```python
# safe_zone_detector.py
WINDOW_SIZE_FRACTIONS = [0.25, 0.20, 0.15]
STRIDE_FRACTION       = 0.05
VARIANCE_THRESHOLD    = 200.0
GAUSSIAN_KERNEL       = (5, 5)

# compositor.py
QR_CONTENT            = "https://example.com/invite"
QR_MIN_SIZE           = 80      # px
QR_MAX_SIZE           = 300     # px
QR_SIZE_FRACTION      = 5       # qr_size = min(w,h) // QR_SIZE_FRACTION
CORNER_MARGIN         = 16      # px from edge for Scenario B
BORDER_OUTER_WIDTH    = 4       # px
BORDER_INNER_WIDTH    = 2       # px
PADDING_ALPHA         = 180     # 0-255 for white backing in Scenario A
```

---

*End of SPEC.md*
