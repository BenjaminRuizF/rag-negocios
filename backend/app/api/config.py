from fastapi import APIRouter, HTTPException

from app.core.config import WorkspaceConfig, WorkspaceNotFoundError, load_workspace_config

router = APIRouter()


@router.get("/workspaces/{workspace_id}/config")
async def get_workspace_config(workspace_id: str) -> WorkspaceConfig:
    try:
        return load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc
