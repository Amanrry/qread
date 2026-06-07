from __future__ import annotations

from pydantic import BaseModel, Field


class FileInfo(BaseModel):
    path: str
    hash: str
    size: int
    language: str
    lastModified: str


class FileManifest(BaseModel):
    files: list[FileInfo]
    totalFiles: int
    totalSize: int


class FunctionInfo(BaseModel):
    name: str
    signature: str


class SymbolInfo(BaseModel):
    file: str
    exports: list[str] = Field(default_factory=list)
    functions: list[FunctionInfo] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    docstrings: list[str] = Field(default_factory=list)


class SymbolManifest(BaseModel):
    symbols: list[SymbolInfo]
    loadedParsers: list[str]


class DirectoryTreeOutput(BaseModel):
    content: str
    directories: list[str]


class CoreSignaturesOutput(BaseModel):
    content: str
    files: list[str]
    threshold: int


class ModuleDetailsOutput(BaseModel):
    content: str
    modulePath: str
    fileCount: int
    tokenCount: int


class AnalysisResult(BaseModel):
    manifest: FileManifest
    symbols: SymbolManifest
    dependency_graph: dict[str, list[str]]
    directory_tree: DirectoryTreeOutput
    core_signatures: CoreSignaturesOutput
