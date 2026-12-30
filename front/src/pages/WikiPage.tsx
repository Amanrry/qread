import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { BookOpen, Loader2, Search } from "lucide-react";
import { qreadApi } from "@/api/client";
import { MarkdownRenderer } from "@/components/MarkdownRenderer";
import { SourceModal } from "@/components/SourceModal";
import { TableOfContents } from "@/components/TableOfContents";
import { WikiSidebar } from "@/components/WikiSidebar";
import type { CodeReference, TocItem, WikiCatalog, WikiPage as WikiPageType } from "@/types";
import { saveRecentRepo } from "@/utils/storage";
import { calculateReadingTime, extractToc, formatLevel } from "@/utils/text";

export function WikiPage() {
  const { repoId = "", slug } = useParams();
  const navigate = useNavigate();
  const [catalog, setCatalog] = useState<WikiCatalog | null>(null);
  const [content, setContent] = useState("");
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [contentError, setContentError] = useState<string | null>(null);
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [loadingContent, setLoadingContent] = useState(false);
  const [sourceRef, setSourceRef] = useState<CodeReference | null>(null);

  useEffect(() => {
    if (!repoId) return;
    let disposed = false;
    setLoadingCatalog(true);
    setCatalogError(null);

    qreadApi
      .getCatalog(repoId)
      .then((data) => {
        if (disposed) return;
        setCatalog(data);
        saveRecentRepo({
          repoId,
          repoInput: repoId,
          updatedAt: new Date().toISOString(),
        });
        if (!slug && data.pages.length > 0) {
          navigate(`/wiki/${encodeURIComponent(repoId)}/${encodeURIComponent(data.pages[0].slug)}`, {
            replace: true,
          });
        }
      })
      .catch((err) => {
        if (!disposed) setCatalogError(err instanceof Error ? err.message : "加载目录失败。");
      })
      .finally(() => {
        if (!disposed) setLoadingCatalog(false);
      });

    return () => {
      disposed = true;
    };
  }, [navigate, repoId, slug]);

  const currentPage = useMemo<WikiPageType | null>(() => {
    if (!catalog || !slug) return null;
    return catalog.pages.find((page) => page.slug === slug) || null;
  }, [catalog, slug]);

  useEffect(() => {
    if (!repoId || !slug || !catalog) return;
    if (!currentPage) {
      setContentError("找不到这个页面。");
      return;
    }

    let disposed = false;
    setLoadingContent(true);
    setContentError(null);

    qreadApi
      .getContent(repoId, slug)
      .then((data) => {
        if (!disposed) setContent(data.content);
      })
      .catch((err) => {
        if (!disposed) setContentError(err instanceof Error ? err.message : "加载页面失败。");
      })
      .finally(() => {
        if (!disposed) setLoadingContent(false);
      });

    return () => {
      disposed = true;
    };
  }, [catalog, currentPage, repoId, slug]);

  const tocItems: TocItem[] = useMemo(() => extractToc(content), [content]);
  const readingTime = useMemo(() => calculateReadingTime(content), [content]);

  if (loadingCatalog) {
    return (
      <main className="center-state">
        <Loader2 className="spin" size={28} />
        <span>加载 Wiki</span>
      </main>
    );
  }

  if (catalogError || !catalog) {
    return (
      <main className="center-state">
        <p>{catalogError || "Wiki 不存在。"}</p>
        <Link to="/" className="primary-button">
          <Search size={16} />
          <span>返回首页</span>
        </Link>
      </main>
    );
  }

  return (
    <div className="wiki-shell">
      <WikiSidebar repoId={repoId} catalog={catalog} currentSlug={slug} />

      <main className="wiki-main">
        <header className="reader-topbar sticky">
          <Link to="/" className="brand small">
            <span className="brand-mark" aria-hidden="true">
              <BookOpen size={18} />
            </span>
            <span>Qread</span>
          </Link>
          <span className="repo-label">{repoId}</span>
        </header>

        <article className="wiki-article">
          {currentPage && (
            <header className="article-header">
              <p className="breadcrumb">
                {(currentPage.section || "Wiki") + (currentPage.group ? ` / ${currentPage.group}` : "")}
              </p>
              <h1>{currentPage.title}</h1>
              <div className="article-meta">
                <span>{readingTime} 分钟</span>
                <span>{formatLevel(currentPage.level)}</span>
              </div>
            </header>
          )}

          {loadingContent ? (
            <div className="empty-state">
              <Loader2 className="spin" size={20} />
              <span>加载页面</span>
            </div>
          ) : contentError ? (
            <p className="form-error">{contentError}</p>
          ) : (
            <MarkdownRenderer content={content} onOpenSource={setSourceRef} />
          )}
        </article>
      </main>

      <aside className="toc-rail">
        <TableOfContents items={tocItems} />
      </aside>

      <SourceModal repoId={repoId} reference={sourceRef} onClose={() => setSourceRef(null)} />
    </div>
  );
}
