from pathlib import Path

import pytest

from app.core.interfaces.loader import LoaderError
from app.core.registry import get_loader
from app.loaders.text import MarkdownLoader, TextLoader

TXT_FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.txt"
MD_FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.md"


def test_text_loader_returns_single_page():
    pages = TextLoader().load(TXT_FIXTURE)

    assert len(pages) == 1
    assert pages[0].page_number is None
    assert pages[0].section is None
    assert "acentos" in pages[0].text.lower()
    assert pages[0].file_name == "sample.txt"


def test_text_loader_registry_resolves_txt_extension():
    assert isinstance(get_loader(TXT_FIXTURE), TextLoader)


def test_text_loader_raises_on_empty_file(tmp_path):
    empty = tmp_path / "vacio.txt"
    empty.write_text("   \n", encoding="utf-8")

    with pytest.raises(LoaderError):
        TextLoader().load(empty)


def test_markdown_loader_segments_by_heading():
    pages = MarkdownLoader().load(MD_FIXTURE)

    assert len(pages) == 3
    assert pages[0].section is None
    assert "introductorio" in pages[0].text.lower()

    assert pages[1].section == "Primer apartado"
    assert "acentos" in pages[1].text.lower()

    assert pages[2].section == "Subapartado"
    assert "anidado" in pages[2].text.lower()


def test_markdown_loader_preserves_html_comment_verbatim():
    pages = MarkdownLoader().load(MD_FIXTURE)

    assert any("<!-- comentario oculto" in page.text for page in pages)


def test_markdown_loader_registry_resolves_md_extension():
    assert isinstance(get_loader(MD_FIXTURE), MarkdownLoader)


def test_markdown_loader_raises_on_empty_file(tmp_path):
    empty = tmp_path / "vacio.md"
    empty.write_text("# Solo un titulo\n\n", encoding="utf-8")

    with pytest.raises(LoaderError):
        MarkdownLoader().load(empty)
