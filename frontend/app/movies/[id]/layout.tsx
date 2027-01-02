import type { Metadata } from "next";

// Shown until page.tsx has loaded the movie and puts its name in the tab.
export const metadata: Metadata = { title: "Movie" };

export default function MovieLayout({ children }: { children: React.ReactNode }) {
  return children;
}
