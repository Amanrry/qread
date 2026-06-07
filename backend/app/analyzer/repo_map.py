from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app.analyzer.models import CoreSignaturesOutput, DirectoryTreeOutput, ModuleDetailsOutput, SymbolInfo, SymbolManifest

TREE_INDENT = "|   "
MAX_SIGNATURE_LENGTH = 80


@dataclass
class TreeNode:
    name: str
    type: str
    path: str | None = None
    children: dict[str, "TreeNode"] = field(default_factory=dict)


def count_references(symbols: SymbolManifest) -> dict[str, int]:
    reference_map = {symbol.file: 0 for symbol in symbols.symbols}
    file_index: dict[str, str] = {}
    for symbol in symbols.symbols:
        filename = symbol.file.replace("\\", "/").split("/")[-1]
        stem = re.sub(r"\.[^.]+$", "", filename)
        file_index[stem] = symbol.file

    for symbol in symbols.symbols:
        for import_statement in symbol.imports:
            import_path = extract_import_path(import_statement)
            if not import_path or not import_path.startswith("."):
                continue
            import_name = import_path.rstrip("/").split("/")[-1]
            target = file_index.get(import_name)
            if target:
                reference_map[target] += 1
    return reference_map


def extract_import_path(import_statement: str) -> str | None:
    patterns = [
        r"from\s+['\"]([^'\"]+)['\"]",
        r"import\s+['\"]([^'\"]+)['\"]",
        r"require\(['\"]([^'\"]+)['\"]\)",
    ]
    for pattern in patterns:
        match = re.search(pattern, import_statement)
        if match:
            return match.group(1)
    return None


def build_directory_tree_only(symbols: SymbolManifest) -> DirectoryTreeOutput:
    directories: set[str] = set()
    for symbol in symbols.symbols:
        parts = symbol.file.replace("\\", "/").split("/")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))

    tree = build_directory_tree(symbols.symbols)
    lines = ["Project Structure", ""]
    _format_tree_only(list(tree.children.values()), lines, "")
    return DirectoryTreeOutput(content="\n".join(lines), directories=sorted(directories))


def build_core_signatures(symbols: SymbolManifest, threshold: int = 5, reference_map: dict[str, int] | None = None) -> CoreSignaturesOutput:
    ref_map = reference_map or count_references(symbols)
    core_symbols = [symbol for symbol in symbols.symbols if ref_map.get(symbol.file, 0) >= threshold]
    core_symbols.sort(key=lambda symbol: ref_map.get(symbol.file, 0), reverse=True)

    lines = [f"Core Files Signatures (Ref >= {threshold})", ""]
    for symbol in core_symbols:
        ref_count = ref_map.get(symbol.file, 0)
        lines.append(f"+ {symbol.file} [Ref: {ref_count}]")
        for export in symbol.exports:
            lines.append(f"  [Export] {trim_signature(export)}")
        if symbol.exports:
            lines.append("")

    return CoreSignaturesOutput(content="\n".join(lines), files=[symbol.file for symbol in core_symbols], threshold=threshold)


def build_module_details(symbols: SymbolManifest, module_path: str, reference_map: dict[str, int] | None = None) -> ModuleDetailsOutput:
    normalized = module_path.replace("\\", "/").rstrip("/")
    if normalized:
        normalized += "/"
    module_symbols = [
        symbol
        for symbol in symbols.symbols
        if symbol.file.replace("\\", "/").startswith(normalized) or symbol.file.replace("\\", "/") == normalized.rstrip("/")
    ]

    if not module_symbols:
        return ModuleDetailsOutput(content=f"Module not found: {module_path}", modulePath=module_path, fileCount=0, tokenCount=0)

    ref_map = reference_map or count_references(symbols)
    tree = build_directory_tree(module_symbols)
    content = format_repo_map(tree, module_symbols, ref_map)
    return ModuleDetailsOutput(
        content=content,
        modulePath=module_path,
        fileCount=len(module_symbols),
        tokenCount=len(content.splitlines()) * 10,
    )


