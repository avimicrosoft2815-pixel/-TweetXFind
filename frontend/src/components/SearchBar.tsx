import { useState } from "react";

interface Props {
  onSearch: (q: string) => void;
  loading: boolean;
  onStop: () => void;
}

export function SearchBar({ onSearch, loading, onStop }: Props) {
  const [q, setQ] = useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = q.trim();
    if (!trimmed) return;
    if (loading) onStop();
    onSearch(trimmed);
  };

  return (
    <form className="searchbar" onSubmit={submit} role="search">
      <svg className="search-icon" viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="currentColor"
          d="M15.5 14h-.79l-.28-.27a6.5 6.5 0 1 0-.7.7l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0A4.5 4.5 0 1 1 14 9.5 4.5 4.5 0 0 1 9.5 14z"
        />
      </svg>
      <input
        className="search-input"
        type="search"
        placeholder='Search the open web — e.g. "election fraud", site keywords…'
        value={q}
        onChange={(e) => setQ(e.target.value)}
        aria-label="Search keyword"
        autoFocus
        maxLength={512}
      />
      {loading ? (
        <button type="button" className="btn stop" onClick={onStop}>
          <span className="pulse" /> stop
        </button>
      ) : (
        <button type="submit" className="btn go" disabled={!q.trim()}>
          search
        </button>
      )}
    </form>
  );
}
