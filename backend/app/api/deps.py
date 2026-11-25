import sqlite3
from collections.abc import Iterator
from functools import lru_cache

from app.chunkers.paragraph import ParagraphChunker
from app.core.config import Settings, resolve_data_dir
from app.embeddings.local import LocalEmbedder
from app.providers.gemini import GeminiProvider
from app.services.db import connect
from app.stores.chroma import ChromaVectorStore


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_chunker() -> ParagraphChunker:
    return ParagraphChunker()


@lru_cache
def get_embedder() -> LocalEmbedder:
    return LocalEmbedder(get_settings().embeddings_model)


@lru_cache
def get_vector_store() -> ChromaVectorStore:
    return ChromaVectorStore(resolve_data_dir(get_settings().data_dir) / "chroma")


@lru_cache
def get_llm_provider() -> GeminiProvider:
    settings = get_settings()
    return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)


def get_db_connection() -> Iterator[sqlite3.Connection]:
    """A fresh connection per request, never a shared singleton.

    A single sqlite3.Connection is not safe for interleaved writes from
    concurrent requests (two overlapping execute()/commit() pairs on the
    same connection can corrupt transaction boundaries), so each request
    gets its own short-lived connection instead of reusing one cached
    across the whole process.
    """
    conn = connect(resolve_data_dir(get_settings().data_dir) / "app.db")
    try:
        yield conn
    finally:
        conn.close()
