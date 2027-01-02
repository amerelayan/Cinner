"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { getAccessToken } from "@/lib/supabaseClient";
import PosterActions from "@/components/PosterActions";
import PosterRow from "@/components/PosterRow";
import LoadingSpinner from "@/components/LoadingSpinner";
import { useAuthPrompt } from "@/components/AuthPrompt";
import { API_BASE_URL } from "@/lib/api";

type Movie = {
  tmdb_id: number;
  title: string;
  release_date: string | null;
  poster_path: string | null;
  watched: boolean;
  in_watchlist: boolean;
};

const POSTER_BASE = "https://image.tmdb.org/t/p/w300";

function MovieCard({
  movie,
  lazy = false,
  onToggleWatched,
  onToggleWatchlist,
}: {
  movie: Movie;
  lazy?: boolean;
  onToggleWatched: (movie: Movie) => void;
  onToggleWatchlist: (movie: Movie) => void;
}) {
  return (
    <div className="group relative">
      <Link href={`/movies/${movie.tmdb_id}`}>
        {movie.poster_path ? (
          <img
            src={`${POSTER_BASE}${movie.poster_path}`}
            alt={movie.title}
            loading={lazy ? "lazy" : undefined}
            className="w-full rounded-sm border border-border shadow transition-transform duration-200 group-hover:-translate-y-1"
          />
        ) : (
          <div className="flex aspect-[2/3] w-full items-center justify-center rounded-sm border border-border bg-surface text-xs text-muted">
            {movie.title}
          </div>
        )}
      </Link>

      <PosterActions
        watched={movie.watched}
        inWatchlist={movie.in_watchlist}
        onToggleWatched={() => onToggleWatched(movie)}
        onToggleWatchlist={() => onToggleWatchlist(movie)}
      />

      <Link
        href={`/movies/${movie.tmdb_id}`}
        className="relative mt-2 inline-block font-display text-[13px] leading-snug tracking-wide text-foreground after:absolute after:bottom-0 after:left-0 after:h-[1.5px] after:w-0 after:bg-accent after:transition-all after:duration-300 hover:after:w-full"
      >
        {movie.title}
        {movie.release_date && (
          <span className="font-display-light font-semibold font-stretch-[115%] text-muted"> ({movie.release_date.slice(0, 4)})</span>
        )}
      </Link>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<LoadingSpinner size="lg" />}>
      <SearchPageInner />
    </Suspense>
  );
}

