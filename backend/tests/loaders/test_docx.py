from pathlib import Path

import docx
import pytest

from app.core.interfaces.loader import LoaderError
from app.core.registry import get_loader
from app.loaders.docx import DocxLoader

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.docx"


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
