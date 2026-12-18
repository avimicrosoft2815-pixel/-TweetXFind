/** Shared API types (mirror of the backend pydantic models). */

export type Severity = "SEVERE" | "CRITICAL" | "WARNING" | "INFO";
export type Relevance = "high" | "possible" | "low";
export type TimeWindow = "24h" | "48h" | "72h" | "7d" | "10d" | "30d" | "any";

export interface Engagement {
  likes: number | null;
  retweets: number | null;
  replies: number | null;
  views: number | null;
}

export interface Author {
  display_name: string | null;
  screen_name: string | null;
  avatar_url: string | null;
}

export interface SearchResult {
  url: string;
  canonical_url: string;
  title: string;
  snippet: string;
  channel: string;
  source: string;
  published_at: string | null;
  published_raw: string | null;
  severity: Severity;
  relevance: Relevance;
  relevance_score: number;
  hydrated: boolean;
  tweet_id: string | null;
  author: Author | null;
  engagement: Engagement | null;
  text: string | null;
  engine: string | null;
  fetched_at: string;
}

export interface ChannelStatusEvent {
  channel: string;
  state: "started" | "done" | "error" | "breaker_open";
  detail?: string;
  count?: number;
}

export interface DoneEvent {
  total: number;
  counts: Record<string, number>;
  elapsed_ms: number;
  breakers: Record<string, string>;
  dropped_out_of_window: number;
  hydrated: number;
  buckets: Record<string, number>;
}

export interface ChannelInfo {
  name: string;
  label: string;
  source: string;
  requires_key: null;
  default_enabled: boolean;
}

export interface HealthReport {
  status: "ok" | "degraded";
  version: string;
  product: string;
  uptime_s: number;
  requires_key: null;
  channels: ChannelInfo[];
  breakers: Record<string, string>;
  store: Record<string, unknown>;
  config: Record<string, unknown>;
  checks: { name: string; status: string; detail: string }[];
}

export type StreamEvent =
  | { event: "status"; data: ChannelStatusEvent }
  | { event: "result"; data: SearchResult }
  | { event: "done"; data: DoneEvent }
  | { event: "error"; data: { error: string; channel?: string } };
