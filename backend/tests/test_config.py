from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import ConfigNotFoundError, load_config


def test_load_config_missing_file_has_clear_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigNotFoundError, match="qread.yaml not found"):
        load_config(tmp_path)


def test_load_config_reads_simple_yaml(tmp_path: Path) -> None:
    (tmp_path / "qread.yaml").write_text(
        """
language: zh
doc_language: zh
llm:
  provider: deepseek
  model: deepseek-chat
  api_key: sk-test
  base_url: https://api.deepseek.com/v1
concurrency:
  max_concurrent: 5
  max_retries: 3
""".strip(),
        encoding="utf-8",
    )

    config = load_config(tmp_path)

    assert config.language == "zh"
    assert config.doc_language == "zh"
    assert config.llm.provider == "deepseek"
    assert config.concurrency.max_concurrent == 5
    assert config.concurrency.max_retries == 3
