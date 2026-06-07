from __future__ import annotations

import fnmatch
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from app.analyzer.models import FileInfo, FileManifest


MAX_FILE_SIZE = 1024 * 1024

IGNORE_PATTERNS = [
    "node_modules",
    ".git",
    ".open-zread",
    ".qread",
    "dist",
    "build",
    "out",
    "__pycache__",
    ".venv",
    "*.test.ts",
    "*.spec.ts",
    "*.test.js",
    "*.spec.js",
    "*.min.js",
    "*.min.mjs",
    "*.d.ts",
    "*.map",
    "*.log",
    ".DS_Store",
    "Thumbs.db",
]

LANGUAGE_MAP = {
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "jsx",
    ".vue": "vue",
    ".go": "go",
    ".py": "python",
    ".java": "java",
    ".kt": "kotlin",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".m": "objc",
    ".scala": "scala",
}


def scan_files(repo_root: Path) -> FileManifest:
    repo_root = repo_root.resolve()
    ignore_patterns = _load_ignore_patterns(repo_root)
    files: list[FileInfo] = []

    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root).as_posix()
        if _is_ignored(rel, ignore_patterns):
            continue
        language = LANGUAGE_MAP.get(path.suffix.lower())
        if language is None:
            continue
        stat = path.stat()
        if stat.st_size > MAX_FILE_SIZE:
            continue
        files.append(
            FileInfo(
                path=rel,
                hash=_hash_file(path),
                size=stat.st_size,
                language=language,
                lastModified=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            )
        )

    return FileManifest(files=files, totalFiles=len(files), totalSize=sum(file.size for file in files))


def _load_ignore_patterns(repo_root: Path) -> list[str]:
    patterns = list(IGNORE_PATTERNS)
    gitignore = repo_root / ".gitignore"
    if gitignore.is_file():
        for line in gitignore.read_text(encoding="utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                patterns.append(stripped)
    return patterns


def _is_ignored(relative_path: str, patterns: list[str]) -> bool:
    parts = relative_path.split("/")
    for pattern in patterns:
        normalized = pattern.strip().replace("\\", "/").strip("/")
        if not normalized:
            continue
        if normalized in parts:
            return True
        if fnmatch.fnmatch(relative_path, normalized) or fnmatch.fnmatch(Path(relative_path).name, normalized):
            return True
        if pattern.endswith("/") and relative_path.startswith(normalized + "/"):
            return True
    return False


def _hash_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()[:12]
