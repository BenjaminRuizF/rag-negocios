import asyncio
import hashlib
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.auth import require_workspace_access
from app.api.deps import get_chunker, get_db_connection, get_embedder, get_vector_store
from app.chunkers.paragraph import ParagraphChunker
from app.core.config import WorkspaceNotFoundError, load_workspace_config, workspace_docs_dir
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.loader import LoaderError
from app.rag.ingestion import ingest_document
from app.services.documents import (
    EstadoDocumento,
    delete_document,
    find_document_by_id_ignoring_case,
    find_indexed_document_by_hash,
    get_document,
    list_documents,
)
from app.stores.chroma import ChromaVectorStore

router = APIRouter()

_EXTENSIONES_ADMITIDAS = {".pdf", ".docx", ".txt", ".md"}

_TIPOS_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}


def _nombre_seguro(filename: str | None) -> str:
    """Strips any directory components (rejects path traversal) and
    checks the extension against the registered loaders."""
    name = Path(filename or "").name
    if not name or Path(name).suffix.lower() not in _EXTENSIONES_ADMITIDAS:
        raise ValueError("Formato de fichero no admitido")
    return name


def _conflict(codigo: str, mensaje: str) -> HTTPException:
    """409 for uploads that would duplicate or replace an existing document;
    `codigo` lets the client tell the cases apart ("duplicado" or
    "nombre_en_uso")."""
    return HTTPException(status_code=409, detail={"codigo": codigo, "mensaje": mensaje})


class DocumentOut(BaseModel):
    id: str
    workspace_id: str
    nombre: str
    hash: str
    paginas: int | None
    estado: EstadoDocumento
    fecha: str
    detalle_error: str | None


@router.get("/workspaces/{workspace_id}/documents", dependencies=[Depends(require_workspace_access)])
async def get_workspace_documents(
    workspace_id: str,
    conn: sqlite3.Connection = Depends(get_db_connection),
) -> list[DocumentOut]:
    try:
        load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    return [DocumentOut(**record.__dict__) for record in list_documents(conn, workspace_id)]


@router.get(
    "/workspaces/{workspace_id}/documents/{document_id}/contenido",
    dependencies=[Depends(require_workspace_access)],
)
async def get_document_content(
    workspace_id: str,
    document_id: str,
    conn: sqlite3.Connection = Depends(get_db_connection),
) -> FileResponse:
    try:
        load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    record = get_document(conn, workspace_id, document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    path = workspace_docs_dir(workspace_id) / record.nombre
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    media_type = _TIPOS_MIME.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=record.nombre, content_disposition_type="inline")


@router.post(
    "/workspaces/{workspace_id}/documents", status_code=201, dependencies=[Depends(require_workspace_access)]
)
async def upload_document(
    workspace_id: str,
    file: UploadFile = File(...),
    conn: sqlite3.Connection = Depends(get_db_connection),
    chunker: ParagraphChunker = Depends(get_chunker),
    embedder: Embedder = Depends(get_embedder),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> DocumentOut:
    try:
        load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    try:
        filename = _nombre_seguro(file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Same content already indexed in this business (under this or another
    # name, e.g. "x (1).pdf"): reject before touching disk, SQLite or Chroma.
    contents = await file.read()
    duplicate = find_indexed_document_by_hash(conn, workspace_id, hashlib.sha256(contents).hexdigest())
    if duplicate is not None:
        raise _conflict("duplicado", f"Este documento ya está indexado como «{duplicate.nombre}».")

    # The document id is the filename without extension (same convention as
    # ingest.py), so "hola.txt" would silently replace "hola.pdf" and orphan
    # its file. Same name with the same extension is a new version (reindex).
    # Compared ignoring case: "Hola.md" would overwrite "hola.md" on disk.
    document_id = Path(filename).stem
    same_id = find_document_by_id_ignoring_case(conn, workspace_id, document_id)
    if same_id is not None and same_id.nombre != filename:
        raise _conflict(
            "nombre_en_uso",
            f"Ya existe «{same_id.nombre}» con el mismo nombre. Bórralo o renombra el nuevo fichero antes de subirlo.",
        )

    try:
        docs_dir = workspace_docs_dir(workspace_id)
        docs_dir.mkdir(parents=True, exist_ok=True)
        destination = docs_dir / filename
        destination.write_bytes(contents)

        await asyncio.to_thread(
            ingest_document, workspace_id, document_id, destination, chunker, embedder, vector_store, conn
        )
    except (ValueError, LoaderError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record = get_document(conn, workspace_id, document_id)
    return DocumentOut(**record.__dict__)


@router.delete(
    "/workspaces/{workspace_id}/documents/{document_id}",
    status_code=204,
    dependencies=[Depends(require_workspace_access)],
)
async def remove_document(
    workspace_id: str,
    document_id: str,
    conn: sqlite3.Connection = Depends(get_db_connection),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> None:
    try:
        load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    record = get_document(conn, workspace_id, document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    vector_store.delete(workspace_id, document_id)
    delete_document(conn, workspace_id, document_id)
    (workspace_docs_dir(workspace_id) / record.nombre).unlink(missing_ok=True)
