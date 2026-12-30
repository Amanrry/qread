import type { CodeReference } from "@/types";

const CODE_EXTENSIONS = new Set([
  "c",
  "cc",
  "cpp",
  "cs",
  "css",
  "go",
  "h",
  "html",
  "java",
  "js",
  "jsx",
  "json",
  "kt",
  "md",
  "mjs",
  "py",
  "rb",
  "rs",
  "scss",
  "sh",
  "sql",
  "swift",
  "toml",
  "ts",
  "tsx",
  "vue",
  "xml",
  "yaml",
  "yml",
]);

export function parseSourceReference(href?: string, label?: string): CodeReference | null {
  if (!href) return null;

  const lineMatch = href.match(/#L(\d+)(?:-L(\d+))?$/);
  const withoutLine = href.replace(/#L\d+(?:-L\d+)?$/, "");
  const filePath = normalizeSourcePath(withoutLine);

  if (!filePath) return null;

  const fileName = label?.trim() || filePath.split("/").pop() || filePath;
  const ext = filePath.split(".").pop()?.toLowerCase();
  const hasCodeExtension = ext ? CODE_EXTENSIONS.has(ext) : false;

  if (!lineMatch && !hasCodeExtension) {
    return null;
  }

  return {
    fileName,
    filePath,
    lineStart: lineMatch ? Number(lineMatch[1]) : undefined,
    lineEnd: lineMatch?.[2] ? Number(lineMatch[2]) : lineMatch ? Number(lineMatch[1]) : undefined,
  };
}

export function normalizeSourcePath(value: string): string | null {
  const trimmed = decodeURIComponent(value.trim());
  if (!trimmed || trimmed.startsWith("#") || trimmed.startsWith("mailto:")) {
    return null;
  }

  try {
    const url = new URL(trimmed);
    const parts = url.pathname.split("/").filter(Boolean);
    const blobIndex = parts.indexOf("blob");
    if (blobIndex >= 0 && parts.length > blobIndex + 2) {
      return parts.slice(blobIndex + 2).join("/");
    }
    if (parts.length > 2 && !url.hostname.includes("github.com")) {
      return parts.slice(2).join("/");
    }
    return null;
  } catch {
    // Relative repository path.
  }

  return normalizeRelativeSourcePath(trimmed);
}

function normalizeRelativeSourcePath(value: string): string | null {
  let path = value.replace(/\\/g, "/").replace(/^\.?\//, "");

  while (path.startsWith("../")) {
    path = path.slice(3);
  }

  path = path.replace(/^source\//, "");
  path = path.replace(/^repo\//, "");
  path = path.replace(/^\.qread\/repos\/[^/]+\/source\//, "");

  if (!path || path.startsWith("../") || path.includes("/../")) {
    return null;
  }

  return path;
}

export function parseReferences(content: string): CodeReference[] {
  const references: CodeReference[] = [];
  const sourceBlocks = content.matchAll(/Sources:\s*([\s\S]*?)(?=\n{2,}|\n#{1,6}\s|$)/g);

  for (const block of sourceBlocks) {
    const linkRegex = /\[([^\]]+)]\(([^)]+)\)/g;
    let link: RegExpExecArray | null;
    while ((link = linkRegex.exec(block[1])) !== null) {
      const ref = parseSourceReference(link[2], link[1]);
      if (ref) references.push(ref);
    }
  }

  return references;
}
