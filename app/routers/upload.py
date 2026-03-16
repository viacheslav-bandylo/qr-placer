import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.services.compositor import composite_image
from app.utils.image_validation import validate_upload

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    raw_bytes = await validate_upload(file)
    try:
        processed_bytes, result = composite_image(raw_bytes)
    except Exception:
        logger.exception("Image processing failed")
        raise HTTPException(status_code=500, detail="Processing failed. See server logs.")
    return Response(
        content=processed_bytes,
        media_type="image/png",
        headers={"X-Placement-Scenario": result.scenario},
    )
