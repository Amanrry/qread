export interface GenerateWikiRequest {
  repo_url: string;
  branch?: string | null;
  force?: boolean;
}

export interface GenerateWikiResponse {
  job_id: string;
  repo_id: string;
  events_url: string;
}

export type JobState = "pending" | "running" | "completed" | "failed" | "cancelled";

export interface JobStatus {
  job_id: string;
  repo_id: string;
  status: JobState;
  phase: string | null;
  progress: number;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export type ProgressState = "pending" | "running" | "completed" | "failed" | "cancelled";

export interface JobPhaseProgress {
  id: string;
  label: string;
  state: ProgressState;
}

export interface JobPageProgress {
  slug: string;
  title: string;
  section?: string | null;
  group?: string | null;
  state: ProgressState;
  output_path?: string | null;
  error?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface JobProgress {
  status: JobStatus;
  phases: JobPhaseProgress[];
  pages: JobPageProgress[];
  pages_total: number;
  pages_started: number;
  pages_completed: number;
  pages_failed: number;
}

export interface JobEvent {
  id?: string;
  event: string;
  data: Record<string, unknown>;
  timestamp?: string;
}

export type WikiLevel = "Beginner" | "Intermediate" | "Advanced" | string;

export interface WikiPage {
  slug: string;
  title: string;
  file?: string | null;
  section?: string | null;
  group?: string | null;
  level?: WikiLevel | null;
  associatedFiles?: string[] | null;
}

export interface WikiCatalog {
  pages: WikiPage[];
  metadata?: Record<string, unknown>;
  id?: string;
  generated_at?: string;
  language?: string;
  [key: string]: unknown;
}

export interface WikiContentResponse {
  content: string;
}

export interface SourceResponse {
  code: string;
}

export interface TreeNode {
  type: "section" | "group" | "page";
  id: string;
  title: string;
  children?: TreeNode[];
  page?: WikiPage;
}

export interface CodeReference {
  fileName: string;
  filePath: string;
  lineStart?: number;
  lineEnd?: number;
}

export interface RecentRepo {
  repoId: string;
  repoInput: string;
  branch?: string;
  jobId?: string;
  updatedAt: string;
}

export interface TocItem {
  id: string;
  text: string;
  level: number;
}
