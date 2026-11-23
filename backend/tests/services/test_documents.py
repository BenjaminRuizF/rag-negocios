from app.services.db import connect
from app.services.documents import DocumentRecord, delete_document, get_document, list_documents, upsert_document


def _record(id_="doc-1", workspace_id="gimnasio-demo", estado="INDEXED"):
    return DocumentRecord(
        id=id_,
        workspace_id=workspace_id,
        nombre="tarifas.pdf",
        hash="abc123",
        paginas=2,
        estado=estado,
        fecha="2026-11-23T00:00:00+00:00",
    )


def test_upsert_and_get_document():
    conn = connect(":memory:")
    upsert_document(conn, _record())

    record = get_document(conn, "gimnasio-demo", "doc-1")

    assert record is not None
    assert record.estado == "INDEXED"
    assert record.hash == "abc123"


def test_get_document_returns_none_when_missing():
    conn = connect(":memory:")

    assert get_document(conn, "gimnasio-demo", "no-existe") is None


def test_upsert_document_updates_existing_record():
    conn = connect(":memory:")
    upsert_document(conn, _record(estado="PENDING"))

    upsert_document(conn, _record(estado="INDEXED"))

    records = list_documents(conn, "gimnasio-demo")
    assert len(records) == 1
    assert records[0].estado == "INDEXED"


def test_list_documents_filters_by_workspace():
    conn = connect(":memory:")
    upsert_document(conn, _record(id_="tarifas", workspace_id="gimnasio-demo"))
    upsert_document(conn, _record(id_="tarifas", workspace_id="academia-demo"))

    gimnasio_docs = list_documents(conn, "gimnasio-demo")

    assert [d.workspace_id for d in gimnasio_docs] == ["gimnasio-demo"]


def test_delete_document_removes_only_that_record():
    conn = connect(":memory:")
    upsert_document(conn, _record(id_="a"))
    upsert_document(conn, _record(id_="b"))

    delete_document(conn, "gimnasio-demo", "a")

    remaining = {d.id for d in list_documents(conn, "gimnasio-demo")}
    assert remaining == {"b"}


def test_document_error_state_stores_detalle_error():
    conn = connect(":memory:")
    record = _record(estado="ERROR")
    record.detalle_error = "No se pudo extraer texto"
    upsert_document(conn, record)

    fetched = get_document(conn, "gimnasio-demo", "doc-1")

    assert fetched.detalle_error == "No se pudo extraer texto"
