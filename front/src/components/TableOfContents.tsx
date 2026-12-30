import type { TocItem } from "@/types";

export function TableOfContents({ items }: { items: TocItem[] }) {
  if (items.length === 0) {
    return null;
  }

  return (
    <nav className="toc-card" aria-label="页面目录">
      <div className="toc-title">目录</div>
      {items.map((item) => (
        <a
          key={item.id}
          href={`#${item.id}`}
          className="toc-link"
          data-level={item.level}
          onClick={(event) => {
            event.preventDefault();
            document.getElementById(item.id)?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}
        >
          {item.text}
        </a>
      ))}
    </nav>
  );
}
