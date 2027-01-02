"use client";

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

export type QuizMovie = {
  tmdb_id: number;
  title: string;
  release_date: string | null;
  poster_path: string | null;
};

const POSTER_BASE = "https://image.tmdb.org/t/p/w342";
const PAGE_SIZE = 30;

export default function PosterPicker({
  movies,
  picked,
  onToggle,
  full,
}: {
  movies: QuizMovie[];
  picked: QuizMovie[];
  onToggle: (movie: QuizMovie) => void;
  full: boolean;
}) {
  const [shown, setShown] = useState(PAGE_SIZE);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<{ query: string; movies: QuizMovie[] } | null>(null);
  const term = query.trim();

  useEffect(() => {
    if (!term) return;
    const controller = new AbortController();
    const timeout = setTimeout(async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/movies/search?q=${encodeURIComponent(term)}`, {
          signal: controller.signal,
        });
        const results = res.ok ? (await res.json()).results : [];
        setFound({ query: term, movies: results.slice(0, 12) });
      } catch {
        if (!controller.signal.aborted) setFound({ query: term, movies: [] });
      }
    }, 400);
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [term]);

  // Movies found by searching stay in view once picked.
  const known = new Set(movies.map((m) => m.tmdb_id));
  const all = [...picked.filter((m) => !known.has(m.tmdb_id)), ...movies];
  const searching = term !== "" && found?.query !== term;
  const visible = term ? (searching ? [] : (found?.movies ?? [])) : all.slice(0, shown);

  return (
    <div>
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Don't see one you love? Search for it"
        aria-label="Search for a movie"
        className="w-full"
      />

      {term && visible.length === 0 && (
        <p role="status" className="mt-6 text-center text-sm text-muted">
          {searching ? "Searching..." : "No movies found."}
        </p>
      )}

      <div className="mt-4 grid grid-cols-3 gap-3 sm:grid-cols-5 sm:gap-4">
        {visible.map((m) => {
          const on = picked.some((p) => p.tmdb_id === m.tmdb_id);
          return (
            <button
              key={m.tmdb_id}
              type="button"
              aria-pressed={on}
              aria-label={m.release_date ? `${m.title} (${m.release_date.slice(0, 4)})` : m.title}
              disabled={full && !on}
              onClick={() => onToggle(m)}
              className={`relative aspect-[2/3] overflow-hidden rounded border bg-surface-2 transition disabled:cursor-not-allowed disabled:opacity-40 ${
                on ? "border-accent-hover ring-2 ring-accent-hover" : "border-border hover:border-muted"
              }`}
            >
              {m.poster_path ? (
                <img
                  src={`${POSTER_BASE}${m.poster_path}`}
                  alt=""
                  loading="lazy"
                  className={`h-full w-full object-cover transition-opacity ${on ? "opacity-60" : ""}`}
                />
              ) : (
                <span className="flex h-full items-center justify-center p-2 text-xs text-muted">
                  {m.title}
                </span>
              )}
              {on && (
                <span className="absolute right-1.5 top-1.5 flex h-7 w-7 items-center justify-center rounded-full bg-accent text-white shadow">
                  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="m5 13 4 4L19 7" />
                  </svg>
                </span>
              )}
            </button>
          );
        })}
      </div>

      {!term && shown < all.length && (
        <div className="mt-6 flex justify-center">
          <button
            type="button"
            onClick={() => setShown((n) => n + PAGE_SIZE)}
            className="min-h-11 rounded border border-border px-5 py-2 text-sm text-foreground transition-colors hover:border-accent"
          >
            Show more movies
          </button>
        </div>
      )}
    </div>
  );
}
