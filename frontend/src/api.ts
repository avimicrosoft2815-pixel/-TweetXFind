/** SSE client over fetch + ReadableStream (EventSource can't abort mid-stream). */

import type { HealthReport, SearchResult, DoneEvent, ChannelStatusEvent, TimeWindow } from "./types";

export interface SearchParams {
  q: string;
  window: TimeWindow;
  depth: number;
  channels: string[];
}

export interface StreamCallbacks {
  onStatus?: (s: ChannelStatusEvent) => void;
  onResult?: (r: SearchResult) => void;
  onDone?: (d: DoneEvent) => void;
  onError?: (msg: string) => void;
  onClose?: () => void;
}

function buildQuery(p: SearchParams): string {
  const sp = new URLSearchParams();
  sp.set("q", p.q);
  sp.set("window", p.window);
  sp.set("depth", String(p.depth));
  if (p.channels.length > 0) sp.set("channels", p.channels.join(","));
  return sp.toString();
}

/** Consume the SSE endpoint; returns an abort function. */
export function openSearchStream(p: SearchParams, cb: StreamCallbacks): () => void {
  const ctrl = new AbortController();

  (async () => {
    try {
      const resp = await fetch(`/api/search/stream?${buildQuery(p)}`, {
        signal: ctrl.signal,
        headers: { Accept: "text/event-stream" },
      });
      if (!resp.ok || !resp.body) {
        let msg = `HTTP ${resp.status}`;
        try {
          const j = await resp.json();
          if (j?.detail) msg = String(j.detail);
        } catch {
          /* ignore */
        }
        cb.onError?.(msg);
        cb.onClose?.();
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE frames are separated by a blank line
        let idx: number;
        while ((idx = buffer.indexOf("\n\n")) >= 0) {
          const raw = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          dispatchFrame(raw, cb);
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        cb.onError?.((err as Error).message || "stream failed");
      }
    } finally {
      cb.onClose?.();
    }
  })();

  return () => ctrl.abort();
}

function dispatchFrame(raw: string, cb: StreamCallbacks): void {
  let event = "message";
  let data = "";
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  }
  if (!data) return;
  let parsed: unknown;
  try {
    parsed = JSON.parse(data);
  } catch {
    return;
  }
  switch (event) {
    case "status":
      cb.onStatus?.(parsed as ChannelStatusEvent);
      break;
    case "result":
      cb.onResult?.(parsed as SearchResult);
      break;
    case "done":
      cb.onDone?.(parsed as DoneEvent);
      break;
    case "error":
      cb.onError?.((parsed as { error?: string }).error ?? "unknown error");
      break;
  }
}

export async function fetchHealth(): Promise<HealthReport> {
  const r = await fetch("/api/health");
  if (!r.ok) throw new Error(`health HTTP ${r.status}`);
  return r.json();
}
