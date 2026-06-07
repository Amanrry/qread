from __future__ import annotations

import json
from pathlib import Path

from app.analyzer.models import AnalysisResult, SymbolManifest
from app.analyzer.parser import parse_files
from app.analyzer.repo_map import (
    build_core_signatures,
    build_dependency_graph,
    build_directory_tree_only,
    build_full_repo_map,
)
from app.analyzer.scanner import scan_files


def analyze_repository(repo_root: Path, cache_dir: Path) -> AnalysisResult:
    cache_dir.mkdir(parents=True, exist_ok=True)
    manifest = scan_files(repo_root)
    symbols = parse_files(repo_root, manifest)
    dependency_graph = build_dependency_graph(symbols)
    directory_tree = build_directory_tree_only(symbols)
    core_signatures = build_core_signatures(symbols, threshold=3)

    _write_json(cache_dir / "manifest.json", manifest.model_dump())
    _write_json(cache_dir / "symbols.json", symbols.model_dump())
    _write_json(cache_dir / "dependency_graph.json", dependency_graph)
    _write_json(cache_dir / "directory_tree.json", directory_tree.model_dump())
    _write_json(cache_dir / "core_signatures.json", core_signatures.model_dump())
    (cache_dir / "repo-map.txt").write_text(build_full_repo_map(symbols), encoding="utf-8")

    return AnalysisResult(
        manifest=manifest,
        symbols=symbols,
        dependency_graph=dependency_graph,
        directory_tree=directory_tree,
        core_signatures=core_signatures,
    )


def load_symbols(cache_dir: Path) -> SymbolManifest:
    symbols_path = cache_dir / "symbols.json"
    with symbols_path.open("r", encoding="utf-8") as file:
        return SymbolManifest.model_validate(json.load(file))


def _write_json(path: Path, data) -> None:
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
