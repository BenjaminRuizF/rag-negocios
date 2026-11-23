from abc import ABC, abstractmethod

from app.schemas.ingestion import Chunk, Page


class Chunker(ABC):
    @abstractmethod
    def split(self, pages: list[Page]) -> list[Chunk]:
        """Split a document's pages into overlapping text chunks."""
