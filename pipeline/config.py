import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass(frozen=True)
class Settings:
    # A behavior whose score is strictly greater than this triggers a human review.
    risk_threshold: float = field(default_factory=lambda: float(_env("RISK_THRESHOLD", "6")))
    ollama_url: str = field(default_factory=lambda: _env("OLLAMA_URL", "http://ollama:11434").rstrip("/"))
    slm_model: str = field(default_factory=lambda: _env("SLM_MODEL", "qwen2.5:3b"))
    slm_enabled: bool = field(default_factory=lambda: _env("SLM_ENABLED", "true").lower() == "true")
    slm_timeout: float = field(default_factory=lambda: float(_env("SLM_TIMEOUT", "300")))
    n8n_internal_url: str = field(default_factory=lambda: _env("N8N_INTERNAL_URL", "http://n8n:5678").rstrip("/"))
    n8n_webhook_path: str = field(default_factory=lambda: _env("N8N_WEBHOOK_PATH", "skill-gate"))
    launch_mode: str = field(default_factory=lambda: _env("LAUNCH_MODE", "execute"))
    launch_timeout: float = field(default_factory=lambda: float(_env("LAUNCH_TIMEOUT", "15")))
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", "/data")))
    skills_dir: Path = field(default_factory=lambda: Path(_env("SKILLS_DIR", "/app/skills")))


settings = Settings()
