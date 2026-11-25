import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.core.interfaces.chunker import Chunker
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.loader import LoaderError
from app.core.interfaces.vectorstore import VectorStore
from app.core.registry import get_loader
from app.services.documents import DocumentRecord, get_document, upsert_document


def _hash_file(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _error_detail(exc: Exception) -> str:
    """Expected per-file failures keep their message. Anything else is an
    infrastructure failure (Chroma, embedder) whose message may contain
    server paths or internals, and detalle_error is returned by
    GET /workspaces/{id}/documents: only the exception type is stored, and
    the caller -- which receives the exception -- can report the rest."""
    if isinstance(exc, (ValueError, LoaderError)):
        return str(exc)
    return f"Error interno durante la indexacion ({type(exc).__name__})"


def ingest_document(
    workspace_id: str,
    document_id: str,
    file: Path,
    chunker: Chunker,
    embedder: Embedder,
    vector_store: VectorStore,
    conn: sqlite3.Connection,
    force: bool = False,
) -> int:
    """Load, chunk, embed and index a single document. Returns the chunk count.

    Returns 0 without reprocessing when the file's content hash matches
    the last successfully indexed version (SDD 8.2: avoid reindexing an
    identical document), unless `force` is set -- needed when the
    chunking parameters change but the file does not. Tracks
    PENDING -> PROCESSING -> INDEXED/ERROR in the documentos table as it
    goes.

    Any exception raised while processing leaves the document in ERROR
    (never stuck in PROCESSING) and is then propagated as-is: deciding
    what to do with a failed document is the caller's responsibility.
    """
    content_hash = _hash_file(file)
    existing = get_document(conn, workspace_id, document_id)
    unchanged = existing is not None and existing.hash == content_hash and existing.estado == "INDEXED"
    if unchanged and not force:
        return 0

    now = datetime.now(timezone.utc).isoformat()
    upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "PENDING", now))
    upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "PROCESSING", now))

    try:
        loader = get_loader(file)
        pages = loader.load(file)
        chunks = chunker.split(pages)
        vectors = embedder.embed_documents([chunk.text for chunk in chunks])
        vector_store.add(workspace_id, document_id, chunks, vectors)
    except Exception as exc:
        upsert_document(
            conn,
            DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "ERROR", now, _error_detail(exc)),
        )
        raise

    upsert_document(
        conn,
        DocumentRecord(document_id, workspace_id, file.name, content_hash, len(pages), "INDEXED", now),
    )
    return len(chunks)


@dataclass
class FileIngestionResult:
    file_name: str
    chunks_indexed: int | None
    error: str | None


def ingest_workspace(
    workspace_id: str,
    docs_dir: Path,
    chunker: Chunker,
    embedder: Embedder,
    vector_store: VectorStore,
    conn: sqlite3.Connection,
    force: bool = False,
) -> list[FileIngestionResult]:
    """Ingest every file in docs_dir; a bad file never aborts the rest.

    Only per-file failures (unsupported extension, no extractable text)
    are collected as results. Any other exception is an infrastructure
    failure (Chroma, embedder) that would hit every remaining file too,
    so it aborts the run -- after ingest_document has already left that
    document in ERROR.

    `chunks_indexed == 0` with `error is None` means the file was
    skipped because it had not changed since the last successful
    indexing: a loader never returns an empty page list without raising
    LoaderError, so it can never mean "empty document".
    """
    results: list[FileIngestionResult] = []
    for file in sorted(p for p in docs_dir.iterdir() if p.is_file()):
        try:
            count = ingest_document(workspace_id, file.stem, file, chunker, embedder, vector_store, conn, force)
            results.append(FileIngestionResult(file.name, count, None))
        except (ValueError, LoaderError) as exc:
            results.append(FileIngestionResult(file.name, None, str(exc)))
    return results
