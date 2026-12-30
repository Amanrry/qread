import type {
  GenerateWikiRequest,
  GenerateWikiResponse,
  JobProgress,
  JobStatus,
  SourceResponse,
  WikiCatalog,
  WikiContentResponse,
} from "@/types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(buildUrl(path), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        message = body.detail;
      }
    } catch {
      // Keep the HTTP status message.
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

export const qreadApi = {
  generateWiki(payload: GenerateWikiRequest): Promise<GenerateWikiResponse> {
    return request<GenerateWikiResponse>("/wiki/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getJob(jobId: string): Promise<JobStatus> {
    return request<JobStatus>(`/jobs/${encodeURIComponent(jobId)}`);
  },

  getJobProgress(jobId: string): Promise<JobProgress> {
    return request<JobProgress>(`/jobs/${encodeURIComponent(jobId)}/progress`);
  },

  cancelJob(jobId: string): Promise<JobStatus> {
    return request<JobStatus>(`/jobs/${encodeURIComponent(jobId)}/cancel`, {
      method: "POST",
    });
  },

  getCatalog(repoId: string): Promise<WikiCatalog> {
    return request<WikiCatalog>(`/wiki/${encodeURIComponent(repoId)}/catalog`);
  },

  getContent(repoId: string, slug: string): Promise<WikiContentResponse> {
    return request<WikiContentResponse>(
      `/wiki/${encodeURIComponent(repoId)}/content/${encodeURIComponent(slug)}`,
    );
  },

  getSource(
    repoId: string,
    filePath: string,
    startLine?: number,
    endLine?: number,
  ): Promise<SourceResponse> {
    const params = new URLSearchParams({ file: filePath });
    if (startLine !== undefined) params.set("startLine", String(startLine));
    if (endLine !== undefined) params.set("endLine", String(endLine));
    return request<SourceResponse>(`/wiki/${encodeURIComponent(repoId)}/source?${params.toString()}`);
  },
};
