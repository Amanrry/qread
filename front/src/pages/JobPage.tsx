import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Circle,
  Clock3,
  Loader2,
  Square,
  XCircle,
} from "lucide-react";
import { qreadApi } from "@/api/client";
import type { JobPageProgress, JobProgress, JobState, ProgressState } from "@/types";
import { buildEventSourceUrl, JOB_EVENT_NAMES } from "@/utils/sse";

const TERMINAL_STATES: JobState[] = ["completed", "failed", "cancelled"];

function cacheKey(jobId: string): string {
  return `qread.jobProgress.${jobId}`;
}

function readCachedProgress(jobId: string): JobProgress | null {
  try {
    const raw = localStorage.getItem(cacheKey(jobId));
    return raw ? (JSON.parse(raw) as JobProgress) : null;
  } catch {
    return null;
  }
}

function writeCachedProgress(jobId: string, progress: JobProgress): void {
  try {
    localStorage.setItem(cacheKey(jobId), JSON.stringify(progress));
  } catch {
    // Ignore storage pressure. Polling remains the source of truth.
  }
}

export function JobPage() {
  const { jobId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [progress, setProgress] = useState<JobProgress | null>(() => (jobId ? readCachedProgress(jobId) : null));
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const navigatedRef = useRef(false);
  const refreshTimerRef = useRef<number | null>(null);
  const repoIdFromQuery = searchParams.get("repoId");

  const status = progress?.status ?? null;
  const repoId = status?.repo_id || repoIdFromQuery || "";
  const isTerminal = Boolean(status && TERMINAL_STATES.includes(status.status));

  const loadProgress = useCallback(async () => {
    if (!jobId) return;
    try {
      const next = await qreadApi.getJobProgress(jobId);
      setProgress(next);
      writeCachedProgress(jobId, next);
      setError(null);
    } catch (err) {
      const cached = readCachedProgress(jobId);
      if (cached) {
        setProgress(cached);
        setError("后端暂时不可用，正在保留最近一次进度并自动重试。");
      } else {
        setError(err instanceof Error ? err.message : "读取任务进度失败。");
      }
    }
  }, [jobId]);

  const scheduleProgressRefresh = useCallback(() => {
    if (refreshTimerRef.current !== null) return;
    refreshTimerRef.current = window.setTimeout(() => {
      refreshTimerRef.current = null;
      void loadProgress();
    }, 250);
  }, [loadProgress]);

  useEffect(() => {
    void loadProgress();
    if (isTerminal) return undefined;
    const timer = window.setInterval(loadProgress, 3000);
    return () => window.clearInterval(timer);
  }, [isTerminal, loadProgress]);

  useEffect(() => {
    if (!jobId || isTerminal) return undefined;
    const url = buildEventSourceUrl(`/api/jobs/${encodeURIComponent(jobId)}/events`);
    const source = new EventSource(url);

    const handleEvent = () => {
      scheduleProgressRefresh();
    };

    JOB_EVENT_NAMES.forEach((eventName) => source.addEventListener(eventName, handleEvent));
    source.onerror = () => {
      setError("实时连接中断，正在使用状态轮询恢复。");
    };

    return () => {
      JOB_EVENT_NAMES.forEach((eventName) => source.removeEventListener(eventName, handleEvent));
      source.close();
    };
  }, [isTerminal, jobId, scheduleProgressRefresh]);

  useEffect(() => {
    return () => {
      if (refreshTimerRef.current !== null) {
        window.clearTimeout(refreshTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!status || navigatedRef.current) return;
    if (status.status === "completed") {
      navigatedRef.current = true;
      window.setTimeout(() => navigate(`/wiki/${encodeURIComponent(status.repo_id)}`), 500);
    }
  }, [navigate, status]);

  const visiblePages = useMemo(() => {
    if (!progress) return [];
    return progress.pages.filter((page) => page.state !== "pending" || progress.status.phase === "page_generation");
  }, [progress]);

  const handleCancel = async () => {
    if (!jobId || cancelling || status?.status === "completed") return;
    setCancelling(true);
    try {
      await qreadApi.cancelJob(jobId);
      await loadProgress();
    } catch (err) {
      setError(err instanceof Error ? err.message : "取消任务失败。");
    } finally {
      setCancelling(false);
    }
  };

  return (
    <main className="job-shell">
      <header className="reader-topbar">
        <Link to="/" className="brand small">
          <span className="brand-mark" aria-hidden="true">
            <BookOpen size={18} />
          </span>
          <span>Qread</span>
        </Link>
        {repoId && (
          <Link to={`/wiki/${encodeURIComponent(repoId)}`} className="ghost-button">
            打开 Wiki
          </Link>
        )}
      </header>

      <section className="job-panel">
        <div className="job-heading">
          <div>
            <p className="eyebrow">任务进度</p>
            <h1>{repoId || jobId}</h1>
          </div>
          <JobBadge state={status?.status || "pending"} />
        </div>

        <div className="phase-list">
          {(progress?.phases ?? []).map((phase) => (
            <PhaseItem key={phase.id} state={phase.state} label={phase.label} />
          ))}
        </div>

        <div className="job-stats">
          <span>文章 {progress?.pages_completed ?? 0}/{progress?.pages_total ?? 0}</span>
          <span>已开始 {progress?.pages_started ?? 0}</span>
          {(progress?.pages_failed ?? 0) > 0 && <span>失败 {progress?.pages_failed}</span>}
        </div>

        <ProgressBar value={status?.progress ?? estimateProgress(progress)} />

        {error && <p className="form-error">{error}</p>}
        {status?.error && <p className="form-error">{status.error}</p>}

        <div className="job-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={handleCancel}
            disabled={cancelling || Boolean(status && TERMINAL_STATES.includes(status.status))}
          >
            {cancelling ? <Loader2 className="spin" size={16} /> : <Square size={16} />}
            <span>取消</span>
          </button>
        </div>
      </section>

      <section className="page-progress-panel" aria-label="页面生成进度">
        <div className="page-progress-heading">
          <span />
          <strong>文章 {progress?.pages_completed ?? 0}/{progress?.pages_total ?? 0}</strong>
          <span />
        </div>

        {visiblePages.length === 0 ? (
          <div className="empty-state job-empty">
            <Loader2 className="spin" size={20} />
            <span>等待后端生成页面清单</span>
          </div>
        ) : (
          <div className="page-progress-list">
            {visiblePages.map((page) => (
              <PageProgressRow key={page.slug} page={page} />
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

function estimateProgress(progress: JobProgress | null): number {
  if (!progress) return 0;
  if (progress.pages_total > 0) {
    return Math.min(1, progress.pages_completed / progress.pages_total);
  }
  return progress.status.progress;
}

function ProgressBar({ value }: { value: number }) {
  const percent = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="job-progress-bar" aria-label={`进度 ${percent}%`}>
      <span style={{ width: `${percent}%` }} />
    </div>
  );
}

function PhaseItem({ state, label }: { state: ProgressState; label: string }) {
  const icon =
    state === "completed" ? (
      <CheckCircle2 size={18} />
    ) : state === "running" ? (
      <Loader2 className="spin" size={18} />
    ) : state === "failed" || state === "cancelled" ? (
      <XCircle size={18} />
    ) : (
      <Circle size={18} />
    );

  return (
    <div className={`phase-item ${state}`}>
      {icon}
      <span>{label}</span>
    </div>
  );
}

function JobBadge({ state }: { state: JobState }) {
  const icon =
    state === "completed" ? (
      <CheckCircle2 size={16} />
    ) : state === "failed" ? (
      <XCircle size={16} />
    ) : state === "cancelled" ? (
      <AlertTriangle size={16} />
    ) : (
      <Loader2 className="spin" size={16} />
    );

  return (
    <span className={`job-badge ${state}`}>
      {icon}
      {state}
    </span>
  );
}

function PageProgressRow({ page }: { page: JobPageProgress }) {
  const icon =
    page.state === "completed" ? (
      <CheckCircle2 size={18} />
    ) : page.state === "failed" ? (
      <XCircle size={18} />
    ) : page.state === "running" ? (
      <Loader2 className="spin" size={18} />
    ) : (
      <Clock3 size={18} />
    );

  const title = page.group ? `${page.group} / ${page.title}` : page.title;

  return (
    <article className={`page-progress-row ${page.state}`}>
      <span className="page-progress-icon">{icon}</span>
      <span className="page-progress-title">{title}</span>
      <span className="page-progress-status">{formatPageState(page.state)}</span>
      {page.error && <span className="page-progress-error">{page.error}</span>}
    </article>
  );
}

function formatPageState(state: ProgressState): string {
  if (state === "completed") return "完成";
  if (state === "failed") return "失败";
  if (state === "running") return "生成中";
  if (state === "cancelled") return "已取消";
  return "等待";
}
