from pathlib import Path
from typing import Any

import chromadb

from app.core.interfaces.vectorstore import VectorStore
from app.schemas.ingestion import Chunk


def _chunk_metadata(document_id: str, chunk: Chunk) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "document_id": document_id,
        "file_name": chunk.file_name,
        "position": chunk.position,
    }
    if chunk.page_number is not None:
        metadata["page_number"] = chunk.page_number
    if chunk.section is not None:
        metadata["section"] = chunk.section
    return metadata


def _chunk_from_result(text: str, metadata: dict[str, Any]) -> Chunk:
    return Chunk(
        text=text,
        file_name=metadata["file_name"],
        page_number=metadata.get("page_number"),
        section=metadata.get("section"),
        position=metadata["position"],
    )


class ChromaVectorStore(VectorStore):
    """Chroma adapter with one collection per workspace.

    Isolation between workspaces is structural: each workspace gets its
    own Chroma collection, so a search can never return another
    workspace's fragments by construction, not just by a where-filter
    that could be forgotten in some call site.

    `search` returns Chroma's cosine distance (0 = identical, higher =
    less similar) as the score, not a similarity.

    `workspace_id` is not validated here: per the SDD, the workspace is
    validated in the backend before reaching this store, not re-checked
    by each component.
    """

    def __init__(self, persist_directory: str | Path) -> None:
        self._client = chromadb.PersistentClient(path=str(persist_directory))

    def _collection(self, workspace_id: str):
        return self._client.get_or_create_collection(
            name=f"workspace_{workspace_id}",
            metadata={"hnsw:space": "cosine"},
        )

    def add(
        self,
        workspace_id: str,
        document_id: str,
        chunks: list[Chunk],
        vectors: list[list[float]],
    ) -> None:
        if not chunks:
            return
        collection = self._collection(workspace_id)
        new_ids = [f"{document_id}:{chunk.position}" for chunk in chunks]
        existing = collection.get(where={"document_id": document_id})
        stale_ids = [chunk_id for chunk_id in existing["ids"] if chunk_id not in new_ids]
        if stale_ids:
            collection.delete(ids=stale_ids)
        collection.upsert(
            ids=new_ids,
            embeddings=vectors,
            documents=[chunk.text for chunk in chunks],
            metadatas=[_chunk_metadata(document_id, chunk) for chunk in chunks],
        )

    def search(
        self,
        workspace_id: str,
        query_vector: list[float],
        top_k: int,
    ) -> list[tuple[Chunk, float]]:
        collection = self._collection(workspace_id)
        if collection.count() == 0:
            return []
        result = collection.query(query_embeddings=[query_vector], n_results=top_k)
        return [
            (_chunk_from_result(text, metadata), distance)
            for text, metadata, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    def delete(self, workspace_id: str, document_id: str) -> None:
        self._collection(workspace_id).delete(where={"document_id": document_id})
