from __future__ import annotations

import ast
import re
from pathlib import Path

from app.analyzer.models import FileManifest, FunctionInfo, SymbolInfo, SymbolManifest


IMPORT_RE = re.compile(r"^\s*(?:import\s+.+?from\s+['\"][^'\"]+['\"]|import\s+['\"][^'\"]+['\"]|const\s+.+?=\s+require\(['\"][^'\"]+['\"]\))", re.MULTILINE)
EXPORT_RE = re.compile(r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:function|class|interface|type|const|let|var|enum)\s+[^{;\n]+", re.MULTILINE)
FUNCTION_RE = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)", re.MULTILINE)
CLASS_RE = re.compile(r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)[^{\n]*", re.MULTILINE)
INTERFACE_RE = re.compile(r"^\s*(?:export\s+)?interface\s+([A-Za-z_$][\w$]*)[^{\n]*", re.MULTILINE)
TYPE_RE = re.compile(r"^\s*(?:export\s+)?type\s+([A-Za-z_$][\w$]*)\s*=", re.MULTILINE)

GO_IMPORT_RE = re.compile(r"^\s*import\s+(?:\([^)]+\)|\"[^\"]+\")", re.MULTILINE | re.DOTALL)
GO_FUNC_RE = re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\([^)]*\)[^{\n]*", re.MULTILINE)
GO_TYPE_RE = re.compile(r"^\s*type\s+([A-Za-z_]\w*)\s+(?:struct|interface)\s*", re.MULTILINE)

RUST_IMPORT_RE = re.compile(r"^\s*use\s+[^;]+;", re.MULTILINE)
RUST_ITEM_RE = re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z_]\w*)[^{;\n]*", re.MULTILINE)

JAVA_IMPORT_RE = re.compile(r"^\s*import\s+[^;]+;", re.MULTILINE)
JAVA_ITEM_RE = re.compile(r"^\s*(?:public|private|protected|static|final|abstract|\s)+\s*(?:class|interface|enum|[\w<>\[\]]+\s+)([A-Za-z_]\w*)\s*\([^)]*\)?[^{;\n]*", re.MULTILINE)


def parse_files(repo_root: Path, manifest: FileManifest) -> SymbolManifest:
    symbols: list[SymbolInfo] = []
    loaded: set[str] = set()

    for file in manifest.files:
        path = repo_root / file.path
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            symbol = parse_source(file.path, file.language, source)
        except Exception:
            continue
        symbols.append(symbol)
        loaded.add(file.language)

    return SymbolManifest(symbols=symbols, loadedParsers=sorted(loaded))


def parse_source(file_path: str, language: str, source: str) -> SymbolInfo:
    if language == "python":
        return _parse_python(file_path, source)
    if language in {"typescript", "tsx", "javascript", "jsx", "vue"}:
        return _parse_js_like(file_path, source)
    if language == "go":
        return _parse_regex_language(file_path, source, GO_IMPORT_RE, [GO_FUNC_RE, GO_TYPE_RE])
    if language == "rust":
        return _parse_regex_language(file_path, source, RUST_IMPORT_RE, [RUST_ITEM_RE])
    if language in {"java", "kotlin", "csharp"}:
        return _parse_regex_language(file_path, source, JAVA_IMPORT_RE, [JAVA_ITEM_RE])
    return _parse_generic(file_path, source)


def _parse_python(file_path: str, source: str) -> SymbolInfo:
    tree = ast.parse(source)
    imports: list[str] = []
    functions: list[FunctionInfo] = []
    exports: list[str] = []
    docstrings: list[str] = []

    module_doc = ast.get_docstring(tree)
    if module_doc:
        docstrings.append(module_doc.splitlines()[0])

    lines = source.splitlines()
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(_source_segment(lines, node))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            signature = _python_signature(lines, node)
            functions.append(FunctionInfo(name=node.name, signature=signature))
            exports.append(signature)
            doc = ast.get_docstring(node)
            if doc:
                docstrings.append(doc.splitlines()[0])

    return SymbolInfo(file=file_path, imports=imports, exports=exports, functions=functions, docstrings=docstrings)


def _parse_js_like(file_path: str, source: str) -> SymbolInfo:
    imports = [match.group(0).strip() for match in IMPORT_RE.finditer(source)]
    exports = [match.group(0).strip() for match in EXPORT_RE.finditer(source)]
    functions: list[FunctionInfo] = []
    for regex in [FUNCTION_RE, CLASS_RE, INTERFACE_RE, TYPE_RE]:
        for match in regex.finditer(source):
            signature = match.group(0).strip()
            functions.append(FunctionInfo(name=match.group(1), signature=signature))
            if signature.startswith("export") and signature not in exports:
                exports.append(signature)
    docstrings = _extract_docstrings(source)
    return SymbolInfo(file=file_path, imports=imports, exports=exports, functions=functions, docstrings=docstrings)


def _parse_regex_language(file_path: str, source: str, import_re: re.Pattern[str], item_res: list[re.Pattern[str]]) -> SymbolInfo:
    imports = [match.group(0).strip() for match in import_re.finditer(source)]
    functions: list[FunctionInfo] = []
    exports: list[str] = []
    for regex in item_res:
        for match in regex.finditer(source):
            signature = " ".join(match.group(0).strip().split())
            functions.append(FunctionInfo(name=match.group(1), signature=signature))
            exports.append(signature)
    return SymbolInfo(file=file_path, imports=imports, exports=exports, functions=functions, docstrings=_extract_docstrings(source))


def _parse_generic(file_path: str, source: str) -> SymbolInfo:
    imports = [line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "using ", "use "))]
    return SymbolInfo(file=file_path, imports=imports, exports=[], functions=[], docstrings=_extract_docstrings(source))


def _python_signature(lines: list[str], node: ast.AST) -> str:
    line = lines[getattr(node, "lineno", 1) - 1].strip()
    if isinstance(node, ast.ClassDef):
        return line.split(":")[0].strip()
    if line.endswith(":"):
        return line[:-1].strip()
    return line


def _source_segment(lines: list[str], node: ast.AST) -> str:
    start = getattr(node, "lineno", 1) - 1
    end = getattr(node, "end_lineno", start + 1)
    return "\n".join(lines[start:end]).strip()


def _extract_docstrings(source: str) -> list[str]:
    docs = []
    for match in re.finditer(r"/\*\*([\s\S]*?)\*/", source):
        first = next((line.strip(" *") for line in match.group(1).splitlines() if line.strip(" *")), None)
        if first:
            docs.append(first)
    return docs[:5]
