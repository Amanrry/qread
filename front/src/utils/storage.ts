import type { RecentRepo } from "@/types";

const RECENT_REPOS_KEY = "qread.recentRepos";
const MAX_RECENT_REPOS = 8;

export function readRecentRepos(): RecentRepo[] {
  try {
    const raw = localStorage.getItem(RECENT_REPOS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as RecentRepo[]) : [];
  } catch {
    return [];
  }
}

export function saveRecentRepo(repo: RecentRepo): void {
  const existing = readRecentRepos().filter((item) => item.repoId !== repo.repoId);
  const next = [repo, ...existing].slice(0, MAX_RECENT_REPOS);
  localStorage.setItem(RECENT_REPOS_KEY, JSON.stringify(next));
}
