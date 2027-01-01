import Link from "next/link";

const LINK = "underline underline-offset-2 transition-colors hover:text-foreground";

export default function SiteFooter() {
  return (
    <footer className="relative z-20 border-t border-border bg-background text-xs leading-relaxed text-muted">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <section aria-labelledby="credits-heading" className="max-w-xl">
          <h2 id="credits-heading" className="font-display tracking-[0.1em] text-foreground">
            CREDITS
          </h2>
          <div className="mt-3 flex items-start gap-4">
            <a href="https://www.themoviedb.org" className="shrink-0">
              {/* TMDB's rules: keep the logo's colors and proportions, and keep it
                  less prominent than Cinner's own. */}
              <img src="/tmdb-logo.svg" alt="TMDB" width={50} height={36} />
            </a>
            <div className="space-y-2">
              <p>
                Movie data and images come from TMDB. This product uses the TMDB API but is not
                endorsed or certified by TMDB.
              </p>
              <p>
                IMDb and Rotten Tomatoes ratings come from the{" "}
                <a href="https://www.omdbapi.com" className={LINK}>
                  OMDb API
                </a>
                , licensed under{" "}
                <a href="https://creativecommons.org/licenses/by-nc/4.0/" className={LINK}>
                  CC BY-NC 4.0
                </a>
                .
              </p>
            </div>
          </div>
        </section>

        <nav aria-label="Footer" className="flex shrink-0 items-center gap-5">
          <Link
            href="/feedback"
            className="rounded border border-border px-4 py-2 font-display tracking-[0.1em] text-foreground transition-colors hover:border-accent"
          >
            SEND FEEDBACK
          </Link>
          <Link href="/privacy" className={LINK}>
            Privacy
          </Link>
        </nav>
      </div>
    </footer>
  );
}
