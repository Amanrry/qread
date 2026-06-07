from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.analyzer.service import analyze_repository
from app.agents.tools import create_repo_map_tools


@pytest.mark.asyncio
async def test_analyzer_writes_agent_cache_and_tools_read_it(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    cache_dir = tmp_path / "cache"
    package_dir = repo_root / "src" / "sample"
    package_dir.mkdir(parents=True)
    (package_dir / "__init__.py").write_text("from .core import Application\n", encoding="utf-8")
    (package_dir / "core.py").write_text(
        '''
"""Sample package."""

class Application:
    """Main app."""
    def run(self) -> None:
        pass

def create_app() -> Application:
    return Application()
'''.strip(),
        encoding="utf-8",
    )
    (repo_root / "src" / "main.py").write_text(
        "from sample.core import create_app\n\napp = create_app()\n",
        encoding="utf-8",
    )

    result = analyze_repository(repo_root, cache_dir)

    assert result.manifest.totalFiles == 3
    assert (cache_dir / "manifest.json").is_file()
    assert (cache_dir / "symbols.json").is_file()
    assert (cache_dir / "dependency_graph.json").is_file()
    assert (cache_dir / "repo-map.txt").is_file()

    symbols = json.loads((cache_dir / "symbols.json").read_text(encoding="utf-8"))
    assert any(symbol["file"] == "src/sample/core.py" for symbol in symbols["symbols"])

    directory_tree, core_signatures, module_details = create_repo_map_tools(cache_dir)

    tree_result = await directory_tree.call({}, None)
    assert "src/" in tree_result.content

    core_result = await core_signatures.call({"threshold": 0}, None)
    assert "create_app" in core_result.content

    module_result = await module_details.call({"modulePath": "src/sample/"}, None)
    assert "core.py" in module_result.content
