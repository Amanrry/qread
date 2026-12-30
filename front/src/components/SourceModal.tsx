import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import { qreadApi } from "@/api/client";
import type { CodeReference } from "@/types";

interface SourceModalProps {
  repoId: string;
  reference: CodeReference | null;
  onClose: () => void;
}

export function SourceModal({ repoId, reference, onClose }: SourceModalProps) {
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!reference) return;
    let disposed = false;
    setLoading(true);
    setError(null);
    setCode("");

    qreadApi
      .getSource(repoId, reference.filePath)
      .then((result) => {
        if (!disposed) setCode(result.code);
      })
      .catch((err) => {
        if (!disposed) setError(err instanceof Error ? err.message : "源码加载失败。");
      })
      .finally(() => {
        if (!disposed) setLoading(false);
      });

    return () => {
      disposed = true;
    };
  }, [reference, repoId]);

  useEffect(() => {
    if (!reference) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose, reference]);

  useEffect(() => {
    if (!code || !reference?.lineStart || !bodyRef.current) return;
    const timer = window.setTimeout(() => {
      bodyRef.current?.querySelector("[data-highlight-start='true']")?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }, 120);
    return () => window.clearTimeout(timer);
  }, [code, reference]);

  if (!reference) return null;

  const language = languageFromPath(reference.filePath);
  const lineStart = reference.lineStart;
  const lineEnd = reference.lineEnd ?? lineStart;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <section className="source-modal" onClick={(event) => event.stopPropagation()}>
        <header className="source-header">
          <div>
            <strong>{reference.filePath}</strong>
            {lineStart && (
              <span>
                #L{lineStart}
                {lineEnd && lineEnd !== lineStart ? `-L${lineEnd}` : ""}
              </span>
            )}
          </div>
          <button type="button" className="modal-close" onClick={onClose} aria-label="关闭">
            <X size={18} />
          </button>
        </header>
        <div className="source-body" ref={bodyRef}>
          {loading && <div className="empty-state">加载源码</div>}
          {error && <div className="source-error">{error}</div>}
          {!loading && !error && (
            <SyntaxHighlighter
              language={language}
              style={vscDarkPlus}
              showLineNumbers
              wrapLines
              customStyle={{
                margin: 0,
                padding: "18px",
                background: "transparent",
                fontSize: "13px",
                lineHeight: 1.65,
              }}
              lineProps={(lineNumber: number) => {
                if (!lineStart || !lineEnd) return {};
                const highlighted = lineNumber >= lineStart && lineNumber <= lineEnd;
                return {
                  "data-highlight-start": lineNumber === lineStart ? "true" : undefined,
                  style: highlighted ? { background: "rgba(35, 140, 149, 0.22)", display: "block" } : {},
                };
              }}
            >
              {code}
            </SyntaxHighlighter>
          )}
        </div>
      </section>
    </div>
  );
}

function languageFromPath(path: string): string {
  const ext = path.split(".").pop()?.toLowerCase();
  const map: Record<string, string> = {
    c: "c",
    cpp: "cpp",
    cs: "csharp",
    css: "css",
    go: "go",
    html: "html",
    java: "java",
    js: "javascript",
    jsx: "jsx",
    json: "json",
    md: "markdown",
    py: "python",
    rs: "rust",
    sh: "bash",
    ts: "typescript",
    tsx: "tsx",
    vue: "vue",
    yaml: "yaml",
    yml: "yaml",
  };
  return map[ext || ""] || "text";
}
