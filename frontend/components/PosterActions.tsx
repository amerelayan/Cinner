"use client";

import TrackButton from "@/components/TrackButton";

/**
 * Watched and Watchlist buttons on top of a movie card. The card must be `group relative`.
 * With a mouse they appear over a dimmed poster on hover. Touch screens have no hover, so
 * there they sit in the poster's corner, always visible, and the rest of the poster stays
 * tappable as a link.
 */
export default function PosterActions({
  watched,
  inWatchlist,
  onToggleWatched,
  onToggleWatchlist,
}: {
  watched: boolean;
  inWatchlist: boolean;
  onToggleWatched: () => void;
  onToggleWatchlist: () => void;
}) {
  return (
    <div className="pointer-events-none absolute inset-0 flex items-center justify-center gap-2 opacity-0 transition-opacity duration-200 group-hover:opacity-100 touch:items-start touch:justify-end touch:p-1.5 touch:opacity-100">
      <div className="absolute inset-0 bg-black/50 touch:hidden" />
      <div className="pointer-events-auto relative flex gap-2 touch:flex-col touch:gap-1.5">
        <TrackButton
          icon="eye"
          size="poster"
          active={watched}
          inactiveLabel="Watch"
          activeLabel="Watched"
          onClick={onToggleWatched}
        />
        <TrackButton
          icon="bookmark"
          size="poster"
          active={inWatchlist}
          inactiveLabel="Watchlist"
          activeLabel="In Watchlist"
          onClick={onToggleWatchlist}
        />
      </div>
    </div>
  );
}
