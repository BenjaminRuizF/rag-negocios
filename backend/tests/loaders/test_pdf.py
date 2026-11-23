from pathlib import Path

import pypdf
import pytest

from app.core.interfaces.loader import LoaderError
from app.core.registry import get_loader
from app.loaders.pdf import PdfLoader

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.pdf"


def test_load_returns_text_and_page_metadata():
    pages = PdfLoader().load(FIXTURE)

    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "prueba" in pages[0].text.lower()
    assert pages[1].page_number == 2
    assert pages[0].file_name == "sample.pdf"


def test_registry_resolves_pdf_extension():
    loader = get_loader(FIXTURE)

    assert isinstance(loader, PdfLoader)


def test_load_raises_on_empty_or_unextractable_pdf(tmp_path):
    empty_pdf = tmp_path / "blank.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with open(empty_pdf, "wb") as f:
        writer.write(f)

    with pytest.raises(LoaderError):
        PdfLoader().load(empty_pdf)
