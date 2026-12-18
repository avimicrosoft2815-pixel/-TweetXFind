import { SeverityChip } from "./SeverityChip";
import { RelevanceChip } from "./RelevanceChip";
import type { SearchResult } from "../types";

function fmtNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return "—";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}

function fmtTime(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  // Strict IST display regardless of the viewer's timezone (product requirement).
  return (
    d.toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }) + " IST"
  );
}

const CHANNEL_ICONS: Record<string, string> = {
  x: "X",
  reddit: "reddit",
  threads: "threads",
  ddg_news: "news",
  bbc: "bbc",
  reuters: "reuters",
  aljazeera: "aj",
};

export function ResultCard({ r }: { r: SearchResult }) {
  const displayText = r.text || r.snippet || r.title;
  const handle = r.author?.screen_name;

  return (
    <article className="card" data-channel={r.channel}>
      <header className="card-head">
        <span className="channel-badge" title={`Channel: ${r.source || r.channel}`}>
          {CHANNEL_ICONS[r.channel] ?? r.channel}
        </span>
        <SeverityChip level={r.severity} />
        <RelevanceChip level={r.relevance} score={r.relevance_score} />
        {r.hydrated && <span className="chip hydrated" title="Fully hydrated without login">hydrated</span>}
        <span className="card-time">{fmtTime(r.published_at)}</span>
      </header>

      {r.author && (r.author.display_name || handle) && (
        <div className="card-author">
          {r.author.avatar_url && (
            <img className="avatar" src={r.author.avatar_url} alt="" loading="lazy" />
          )}
          <span className="author-name">{r.author.display_name ?? ""}</span>
          {handle && <span className="author-handle">@{handle}</span>}
        </div>
      )}

      {r.title && r.text && <h3 className="card-title">{r.title}</h3>}
      <p className="card-text">{displayText}</p>

      {r.engagement && (
        <div className="engagement">
          <span title="Likes">likes {fmtNumber(r.engagement.likes)}</span>
          <span title="Reposts">reposts {fmtNumber(r.engagement.retweets)}</span>
          <span title="Replies">replies {fmtNumber(r.engagement.replies)}</span>
          <span title="Views">views {fmtNumber(r.engagement.views)}</span>
        </div>
      )}

      <footer className="card-foot">
        <span className="engine">{r.engine ?? r.source ?? r.channel}</span>
        <a
          className="open-link"
          href={r.canonical_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          open source ↗
        </a>
      </footer>
    </article>
  );
}
