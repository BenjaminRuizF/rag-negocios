import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass
class WorkspaceRecord:
    id: str
    nombre: str
    ruta_configuracion: str


def sync_workspace(conn: sqlite3.Connection, workspace_id: str, config_path: Path, nombre: str | None = None) -> None:
    """Registra o actualiza el workspace a partir de su config.yaml ya localizado.

    `nombre` es el campo opcional `nombre` de config.yaml; si falta, se usa
    el id.
    """
    conn.execute(
        """
        INSERT INTO workspaces (id, nombre, ruta_configuracion) VALUES (?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nombre = excluded.nombre,
            ruta_configuracion = excluded.ruta_configuracion
        """,
        (workspace_id, nombre or workspace_id, str(config_path)),
    )
    conn.commit()


def get_workspace(conn: sqlite3.Connection, workspace_id: str) -> WorkspaceRecord | None:
    row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
    if row is None:
        return None
    return WorkspaceRecord(id=row["id"], nombre=row["nombre"], ruta_configuracion=row["ruta_configuracion"])
