from pathlib import Path

import pypdf

from app.core.interfaces.loader import Loader, LoaderError
from app.schemas.ingestion import Page


class PdfLoader(Loader):
    def load(self, file: Path) -> list[Page]:
        try:
            reader = pypdf.PdfReader(file)
        except Exception as exc:
            raise LoaderError(f"Could not open PDF '{file.name}': {exc}") from exc

        if len(reader.pages) == 0:
            raise LoaderError(f"PDF '{file.name}' has no pages")

        pages: list[Page] = []
        for index, pdf_page in enumerate(reader.pages, start=1):
            text = (pdf_page.extract_text() or "").strip()
            if text:
                pages.append(Page(text=text, file_name=file.name, page_number=index))

        if not pages:
            raise LoaderError(f"No extractable text found in PDF '{file.name}'")

        return pages
