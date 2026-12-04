from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

DifficultyLevel = Literal["facile", "moyen", "difficile"]
QuestionType = Literal["qcm", "vrai_faux"]
MasteryStatus = Literal["a_revoir", "en_progression", "plutot_maitrisee", "non_evaluee"]


class DocumentSchema(BaseModel):
    id: int | None = None
    name: str
    local_path: str
    imported_at: datetime = Field(default_factory=datetime.utcnow)
    extraction_status: Literal["ok", "empty", "error"] = "ok"
    char_count: int = 0


class SectionSchema(BaseModel):
    id: int | None = None
    document_id: int
    title: str
    content: str
    order_index: int
    page_start: int | None = None
    page_end: int | None = None


class TopicSchema(BaseModel):
    id: int | None = None
    document_id: int
    section_id: int | None = None
    name: str = Field(min_length=2, max_length=120)


class GeneratedQuestion(BaseModel):
    statement: str = Field(min_length=5)
    question_type: QuestionType = "qcm"
    choices: list[str] = Field(min_length=2, max_length=6)
    correct_answer: str
    explanation: str = Field(min_length=5)
    topic_name: str = Field(min_length=2)
    source_excerpt: str | None = None
    difficulty: DifficultyLevel = "moyen"

    @model_validator(mode="after")
    def validate_answer_in_choices(self) -> "GeneratedQuestion":
        if self.correct_answer not in self.choices:
            raise ValueError(
                f"La bonne réponse '{self.correct_answer}' doit faire partie des choix proposés."
            )
        if len(set(self.choices)) != len(self.choices):
            raise ValueError("Les choix d'une question doivent être distincts.")
        return self


class GeneratedQuizPayload(BaseModel):
    questions: list[GeneratedQuestion] = Field(min_length=1)


class TopicStatsSchema(BaseModel):
    topic_id: int
    topic_name: str
    attempts_count: int
    correct_count: int
    success_rate: float
    last_activity: datetime | None = None
    status: MasteryStatus = "non_evaluee"


class KeyTerm(BaseModel):
    term: str = Field(min_length=2)
    definition: str = Field(min_length=4)


class StudySummaryPayload(BaseModel):
    title: str = Field(min_length=2)
    overview: str = Field(min_length=15)
    key_points: list[str] = Field(min_length=2, max_length=10)
    definitions: list[KeyTerm] = Field(default_factory=list)
    common_pitfalls: list[str] = Field(default_factory=list)


class RAGAnswerPayload(BaseModel):
    answer: str = Field(min_length=5)
    key_takeaway: str = Field(min_length=4)
    citations: list[str] = Field(default_factory=list)
    grounded: bool = True
