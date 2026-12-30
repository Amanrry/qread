import { getApiBaseUrl } from "@/api/client";

export function buildEventSourceUrl(eventsUrl: string): string {
  if (/^https?:\/\//i.test(eventsUrl)) {
    return eventsUrl;
  }

  const apiBase = getApiBaseUrl();
  if (/^https?:\/\//i.test(apiBase)) {
    const base = new URL(apiBase);
    if (eventsUrl.startsWith("/api/")) {
      return `${base.origin}${eventsUrl}`;
    }
    return `${apiBase.replace(/\/$/, "")}/${eventsUrl.replace(/^\//, "")}`;
  }

  return eventsUrl.startsWith("/") ? eventsUrl : `${apiBase}/${eventsUrl}`;
}

export const JOB_EVENT_NAMES = [
  "job_started",
  "phase",
  "repo_cloned",
  "wiki_output_cleared",
  "analyze_started",
  "analyze_completed",
  "blueprint_started",
  "blueprint_completed",
  "page_generation_started",
  "page_started",
  "page_completed",
  "page_error",
  "job_completed",
  "job_failed",
  "job_cancelled",
] as const;
