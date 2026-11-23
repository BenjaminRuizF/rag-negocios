from pydantic import BaseModel


class Page(BaseModel):
    text: str
    file_name: str
    page_number: int | None = None
    section: str | None = None


class Chunk(BaseModel):
    text: str
    file_name: str
    page_number: int | None = None
    section: str | None = None
    position: int
