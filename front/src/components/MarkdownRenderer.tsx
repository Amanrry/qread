import ReactMarkdown from "react-markdown";
import rehypeSlug from "rehype-slug";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import { MermaidDiagram } from "@/components/MermaidDiagram";
import type { CodeReference } from "@/types";
import { parseSourceReference } from "@/utils/references";

interface MarkdownRendererProps {
  content: string;
  onOpenSource: (reference: CodeReference) => void;
}

export function MarkdownRenderer({ content, onOpenSource }: MarkdownRendererProps) {
  const cleanedContent = content.replace(/^---\s*\n[\s\S]*?\n---\s*\n?/, "").trimStart();

  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSlug]}
        components={{
          code({ className, children, ...props }) {
            const match = /language-(\w+)/.exec(className || "");
            const language = match?.[1] || "";
            const code = String(children).replace(/\n$/, "");
            const isBlock = Boolean(match) || code.includes("\n");

            if (isBlock && language === "mermaid") {
              return <MermaidDiagram code={code} />;
            }

            if (isBlock) {
              return (
                <div className="code-frame">
                  <div className="code-label">{language || "text"}</div>
                  <SyntaxHighlighter
                    PreTag="div"
                    language={language || "text"}
                    style={vscDarkPlus}
                    showLineNumbers
                    customStyle={{
                      margin: 0,
                      padding: "18px",
                      background: "transparent",
                      fontSize: "13px",
                      lineHeight: 1.65,
                    }}
                  >
                    {code}
                  </SyntaxHighlighter>
                </div>
              );
            }

            return (
              <code className={className} {...props}>
                {children}
              </code>
            );
          },
          a({ href, children }) {
            const label = flattenText(children);
            const reference = parseSourceReference(href, label);

            if (reference) {
              return (
                <button
                  type="button"
                  className="source-link"
                  onClick={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    onOpenSource(reference);
                  }}
                >
                  {children}
                </button>
              );
            }

            return (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {cleanedContent}
      </ReactMarkdown>
    </div>
  );
}

function flattenText(value: React.ReactNode): string {
  if (typeof value === "string" || typeof value === "number") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map(flattenText).join("");
  }
  return "";
}
