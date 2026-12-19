from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Login(Strict):
    username: str = Field(min_length=1,max_length=100)
    password: str = Field(min_length=1,max_length=256)
class Question(Strict):
    question: str = Field(min_length=1,max_length=1000)
class Citation(Strict):
    chunk_id: str = Field(min_length=1,max_length=100)
    quote: str = Field(min_length=1,max_length=240)
class Claim(Strict):
    text: str = Field(min_length=1,max_length=300)
    citations: list[Citation] = Field(min_length=1,max_length=5)
class ModelResult(Strict):
    status: Literal["answered","abstained"]
    claims: list[Claim] = Field(max_length=6)
