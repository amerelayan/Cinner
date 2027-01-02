"use client";

import { useState } from "react";
import LoadingSpinner from "@/components/LoadingSpinner";

const PAGE_SIZE = 5;
const ARROW_BUTTON =
  "flex h-8 w-8 items-center justify-center rounded-full border border-border text-muted transition-colors hover:border-accent hover:text-accent disabled:opacity-30 disabled:hover:border-border disabled:hover:text-muted";

function ArrowIcon({ direction }: { direction: "left" | "right" }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className="h-4 w-4"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={direction === "left" ? "M15 18l-6-6 6-6" : "M9 18l6-6-6-6"} />
    </svg>
  );
}

/**
 * A titled row of movie cards. Computers and tablets page through it five at a time with
 * the arrows; phones get every movie in one row that swipes sideways.
 *
 * `renderCard` is told whether the card is off the current page, so it can lazy-load the
 * poster: a hidden card then costs computers nothing.
 */
export default function PosterRow<T extends { tmdb_id: number }>({
  title,
  movies,
  loading = false,
  renderCard,
}: {
  title: string;
  movies: T[];
  loading?: boolean;
  renderCard: (movie: T, offPage: boolean) => React.ReactNode;
}) {
  const [page, setPage] = useState(0);
  const maxPage = Math.max(0, Math.ceil(movies.length / PAGE_SIZE) - 1);

  return (
    <section className="mt-12 max-sm:mt-8">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-lg tracking-wide text-foreground">{title}</h2>
        <div className="flex gap-2 max-sm:hidden">
          <button
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={page === 0}
            aria-label={`Previous ${title}`}
            className={ARROW_BUTTON}
          >
            <ArrowIcon direction="left" />
          </button>
          <button
            onClick={() => setPage((p) => Math.min(maxPage, p + 1))}
            disabled={page >= maxPage}
            aria-label={`Next ${title}`}
            className={ARROW_BUTTON}
          >
            <ArrowIcon direction="right" />
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" />
      ) : (
        // On phones the row runs to the screen's edges, so a cut-off poster hints at more.
        <div className="mt-5 grid gap-4 max-sm:-mx-4 max-sm:mt-3 max-sm:flex max-sm:snap-x max-sm:scroll-px-4 max-sm:gap-3 max-sm:overflow-x-auto max-sm:px-4 max-sm:pb-2 max-sm:[scrollbar-width:none] sm:grid-cols-3 md:grid-cols-5">
          {movies.map((movie, i) => {
            const offPage = Math.floor(i / PAGE_SIZE) !== page;
            return (
              <div
                key={movie.tmdb_id}
                className={`max-sm:w-[38%] max-sm:shrink-0 max-sm:snap-start ${offPage ? "sm:hidden" : ""}`}
              >
                {renderCard(movie, offPage)}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
