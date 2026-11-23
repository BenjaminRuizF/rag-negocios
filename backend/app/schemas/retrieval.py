from pydantic import BaseModel

from app.schemas.ingestion import Chunk


class RetrievedFragment(BaseModel):
    id: str
    chunk: Chunk
    distance: float
