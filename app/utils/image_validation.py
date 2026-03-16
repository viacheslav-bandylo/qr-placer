import io

from fastapi import HTTPException, UploadFile
from PIL import Image

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MIN_DIMENSION = 200


async def validate_upload(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload JPEG, PNG, or WEBP.",
        )

    raw_bytes = await file.read()

    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(raw_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File size exceeds 10 MB limit.")

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.verify()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read image. The file may be corrupted.",
        )

    img = Image.open(io.BytesIO(raw_bytes))
    w, h = img.size
    if w < MIN_DIMENSION or h < MIN_DIMENSION:
        raise HTTPException(
            status_code=400,
            detail="Image must be at least 200×200 pixels.",
        )

    return raw_bytes
