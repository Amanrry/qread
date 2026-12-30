import { FormEvent, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  BookOpen,
  GitBranch,
  Loader2,
  RefreshCcw,
  Search,
} from "lucide-react";
import { qreadApi } from "@/api/client";
import { readRecentRepos, saveRecentRepo } from "@/utils/storage";

const FEATURED_REPOS = [
  {
    repoId: "github.com__FSoft-AI4Code__CodeWiki__main",
    ownerRepo: "FSoft-AI4Code/CodeWiki",
    title: "CodeWiki",
    description: "LLM Agent 驱动的仓库级文档生成与架构可视化系统",
    tags: ["python", "llm", "agent", "documentation"],
    language: "python",
    stars: "local",
  },
];

export function HomePage() {
  const navigate = useNavigate();
  const [repoUrl, setRepoUrl] = useState("");
  const [branch, setBranch] = useState("");
  const [force, setForce] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recentRepos = useMemo(() => readRecentRepos(), []);

  const discoveryRepos = useMemo(() => {
    const recentCards = recentRepos.map((repo) => ({
      repoId: repo.repoId,
      ownerRepo: repo.repoInput,
      title: repo.repoInput,
      description: repo.branch ? `branch: ${repo.branch}` : "最近生成或查看的 Wiki",
      tags: ["recent", "wiki"],
      language: "repo",
      stars: "recent",
    }));

    const merged = [...FEATURED_REPOS, ...recentCards];
    return merged.filter((repo, index) => merged.findIndex((item) => item.repoId === repo.repoId) === index);
  }, [recentRepos]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedRepo = repoUrl.trim();
    const trimmedBranch = branch.trim();

    if (!trimmedRepo) {
      setError("请输入 GitHub 仓库地址或 owner/repo。");
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      const result = await qreadApi.generateWiki({
        repo_url: trimmedRepo,
        branch: trimmedBranch || null,
        force,
      });

      saveRecentRepo({
        repoId: result.repo_id,
        repoInput: trimmedRepo,
        branch: trimmedBranch || undefined,
        jobId: result.job_id,
        updatedAt: new Date().toISOString(),
      });

      navigate(`/jobs/${encodeURIComponent(result.job_id)}?repoId=${encodeURIComponent(result.repo_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建任务失败。");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="home-shell">
      <header className="home-topbar">
        <Link to="/" className="brand">
          <span className="brand-mark" aria-hidden="true">
            <BookOpen size={22} />
          </span>
          <span>Qread</span>
        </Link>
        <div className="home-search-label" aria-label="当前页面">
          <Search size={20} />
          <span>探索</span>
        </div>
      </header>

      <section className="home-hero" aria-labelledby="home-title">
        <div className="home-heading">
          <h1 id="home-title">你想知道什么？</h1>
          <span className="user-word">DyLan</span>
        </div>

        <form className="repo-form" onSubmit={handleSubmit}>
          <label className="repo-input-wrap">
            <Search size={24} aria-hidden="true" />
            <input
              value={repoUrl}
              onChange={(event) => setRepoUrl(event.target.value)}
              placeholder="在这里粘贴 GitHub 仓库链接或者通过关键词搜索"
              autoComplete="off"
            />
          </label>

          <div className="form-row compact">
            <label className="branch-input">
              <GitBranch size={18} aria-hidden="true" />
              <input
                value={branch}
                onChange={(event) => setBranch(event.target.value)}
                placeholder="branch: main"
                autoComplete="off"
              />
            </label>
            <label className="force-toggle">
              <input type="checkbox" checked={force} onChange={(event) => setForce(event.target.checked)} />
              <RefreshCcw size={16} aria-hidden="true" />
              <span>重新生成</span>
            </label>
            <button className="primary-button" type="submit" disabled={submitting}>
              {submitting ? <Loader2 className="spin" size={18} /> : <BookOpen size={18} />}
              <span>{submitting ? "生成中" : "生成 Wiki"}</span>
            </button>
          </div>

          {error && <p className="form-error">{error}</p>}
        </form>
      </section>

      <section className="discover-panel" aria-labelledby="discover-title">
        <div className="discover-header">
          <div>
            <h2 id="discover-title">发现更多仓库</h2>
            <p>我们找到了一些你可能喜欢的仓库</p>
          </div>
        </div>

        <div className="repo-card-grid">
          {discoveryRepos.map((repo) => (
            <Link key={repo.repoId} to={`/wiki/${encodeURIComponent(repo.repoId)}`} className="repo-card">
              <h3>{repo.ownerRepo}</h3>
              <p>{repo.description}</p>
              <div className="tag-list">
                {repo.tags.slice(0, 3).map((tag) => (
                  <span key={tag}>{tag}</span>
                ))}
              </div>
              <div className="repo-meta">
                <span className="language-dot" />
                <span>{repo.language}</span>
                <span className="star">★</span>
                <span>{repo.stars}</span>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </main>
  );
}
