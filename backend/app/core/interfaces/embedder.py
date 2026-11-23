from abc import ABC, abstractmethod


class Embedder(ABC):
    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of chunk texts for indexing (passage side)."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a single question text for retrieval (query side)."""
