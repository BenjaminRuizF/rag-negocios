import sqlite3
from dataclasses import dataclass
from typing import Literal

EstadoDocumento = Literal["PENDING", "PROCESSING", "INDEXED", "ERROR"]


@dataclass
class DocumentRecord:
    id: str
    workspace_id: str
    nombre: str
    hash: str
    paginas: int | None
    estado: EstadoDocumento
    fecha: str
    detalle_error: str | None = None


def _row_to_record(row: sqlite3.Row) -> DocumentRecord:
    return DocumentRecord(
        id=row["id"],
        workspace_id=row["workspace_id"],
        nombre=row["nombre"],
        hash=row["hash"],
        paginas=row["paginas"],
        estado=row["estado"],
        fecha=row["fecha"],
        detalle_error=row["detalle_error"],
    )


def get_document(conn: sqlite3.Connection, workspace_id: str, document_id: str) -> DocumentRecord | None:
    row = conn.execute(
        "SELECT * FROM documentos WHERE workspace_id = ? AND id = ?",
        (workspace_id, document_id),
    ).fetchone()
    return _row_to_record(row) if row is not None else None


def upsert_document(conn: sqlite3.Connection, record: DocumentRecord) -> None:
    conn.execute(
        """
        INSERT INTO documentos (id, workspace_id, nombre, hash, paginas, estado, fecha, detalle_error)
        VALUES (:id, :workspace_id, :nombre, :hash, :paginas, :estado, :fecha, :detalle_error)
        ON CONFLICT(workspace_id, id) DO UPDATE SET
            nombre = excluded.nombre,
            hash = excluded.hash,
            paginas = excluded.paginas,
            estado = excluded.estado,
            fecha = excluded.fecha,
            detalle_error = excluded.detalle_error
        """,
        record.__dict__,
    )
    conn.commit()


def list_documents(conn: sqlite3.Connection, workspace_id: str) -> list[DocumentRecord]:
    rows = conn.execute(
        "SELECT * FROM documentos WHERE workspace_id = ? ORDER BY nombre",
        (workspace_id,),
    ).fetchall()
    return [_row_to_record(row) for row in rows]


def delete_document(conn: sqlite3.Connection, workspace_id: str, document_id: str) -> None:
    conn.execute("DELETE FROM documentos WHERE workspace_id = ? AND id = ?", (workspace_id, document_id))
    conn.commit()
