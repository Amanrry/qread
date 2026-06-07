from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    provider: str
    model: str
    api_key: str
    base_url: str


class ConcurrencyConfig(BaseModel):
    max_concurrent: int = Field(default=5, ge=1)
    max_retries: int = Field(default=3, ge=0)


class QreadConfig(BaseModel):
    language: str = "zh"
    doc_language: str = "zh"
    llm: LLMConfig
    concurrency: ConcurrencyConfig = Field(default_factory=ConcurrencyConfig)


class ConfigNotFoundError(FileNotFoundError):
    pass


def find_config_file(root: Path) -> Path:
    candidates = [
        root / "qread.yaml",
        root / "qread" / "qread.yaml",
        root / "qread" / "backend" / "qread.yaml",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    searched = ", ".join(str(path) for path in candidates)
    raise ConfigNotFoundError(f"qread.yaml not found. Searched: {searched}")


def load_config(root: Path) -> QreadConfig:
    config_path = find_config_file(root)
    with config_path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}
    return QreadConfig.model_validate(raw)
