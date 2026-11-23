from pydantic import BaseModel


class Claim(BaseModel):
    texto: str
    fuentes: list[str]


class StructuredAnswer(BaseModel):
    respuesta: str
    afirmaciones: list[Claim]
