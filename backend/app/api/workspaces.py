import logging
import sqlite3

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ValidationError

from app.api.auth import require_admin
from app.api.deps import get_db_connection, get_settings
from app.core.config import (
    Settings,
    WorkspaceAlreadyExistsError,
    WorkspaceNotFoundError,
    create_workspace_config,
    list_workspace_ids,
    load_workspace_config,
)
from app.services.access_keys import set_workspace_key
from app.services.workspaces import sync_workspace

logger = logging.getLogger(__name__)

router = APIRouter()


class WorkspaceOut(BaseModel):
    id: str
    nombre: str


class WorkspaceCreate(BaseModel):
    id: str
    nombre: str


class WorkspaceCreated(WorkspaceOut):
    # The new workspace's access key, in plain text only in this response.
    clave: str


@router.post("/workspaces", status_code=201, dependencies=[Depends(require_admin)])
async def create_workspace(
    payload: WorkspaceCreate,
    conn: sqlite3.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> WorkspaceCreated:
    try:
        config_path = create_workspace_config(payload.id, payload.nombre, settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WorkspaceAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    sync_workspace(conn, payload.id, config_path, payload.nombre)
    clave = set_workspace_key(conn, payload.id)
    return WorkspaceCreated(id=payload.id, nombre=payload.nombre, clave=clave)


@router.get("/workspaces")
async def get_workspaces() -> list[WorkspaceOut]:
    """Workspaces with a valid config.yaml, sorted by id.

    An invalid or unreadable config, or one whose `workspace` key does not
    match its folder (the chat pipeline would reject every question), is
    skipped and logged by id only, never its content: one broken
    workspace must not empty the selector for every other business.
    """
    workspaces: list[WorkspaceOut] = []
    for workspace_id in list_workspace_ids():
        try:
            config = load_workspace_config(workspace_id)
        except (WorkspaceNotFoundError, ValidationError, yaml.YAMLError, UnicodeDecodeError, OSError):
            logger.warning("Skipping workspace with invalid config: %r", workspace_id)
            continue
        if config.workspace != workspace_id:
            logger.warning("Skipping workspace whose config.workspace does not match its folder: %r", workspace_id)
            continue
        workspaces.append(WorkspaceOut(id=workspace_id, nombre=config.nombre or workspace_id))
    return workspaces