def build_full_repo_map(symbols: SymbolManifest) -> str:
    return format_repo_map(build_directory_tree(symbols.symbols), symbols.symbols, count_references(symbols))


def build_dependency_graph(symbols: SymbolManifest) -> dict[str, list[str]]:
    graph: dict[str, list[str]] = {}
    for symbol in symbols.symbols:
        imports = [path for statement in symbol.imports if (path := extract_import_path(statement))]
        graph[symbol.file] = imports
    return graph


def symbols_to_json(symbols: SymbolManifest) -> str:
    return json.dumps(symbols.model_dump(), ensure_ascii=False, indent=2)


def build_directory_tree(files: list[SymbolInfo]) -> TreeNode:
    root = TreeNode(name="root", type="directory")
    for symbol in files:
        parts = symbol.file.replace("\\", "/").split("/")
        filename = parts[-1]
        current = root
        for directory in parts[:-1]:
            current = current.children.setdefault(directory, TreeNode(name=directory, type="directory"))
        current.children[filename] = TreeNode(name=filename, type="file", path=symbol.file)
    return root


def format_repo_map(tree: TreeNode, symbols: list[SymbolInfo], reference_map: dict[str, int]) -> str:
    lines = ["Project Tree & Symbols", ""]
    symbol_map = {symbol.file: symbol for symbol in symbols}
    _format_repo_tree(list(tree.children.values()), symbol_map, reference_map, lines, "")
    return "\n".join(lines)


def trim_signature(signature: str, max_length: int = MAX_SIGNATURE_LENGTH) -> str:
    return signature if len(signature) <= max_length else signature[: max_length - 3] + "..."


def _format_tree_only(nodes: list[TreeNode], lines: list[str], prefix: str) -> None:
    nodes = sorted(nodes, key=lambda node: (node.type != "directory", node.name))
    for index, node in enumerate(nodes):
        is_last = index == len(nodes) - 1
        marker = "`-- " if is_last else "|-- "
        child_prefix = "    " if is_last else TREE_INDENT
        suffix = "/" if node.type == "directory" else ""
        lines.append(f"{prefix}{marker}{node.name}{suffix}")
        if node.children:
            _format_tree_only(list(node.children.values()), lines, prefix + child_prefix)


def _format_repo_tree(
    nodes: list[TreeNode],
    symbol_map: dict[str, SymbolInfo],
    reference_map: dict[str, int],
    lines: list[str],
    prefix: str,
) -> None:
    nodes = sorted(nodes, key=lambda node: (node.type != "directory", node.name))
    for index, node in enumerate(nodes):
        is_last = index == len(nodes) - 1
        marker = "`-- " if is_last else "|-- "
        child_prefix = "    " if is_last else TREE_INDENT
        if node.type == "directory":
            lines.append(f"{prefix}{marker}{node.name}/")
            _format_repo_tree(list(node.children.values()), symbol_map, reference_map, lines, prefix + child_prefix)
            continue

        symbol = symbol_map.get(node.path or "")
        if symbol is None:
            continue
        ref = reference_map.get(symbol.file, 0)
        ref_label = f" [Ref: {ref}]" if ref > 0 else ""
        lines.append(f"{prefix}{marker}{node.name}{ref_label}")
        detail_prefix = prefix + child_prefix
        if symbol.docstrings:
            lines.append(f"{detail_prefix}/** {symbol.docstrings[0].strip()} */")
        for export in symbol.exports:
            lines.append(f"{detail_prefix}[Export] {trim_signature(export)}")
        for function in symbol.functions:
            lines.append(f"{detail_prefix}{trim_signature(function.signature)}")
        if symbol.exports or symbol.functions or symbol.docstrings:
            lines.append(detail_prefix.rstrip())
