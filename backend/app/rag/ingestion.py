from dataclasses import dataclass
from pathlib import Path

from app.core.interfaces.chunker import Chunker
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.loader import LoaderError
from app.core.interfaces.vectorstore import VectorStore
from app.core.registry import get_loader


def ingest_document(
    workspace_id: str,
    document_id: str,
    file: Path,
    chunker: Chunker,
    embedder: Embedder,
    vector_store: VectorStore,
) -> int:
    """Load, chunk, embed and index a single document. Returns the chunk count.

    Propagates ValueError (no loader registered for the extension) and
    LoaderError (text could not be extracted) as-is: deciding what to do
    with a failed document is the caller's responsibility.
    """
    loader = get_loader(file)
    pages = loader.load(file)
    chunks = chunker.split(pages)
    vectors = embedder.embed_documents([chunk.text for chunk in chunks])
    vector_store.add(workspace_id, document_id, chunks, vectors)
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
) -> list[FileIngestionResult]:
    """Ingest every file in docs_dir; a single file's failure never aborts the rest."""
    results: list[FileIngestionResult] = []
    for file in sorted(p for p in docs_dir.iterdir() if p.is_file()):
        try:
            count = ingest_document(workspace_id, file.stem, file, chunker, embedder, vector_store)
            results.append(FileIngestionResult(file.name, count, None))
        except (ValueError, LoaderError) as exc:
            results.append(FileIngestionResult(file.name, None, str(exc)))
    return results
