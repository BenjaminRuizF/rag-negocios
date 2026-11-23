import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass
class WorkspaceRecord:
    id: str
    nombre: str
    ruta_configuracion: str


def sync_workspace(conn: sqlite3.Connection, workspace_id: str, config_path: Path) -> None:
    """Registra o actualiza el workspace a partir de su config.yaml ya localizado.

    No hay un campo de nombre comercial separado del id en config.yaml
    todavia, asi que nombre == workspace_id hasta que el SDD lo añada.
    """
    conn.execute(
        """
        INSERT INTO workspaces (id, nombre, ruta_configuracion) VALUES (?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nombre = excluded.nombre,
            ruta_configuracion = excluded.ruta_configuracion
        """,
        (workspace_id, workspace_id, str(config_path)),
    )
    conn.commit()


def get_workspace(conn: sqlite3.Connection, workspace_id: str) -> WorkspaceRecord | None:
    row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
    if row is None:
        return None
    return WorkspaceRecord(id=row["id"], nombre=row["nombre"], ruta_configuracion=row["ruta_configuracion"])
