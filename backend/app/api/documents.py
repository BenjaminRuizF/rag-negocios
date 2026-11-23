import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_db_connection
from app.core.config import WorkspaceNotFoundError, load_workspace_config
from app.services.documents import EstadoDocumento, list_documents

router = APIRouter()


class DocumentOut(BaseModel):
    id: str
    workspace_id: str
    nombre: str
    hash: str
    paginas: int | None
    estado: EstadoDocumento
    fecha: str
    detalle_error: str | None


@router.get("/workspaces/{workspace_id}/documents")
async def get_workspace_documents(
    workspace_id: str,
    conn: sqlite3.Connection = Depends(get_db_connection),
) -> list[DocumentOut]:
    try:
        load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    return [DocumentOut(**record.__dict__) for record in list_documents(conn, workspace_id)]
