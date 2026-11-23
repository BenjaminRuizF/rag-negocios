from abc import ABC, abstractmethod
from collections.abc import Iterator
from enum import Enum

from app.schemas.llm import GenerationOptions, LLMResponse, Message


class LLMErrorKind(str, Enum):
    AUTH = "auth"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    FORMAT = "format"


class LLMError(Exception):
    def __init__(self, kind: LLMErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, messages: list[Message], options: GenerationOptions) -> LLMResponse: ...

    @abstractmethod
    def stream(self, messages: list[Message], options: GenerationOptions) -> Iterator[str]: ...
