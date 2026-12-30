import { useEffect, useMemo, useState } from "react";
import { Maximize2, X } from "lucide-react";

export function MermaidDiagram({ code }: { code: string }) {
  const diagramId = useMemo(() => `qread-mermaid-${Math.random().toString(36).slice(2)}`, []);
  const [svg, setSvg] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    let disposed = false;
    setError(null);

    import("mermaid")
      .then(({ default: mermaid }) => {
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: "loose",
          theme: "default",
        });
        return mermaid.render(diagramId, code);
      })
      .then((result) => {
        if (!disposed) setSvg(result.svg);
      })
      .catch((err) => {
        if (!disposed) setError(err instanceof Error ? err.message : "Mermaid 渲染失败。");
      });

    return () => {
      disposed = true;
    };
  }, [code, diagramId]);

  if (error) {
    return <pre className="mermaid-error">{error}</pre>;
  }

  return (
    <>
      <div className="mermaid-card">
        <button className="diagram-expand" type="button" onClick={() => setExpanded(true)} aria-label="放大图表">
          <Maximize2 size={16} />
        </button>
        <div className="mermaid-body" dangerouslySetInnerHTML={{ __html: svg }} />
      </div>
      {expanded && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={() => setExpanded(false)}>
          <div className="diagram-modal" onClick={(event) => event.stopPropagation()}>
            <button className="modal-close" type="button" onClick={() => setExpanded(false)} aria-label="关闭">
              <X size={18} />
            </button>
            <div className="diagram-modal-body" dangerouslySetInnerHTML={{ __html: svg }} />
          </div>
        </div>
      )}
    </>
  );
}
