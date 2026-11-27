"""Access control for the API (SDD 13): a key per workspace for the
business and an administration key for the platform.

The workspace comes from the URL and is validated in the backend; the key
must belong to that workspace. A valid key of another workspace is
rejected exactly like an invalid one.
"""

import sqlite3

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.deps import get_db_connection, get_settings
from app.core.config import Settings, WorkspaceNotFoundError, workspace_config_path
from app.services.access_keys import verify_admin_key, verify_workspace_key

_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=401,
    detail="Clave de acceso no valida",
    headers={"WWW-Authenticate": "Bearer"},
)


def require_workspace_access(
    workspace_id: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    conn: sqlite3.Connection = Depends(get_db_connection),
) -> str:
    """Returns the workspace id once its key has been checked.

    Existence is checked first (404, as before: the workspace list is
    public anyway); then the key (401, same response whatever the reason).
    Only the path is checked here, never the YAML parsed: no work on the
    workspace's content happens before authentication.
    """
    try:
        workspace_config_path(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc
    if credentials is None or not verify_workspace_key(conn, workspace_id, credentials.credentials):
        raise _UNAUTHORIZED
    return workspace_id


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.admin_api_key:
        raise HTTPException(status_code=403, detail="Administracion no configurada (ADMIN_API_KEY)")
    if credentials is None or not verify_admin_key(settings.admin_api_key, credentials.credentials):
        raise _UNAUTHORIZED
