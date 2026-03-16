from pydantic import BaseModel


class ProcessingResult(BaseModel):
    scenario: str
    zone_coords: tuple | None
    qr_size: int
