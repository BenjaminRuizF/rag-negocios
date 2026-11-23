from abc import ABC, abstractmethod

from app.schemas.ingestion import Chunk


class VectorStore(ABC):
    @abstractmethod
    def add(
        self,
        workspace_id: str,
        document_id: str,
        chunks: list[Chunk],
        vectors: list[list[float]],
    ) -> None: ...

    @abstractmethod
    def search(
        self,
        workspace_id: str,
        query_vector: list[float],
        top_k: int,
    ) -> list[tuple[Chunk, float]]: ...

    @abstractmethod
    def delete(self, workspace_id: str, document_id: str) -> None: ...
