from pathlib import Path

from app.core.interfaces.loader import Loader, LoaderError
from app.schemas.ingestion import Page


class TextLoader(Loader):
    def load(self, file: Path) -> list[Page]:
        try:
            content = file.read_text(encoding="utf-8")
        except Exception as exc:
            raise LoaderError(f"Could not read TXT '{file.name}': {exc}") from exc

        text = content.strip()
        if not text:
            raise LoaderError(f"No extractable text found in TXT '{file.name}'")
        return [Page(text=text, file_name=file.name, page_number=None, section=None)]


class MarkdownLoader(Loader):
    """Treats Markdown as plain text segmented only by headings.

    Anything else in the file (HTML comments, tables, emphasis markup)
    is kept verbatim in the page text: document content is data, never
    interpreted or stripped here.
    """

    def load(self, file: Path) -> list[Page]:
        try:
            content = file.read_text(encoding="utf-8")
        except Exception as exc:
            raise LoaderError(f"Could not read Markdown '{file.name}': {exc}") from exc

        pages: list[Page] = []
        section: str | None = None
        buffer: list[str] = []

        def flush() -> None:
            text = "\n".join(buffer).strip()
            if text:
                pages.append(Page(text=text, file_name=file.name, page_number=None, section=section))
            buffer.clear()

        for line in content.splitlines():
            if line.strip().startswith("#"):
                flush()
                section = line.strip().lstrip("#").strip() or None
                continue
            buffer.append(line)
        flush()

        if not pages:
            raise LoaderError(f"No extractable text found in Markdown '{file.name}'")
        return pages
