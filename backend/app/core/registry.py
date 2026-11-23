from pathlib import Path

from app.core.interfaces.loader import Loader

_LOADERS: dict[str, type[Loader]] = {}


def register_loader(extension: str, loader_cls: type[Loader]) -> None:
    _LOADERS[extension.lower()] = loader_cls


def get_loader(file: Path) -> Loader:
    extension = file.suffix.lower()
    try:
        loader_cls = _LOADERS[extension]
    except KeyError as exc:
        raise ValueError(f"No loader registered for extension '{extension}'") from exc
    return loader_cls()


from app.loaders.docx import DocxLoader  # noqa: E402
from app.loaders.pdf import PdfLoader  # noqa: E402
from app.loaders.text import MarkdownLoader, TextLoader  # noqa: E402

register_loader(".pdf", PdfLoader)
register_loader(".docx", DocxLoader)
register_loader(".txt", TextLoader)
register_loader(".md", MarkdownLoader)
