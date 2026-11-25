from pathlib import Path

import docx
from docx.document import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.core.interfaces.loader import Loader, LoaderError
from app.schemas.ingestion import Page

_CELL_SEPARATOR = " | "


def _iter_blocks(document: Document):
    """Paragraphs and tables in document order.

    `document.paragraphs` alone skips tables, which silently dropped their
    content (incidence 3 of docs/apertura.md).
    """
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(child, document)
        elif tag == "tbl":
            yield Table(child, document)


def _row_text(row) -> str:
    cells: list[str] = []
    for cell in row.cells:
        text = " ".join(cell.text.split())
        # python-docx returns a merged cell once per spanned column.
        if text and (not cells or cells[-1] != text):
            cells.append(text)
    return _CELL_SEPARATOR.join(cells)


def _table_text(table: Table) -> str:
    return "\n".join(line for line in (_row_text(row) for row in table.rows) if line)


def _is_heading(paragraph: Paragraph) -> bool:
    style_name = paragraph.style.name if paragraph.style else ""
    return style_name == "Title" or style_name.startswith("Heading")


class DocxLoader(Loader):
    def load(self, file: Path) -> list[Page]:
        try:
            document = docx.Document(file)
        except Exception as exc:
            raise LoaderError(f"Could not open DOCX '{file.name}': {exc}") from exc

        pages: list[Page] = []
        section: str | None = None
        buffer: list[str] = []

        def flush() -> None:
            text = "\n\n".join(buffer).strip()
            if text:
                pages.append(Page(text=text, file_name=file.name, page_number=None, section=section))
            buffer.clear()

        for block in _iter_blocks(document):
            if isinstance(block, Table):
                text = _table_text(block)
                if text:
                    buffer.append(text)
                continue
            text = block.text.strip()
            if _is_heading(block):
                flush()
                section = text or None
                continue
            if text:
                buffer.append(text)
        flush()

        if not pages:
            raise LoaderError(f"No extractable text found in DOCX '{file.name}'")
        return pages
