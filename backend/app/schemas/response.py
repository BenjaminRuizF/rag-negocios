from pydantic import BaseModel


class Claim(BaseModel):
    texto: str
    fuentes: list[str]


class StructuredAnswer(BaseModel):
    respuesta: str
    afirmaciones: list[Claim]
    # The model's own sufficiency check (SDD 8.4): true when the retrieved
    # fragments do not contain what was asked. Optional so answers without
    # the field stay valid.
    sin_informacion: bool = False
