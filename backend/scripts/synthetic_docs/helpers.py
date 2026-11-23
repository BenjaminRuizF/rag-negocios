"""Common PDF/DOCX builders for generating synthetic business documents.

Not part of the application core: this is test-data tooling (see the
documentos-sinteticos skill), so it does not follow the core/ ABC
interfaces.
"""

from pathlib import Path
from typing import Any

from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_PDF_STYLES = getSampleStyleSheet()


def _escape_xml(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def make_pdf(path: Path, title: str, header: str, footer: str, blocks: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        title=title,
    )

    def _draw_header_footer(canvas, _doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(2 * cm, A4[1] - 1.3 * cm, header)
        canvas.drawRightString(A4[0] - 2 * cm, 1.3 * cm, footer)
        canvas.restoreState()

    story: list[Any] = [Paragraph(_escape_xml(title), _PDF_STYLES["Title"]), Spacer(1, 0.5 * cm)]
    story.extend(_render_pdf_blocks(blocks))
    doc.build(story, onFirstPage=_draw_header_footer, onLaterPages=_draw_header_footer)


def _render_pdf_blocks(blocks: list[dict[str, Any]]) -> list[Any]:
    flow: list[Any] = []
    for block in blocks:
        kind = block["type"]
        if kind == "h1":
            flow.append(Paragraph(_escape_xml(block["text"]), _PDF_STYLES["Heading1"]))
        elif kind == "h2":
            flow.append(Paragraph(_escape_xml(block["text"]), _PDF_STYLES["Heading2"]))
        elif kind == "p":
            flow.append(Paragraph(_escape_xml(block["text"]), _PDF_STYLES["BodyText"]))
        elif kind == "bullets":
            items = [
                ListItem(Paragraph(_escape_xml(item), _PDF_STYLES["BodyText"]))
                for item in block["items"]
            ]
            flow.append(ListFlowable(items, bulletType="bullet"))
        elif kind == "table":
            table = Table(block["rows"], hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            flow.append(table)
        elif kind == "pagebreak":
            flow.append(PageBreak())
        else:
            raise ValueError(f"Unknown block type: {kind}")
        flow.append(Spacer(1, 0.3 * cm))
    return flow


def make_docx(path: Path, title: str, header: str, footer: str, blocks: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = header
    section.footer.paragraphs[0].text = footer

    doc.add_heading(title, level=0)

    for block in blocks:
        kind = block["type"]
        if kind == "h1":
            doc.add_heading(block["text"], level=1)
        elif kind == "h2":
            doc.add_heading(block["text"], level=2)
        elif kind == "p":
            doc.add_paragraph(block["text"])
        elif kind == "bullets":
            for item in block["items"]:
                doc.add_paragraph(item, style="List Bullet")
        elif kind == "table":
            rows = block["rows"]
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Light Grid Accent 1"
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    table.cell(r, c).text = str(cell)
        elif kind == "pagebreak":
            doc.add_page_break()
        else:
            raise ValueError(f"Unknown block type: {kind}")

    doc.save(str(path))
