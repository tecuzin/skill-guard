from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["shell_exec", "network", "secrets", "filesystem_out_of_scope"]

CATEGORY_LABELS: dict[str, str] = {
    "shell_exec": "Exécution de shell",
    "network": "Accès réseau",
    "secrets": "Lecture de secrets",
    "filesystem_out_of_scope": "Système de fichiers hors périmètre",
}


class Behavior(BaseModel):
    category: Category
    description: str
    line: int | None = None
    evidence: str = ""
    score: float = Field(ge=0, le=10)
    sources: list[Literal["slm", "static"]]


class SkillInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=200_000)


class Analysis(BaseModel):
    behaviors: list[Behavior]
    max_score: float
    threshold: float
    verdict: Literal["allowed", "needs_review"]
    flagged: list[Behavior]
    slm_model: str | None
    slm_error: str | None = None
    duration_ms: int