function SearchPageInner() {
  const searchParams = useSearchParams();
  const [query, setQuery] = useState(searchParams.get("q") ?? "");
  const [token, setToken] = useState<string | null>(null);
  const promptAuth = useAuthPrompt();
  const [trending, setTrending] = useState<Movie[]>([]);
  const [topRated, setTopRated] = useState<Movie[]>([]);
  const [popular, setPopular] = useState<Movie[]>([]);
  const [results, setResults] = useState<Movie[]>([]);
  const [loadingLists, setLoadingLists] = useState(true);

  useEffect(() => {
    async function init() {
      const t = await getAccessToken();
      setToken(t);
      const headers: Record<string, string> = {};
      if (t) headers.Authorization = `Bearer ${t}`;

      const [trendingRes, topRatedRes, popularRes] = await Promise.all([
        fetch(`${API_BASE_URL}/movies/trending`, { headers }),
        fetch(`${API_BASE_URL}/movies/top-rated`, { headers }),
        fetch(`${API_BASE_URL}/movies/popular`, { headers }),
      ]);
      if (trendingRes.ok) setTrending((await trendingRes.json()).trending);
      if (topRatedRes.ok) setTopRated((await topRatedRes.json()).top_rated);
      if (popularRes.ok) setPopular((await popularRes.json()).popular);
      setLoadingLists(false);
    }
    init();
  }, []);

  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      return;
    }
    const timeout = setTimeout(async () => {
      const headers: Record<string, string> = {};
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(
        `${API_BASE_URL}/movies/search?q=${encodeURIComponent(query)}`,
        { headers }
      );
      if (!res.ok) return;
      const data = await res.json();
      setResults(data.results);
    }, 400);
    return () => clearTimeout(timeout);
  }, [query, token]);

  function patchMovie(tmdbId: number, patch: Partial<Movie>) {
    const updater = (prev: Movie[]) =>
      prev.map((m) => (m.tmdb_id === tmdbId ? { ...m, ...patch } : m));
    setTrending(updater);
    setTopRated(updater);
    setPopular(updater);
    setResults(updater);
  }

  async function toggleWatched(movie: Movie) {
    if (!token) {
      promptAuth("watched");
      return;
    }
    const wasWatched = movie.watched;
    patchMovie(movie.tmdb_id, { watched: !wasWatched });
    const res = wasWatched
      ? await fetch(`${API_BASE_URL}/watched/${movie.tmdb_id}`, {
          method: "DELETE",
          headers: { Authorization: `Bearer ${token}` },
        })
      : await fetch(`${API_BASE_URL}/watched`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
          body: JSON.stringify({ tmdb_id: movie.tmdb_id }),
        });
    if (!res.ok) patchMovie(movie.tmdb_id, { watched: wasWatched });
  }

  async function toggleWatchlist(movie: Movie) {
    if (!token) {
      promptAuth("watchlist");
      return;
    }
    const wasInWatchlist = movie.in_watchlist;
    patchMovie(movie.tmdb_id, { in_watchlist: !wasInWatchlist });
    const res = wasInWatchlist
      ? await fetch(`${API_BASE_URL}/watchlist/${movie.tmdb_id}`, {
          method: "DELETE",
          headers: { Authorization: `Bearer ${token}` },
        })
      : await fetch(`${API_BASE_URL}/watchlist`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
          body: JSON.stringify({ tmdb_id: movie.tmdb_id }),
        });
    if (!res.ok) patchMovie(movie.tmdb_id, { in_watchlist: wasInWatchlist });
  }

  const isSearching = query.trim().length > 0;

  const renderCard = (movie: Movie, offPage: boolean) => (
    <MovieCard
      movie={movie}
      lazy={offPage}
      onToggleWatched={toggleWatched}
      onToggleWatchlist={toggleWatchlist}
    />
  );

  return (
    <main className="flex flex-1 flex-col items-center px-4 pb-16 pt-16 max-sm:pb-10 max-sm:pt-5 sm:pt-20">
      <div className="w-full max-w-xl">
        <form
          onSubmit={(e) => e.preventDefault()}
          className="flex w-full overflow-hidden rounded border border-border bg-surface shadow-2xl"
        >
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search for movies..."
            className="flex-1 rounded-none border-none bg-transparent px-4 py-3 text-foreground placeholder:text-muted focus:outline-none"
          />
        </form>
      </div>

      <div className="w-full max-w-6xl">
        {isSearching ? (
          <section className="mt-12 max-sm:mt-6">
            <h2 className="font-display text-lg tracking-wide text-foreground">
              Results for &quot;{query}&quot;
            </h2>
            <div className="mt-5 grid grid-cols-3 gap-x-4 gap-y-8 max-sm:gap-x-3 max-sm:gap-y-5 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6">
              {results.map((movie) => (
                <MovieCard
                  key={movie.tmdb_id}
                  movie={movie}
                  onToggleWatched={toggleWatched}
                  onToggleWatchlist={toggleWatchlist}
                />
              ))}
            </div>
          </section>
        ) : (
          <>
            <PosterRow title="Trending Today" movies={trending} loading={loadingLists} renderCard={renderCard} />
            <PosterRow title="Highest Rated" movies={topRated} loading={loadingLists} renderCard={renderCard} />
            <PosterRow title="Most Popular" movies={popular} loading={loadingLists} renderCard={renderCard} />
          </>
        )}
      </div>
    </main>
  );
}
