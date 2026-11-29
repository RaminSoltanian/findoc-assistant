from typing import Literal
from pydantic import BaseModel, Field

Topic = Literal["mortgage", "regulation", "banking", "out_of_scope"]
Confidence = Literal["high", "medium", "low"]

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)

class Chunk(BaseModel):
    source_doc: str
    page: int
    content: str
    score: float

class Citation(BaseModel):
    source_doc: str
    page: int

class ModelAnswer(BaseModel):
    """What the AI model must return."""
    answer: str
    confidence: Confidence
    topic: Topic
    source_ids: list[str] = Field(description='IDs like "S1" of the sources the answer used')

class Answer(BaseModel):
    """What the API returns."""
    answer: str
    confidence: Confidence
    topic: Topic
    citations: list[Citation]