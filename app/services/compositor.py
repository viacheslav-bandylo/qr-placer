import io

import numpy as np
from PIL import Image, ImageDraw

from app.models.schemas import ProcessingResult
from app.services.qr_generator import generate_qr
from app.services.safe_zone_detector import find_safe_zone

QR_CONTENT = "https://example.com/invite"
QR_MIN_SIZE = 80
QR_MAX_SIZE = 300
QR_SIZE_FRACTION = 5
CORNER_MARGIN = 16
BORDER_OUTER_WIDTH = 4
BORDER_INNER_WIDTH = 2
PADDING_ALPHA = 180
PADDING_PX = 8


def composite_image(raw_bytes: bytes) -> tuple[bytes, ProcessingResult]:
    image = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    img_w, img_h = image.size

    qr_size = max(QR_MIN_SIZE, min(QR_MAX_SIZE, min(img_w, img_h) // QR_SIZE_FRACTION))
    qr_img = generate_qr(QR_CONTENT, qr_size)

    img_array = np.array(image)
    zone = find_safe_zone(img_array)

    if zone is not None:
        x, y, w, h = zone

        # Clamp QR size to fit within zone
        effective_qr = int(min(qr_size, w * 0.9, h * 0.9))
        if effective_qr < QR_MIN_SIZE:
            zone = None

    if zone is not None:
        x, y, w, h = zone
        effective_qr = int(min(qr_size, w * 0.9, h * 0.9))
        if effective_qr != qr_size:
            qr_img = generate_qr(QR_CONTENT, effective_qr)
            qr_size = effective_qr

        paste_x = x + (w - qr_size) // 2
        paste_y = y + (h - qr_size) // 2

        # Clamp to image bounds
        paste_x = max(0, min(paste_x, img_w - qr_size))
        paste_y = max(0, min(paste_y, img_h - qr_size))

        # Semi-transparent white padding
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        pad_x1 = max(0, paste_x - PADDING_PX)
        pad_y1 = max(0, paste_y - PADDING_PX)
        pad_x2 = min(img_w, paste_x + qr_size + PADDING_PX)
        pad_y2 = min(img_h, paste_y + qr_size + PADDING_PX)
        draw.rectangle([pad_x1, pad_y1, pad_x2, pad_y2], fill=(255, 255, 255, PADDING_ALPHA))
        image = Image.alpha_composite(image, overlay)

        image.paste(qr_img, (paste_x, paste_y), qr_img)
        scenario = "A"
        zone_coords = (x, y, w, h)
    else:
        # Scenario B — corner fallback
        paste_x = img_w - qr_size - CORNER_MARGIN
        paste_y = img_h - qr_size - CORNER_MARGIN

        paste_x = max(0, paste_x)
        paste_y = max(0, paste_y)

        draw = ImageDraw.Draw(image)
        # Outer black border
        draw.rectangle(
            [paste_x - 6, paste_y - 6, paste_x + qr_size + 6, paste_y + qr_size + 6],
            outline=(0, 0, 0, 255),
            width=BORDER_OUTER_WIDTH,
        )
        # Inner white border
        draw.rectangle(
            [paste_x - 2, paste_y - 2, paste_x + qr_size + 2, paste_y + qr_size + 2],
            outline=(255, 255, 255, 255),
            width=BORDER_INNER_WIDTH,
        )

        image.paste(qr_img, (paste_x, paste_y), qr_img)
        scenario = "B"
        zone_coords = None

    # Convert to RGB and save as PNG
    output = image.convert("RGB")
    buf = io.BytesIO()
    output.save(buf, format="PNG")

    result = ProcessingResult(scenario=scenario, zone_coords=zone_coords, qr_size=qr_size)
    return buf.getvalue(), result
