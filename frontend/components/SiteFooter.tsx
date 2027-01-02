import Link from "next/link";

const LINK = "underline underline-offset-2 transition-colors hover:text-foreground";

export default function SiteFooter() {
  return (
    <footer className="relative z-20 border-t border-border bg-background text-xs leading-relaxed text-muted">
      <div className="mx-auto relative flex max-w-6xl items-start justify-between gap-6 px-6 py-8 max-lg:flex-wrap max-lg:items-center max-lg:gap-x-6 max-lg:gap-y-2 max-lg:py-3 max-sm:px-4">
        <section aria-labelledby="credits-heading" className="max-w-xl max-lg:max-w-none max-lg:flex-1 max-sm:basis-full">
          <h2 id="credits-heading" className="font-display tracking-[0.1em] text-foreground max-lg:text-[10px]">
            CREDITS
          </h2>
          <div className="mt-3 flex items-start gap-4 max-lg:mt-1 max-lg:items-center max-lg:gap-3">
            <a href="https://www.themoviedb.org" className="shrink-0">
              {/* TMDB's rules: keep the logo's colors and proportions, and keep it
                  less prominent than Cinner's own. */}
              <img src="/tmdb-logo.svg" alt="TMDB" width={50} height={36} className="max-lg:h-6 max-lg:w-auto" />
            </a>
            <div className="space-y-2 max-lg:space-y-0 max-lg:text-[11px] max-lg:leading-snug">
              <p>
                Movie data and images come from TMDB. This product uses the TMDB API but is not
                endorsed or certified by TMDB.
              </p>
              <p>
                <span className="max-lg:hidden">IMDb and Rotten Tomatoes ratings come from the </span>
                <span className="lg:hidden">IMDb and Rotten Tomatoes ratings: </span>
                <a href="https://www.omdbapi.com" className={LINK}>
                  OMDb API
                </a>
                <span className="max-lg:hidden">, licensed under </span>
                <span className="lg:hidden">, </span>
                <a href="https://creativecommons.org/licenses/by-nc/4.0/" className={LINK}>
                  CC BY-NC 4.0
                </a>
                .
              </p>
            </div>
          </div>
        </section>

        <nav aria-label="Footer" className="flex shrink-0 items-center gap-5 max-lg:text-[11px] max-sm:absolute max-sm:right-4 max-sm:top-1">
          <Link
            href="/feedback"
            className="rounded border border-border px-4 py-2 font-display tracking-[0.1em] text-foreground transition-colors hover:border-accent max-lg:border-0 max-lg:px-0 max-lg:tracking-wide"
          >
            SEND FEEDBACK
          </Link>
          <Link href="/privacy" className={`${LINK} max-lg:py-2`}>
            Privacy
          </Link>
        </nav>
      </div>
    </footer>
  );
}
