import type { Metadata } from "next";
import TrackedMoviesGrid from "@/components/TrackedMoviesGrid";

export const metadata: Metadata = { title: "Watchlist" };

export default function WatchlistPage() {
  return (
    <TrackedMoviesGrid
      title="Watchlist"
      endpoint="/watchlist"
      responseKey="watchlist"
      emptyMessage="Your watchlist is empty."
    />
  );
}
