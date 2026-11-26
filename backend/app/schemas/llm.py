from typing import Literal

from pydantic import BaseModel


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class GenerationOptions(BaseModel):
    temperature: float | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float | None = None
    # Plain JSON Schema (e.g. a pydantic model's model_json_schema()), kept
    # provider-agnostic here; the adapter maps it to its SDK's own fields.
    response_json_schema: dict | None = None


class LLMResponse(BaseModel):
    text: str
    provider: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    finish_reason: str | None
    latency_ms: float
