from pathlib import Path

import docx
import pytest

from app.core.interfaces.loader import LoaderError
from app.core.registry import get_loader
from app.loaders.docx import DocxLoader

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.docx"
TABLE_FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample_tabla.docx"


def test_tables_are_extracted_in_document_order():
    pages = DocxLoader().load(TABLE_FIXTURE)
    precios = next(p for p in pages if p.section == "Precios")

    assert precios.text == (
        "Texto antes de la tabla.\n\n"
        "Concepto | Precio\nMatrícula | 30 €\nNota combinada en dos columnas\n\n"
        "Texto después de la tabla."
    )


def test_section_made_only_of_a_table_is_not_lost():
    pages = DocxLoader().load(TABLE_FIXTURE)
    descuentos = next(p for p in pages if p.section == "Descuentos")

    assert descuentos.text == "Descuento | Condición\nEstudiantes | 10 % sobre la sesión suelta"
    assert descuentos.file_name == "sample_tabla.docx"
    assert descuentos.page_number is None


def test_merged_cells_and_empty_rows_are_not_duplicated():
    pages = DocxLoader().load(TABLE_FIXTURE)
    text = "\n".join(p.text for p in pages)

    assert text.count("Nota combinada en dos columnas") == 1
    assert "\n\n\n" not in text


def test_load_returns_text_and_section_metadata():
    pages = DocxLoader().load(FIXTURE)

    assert len(pages) == 2
    assert pages[0].section == "Documento de prueba"
    assert "introductorio" in pages[0].text.lower()
    assert pages[0].page_number is None
    assert pages[0].file_name == "sample.docx"

    assert pages[1].section == "Primer apartado"
    assert "acentos" in pages[1].text.lower()


def test_text_before_first_heading_has_no_section(tmp_path):
    file = tmp_path / "sin_titulo.docx"
    document = docx.Document()
    document.add_paragraph("Texto sin ningun encabezado delante.")
    document.save(file)

    pages = DocxLoader().load(file)

    assert len(pages) == 1
    assert pages[0].section is None
    assert "sin ningun encabezado" in pages[0].text.lower()


def test_registry_resolves_docx_extension():
    assert isinstance(get_loader(FIXTURE), DocxLoader)


def test_load_raises_on_empty_docx(tmp_path):
    empty = tmp_path / "vacio.docx"
    docx.Document().save(empty)

    with pytest.raises(LoaderError):
        DocxLoader().load(empty)
