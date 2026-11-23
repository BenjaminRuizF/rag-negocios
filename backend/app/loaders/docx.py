from pathlib import Path

import docx

from app.core.interfaces.loader import Loader, LoaderError
from app.schemas.ingestion import Page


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

        for paragraph in document.paragraphs:
            style_name = paragraph.style.name if paragraph.style else ""
            is_heading = style_name == "Title" or style_name.startswith("Heading")
            text = paragraph.text.strip()
            if is_heading:
                flush()
                section = text or None
                continue
            if text:
                buffer.append(text)
        flush()

        if not pages:
            raise LoaderError(f"No extractable text found in DOCX '{file.name}'")
        return pages
