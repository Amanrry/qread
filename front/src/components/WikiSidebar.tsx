import { useEffect, useMemo, useState } from "react";
import { NavLink } from "react-router-dom";
import { BookOpen, ChevronDown, ChevronRight } from "lucide-react";
import type { TreeNode, WikiCatalog, WikiPage } from "@/types";
import { buildWikiTree, collectExpandableIds } from "@/utils/wikiTree";

interface WikiSidebarProps {
  repoId: string;
  catalog: WikiCatalog;
  currentSlug?: string;
}

export function WikiSidebar({ repoId, catalog, currentSlug }: WikiSidebarProps) {
  const tree = useMemo(() => buildWikiTree(catalog.pages), [catalog.pages]);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(() => collectExpandableIds(tree, currentSlug));

  useEffect(() => {
    const activeIds = collectExpandableIds(tree, currentSlug);
    if (activeIds.size === 0) return;

    setExpandedIds((current) => {
      const next = new Set(current);
      let changed = false;
      activeIds.forEach((id) => {
        if (!next.has(id)) {
          next.add(id);
          changed = true;
        }
      });
      return changed ? next : current;
    });
  }, [currentSlug, tree]);

  const toggle = (id: string) => {
    setExpandedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <aside className="wiki-sidebar">
      <div className="sidebar-title">
        <BookOpen size={20} />
        <span>Wiki</span>
      </div>
      <nav className="wiki-tree" aria-label="Wiki 目录">
        {tree.map((node) => (
          <TreeItem
            key={node.id}
            node={node}
            repoId={repoId}
            currentSlug={currentSlug}
            expandedIds={expandedIds}
            onToggle={toggle}
          />
        ))}
      </nav>
    </aside>
  );
}

function TreeItem({
  node,
  repoId,
  currentSlug,
  expandedIds,
  onToggle,
  depth = 0,
}: {
  node: TreeNode;
  repoId: string;
  currentSlug?: string;
  expandedIds: Set<string>;
  onToggle: (id: string) => void;
  depth?: number;
}) {
  if (node.type === "section") {
    return (
      <div className="tree-section">
        <div className="tree-section-label" style={{ paddingLeft: 12 + depth * 12 }}>
          {node.title}
        </div>
        {node.children?.map((child) => (
          <TreeItem
            key={child.id}
            node={child}
            repoId={repoId}
            currentSlug={currentSlug}
            expandedIds={expandedIds}
            onToggle={onToggle}
            depth={depth + 1}
          />
        ))}
      </div>
    );
  }

  if (node.type === "group") {
    const expanded = expandedIds.has(node.id);
    const active = containsActivePage(node, currentSlug);
    return (
      <div className="tree-group">
        <button
          type="button"
          className={`tree-group-button ${active ? "active" : ""}`}
          style={{ paddingLeft: 12 + depth * 12 }}
          onClick={() => onToggle(node.id)}
        >
          <span>{node.title}</span>
          {expanded ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        </button>
        {expanded &&
          node.children?.map((child) => (
            <TreeItem
              key={child.id}
              node={child}
              repoId={repoId}
              currentSlug={currentSlug}
              expandedIds={expandedIds}
              onToggle={onToggle}
              depth={depth + 1}
            />
          ))}
      </div>
    );
  }

  return <PageLink page={node.page} repoId={repoId} currentSlug={currentSlug} depth={depth} title={node.title} />;
}

function containsActivePage(node: TreeNode, currentSlug?: string): boolean {
  if (!currentSlug) return false;
  if (node.type === "page") return node.page?.slug === currentSlug;
  return Boolean(node.children?.some((child) => containsActivePage(child, currentSlug)));
}

function PageLink({
  page,
  repoId,
  currentSlug,
  depth,
  title,
}: {
  page?: WikiPage;
  repoId: string;
  currentSlug?: string;
  depth: number;
  title: string;
}) {
  if (!page) return null;
  const active = currentSlug === page.slug;

  return (
    <NavLink
      to={`/wiki/${encodeURIComponent(repoId)}/${encodeURIComponent(page.slug)}`}
      className={`tree-page ${active ? "active" : ""}`}
      style={{ paddingLeft: 12 + depth * 12 }}
    >
      {title}
    </NavLink>
  );
}
