from abc import ABC, abstractmethod
from pathlib import Path

from app.schemas.ingestion import Page


class LoaderError(Exception):
    """Raised when a document's text cannot be extracted at all."""


class Loader(ABC):
    @abstractmethod
    def load(self, file: Path) -> list[Page]:
        """Extract text and metadata from a document.

        Must raise LoaderError if no text can be extracted; must never
        silently return an empty list.
        """
