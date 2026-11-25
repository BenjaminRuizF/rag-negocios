import logging

import yaml
from fastapi import APIRouter
from pydantic import BaseModel, ValidationError

from app.core.config import WorkspaceNotFoundError, list_workspace_ids, load_workspace_config

logger = logging.getLogger(__name__)

router = APIRouter()


class WorkspaceOut(BaseModel):
    id: str
    nombre: str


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
