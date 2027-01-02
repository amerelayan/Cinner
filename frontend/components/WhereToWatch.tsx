"use client";

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";
import { countryName, countryOptions, detectCountry, rememberCountry } from "@/lib/country";

type Provider = { id: number; name: string; logo_path: string | null };
type OfferType = "flatrate" | "free" | "ads" | "rent" | "buy";
type WatchProviders = {
  country: string;
  link: string | null;
  offers: Record<OfferType, Provider[]>;
};

const LOGO_BASE = "https://image.tmdb.org/t/p/w92";
const TIMEOUT_MS = 10_000;

const OFFER_LABELS: [OfferType, string][] = [
  ["flatrate", "Stream"],
  ["free", "Free"],
  ["ads", "Free with ads"],
  ["rent", "Rent"],
  ["buy", "Buy"],
];

/** Loads on its own, after the movie page is already showing, so a slow or
    failed lookup only ever affects this section. */
export default function WhereToWatch({ tmdbId }: { tmdbId: string }) {
  const [country, setCountry] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  // `key` says which request a result belongs to; any other key means "loading".
  const [result, setResult] = useState<{ key: string; data: WatchProviders | null } | null>(null);
  const key = `${tmdbId}/${country}/${attempt}`;

  useEffect(() => {
    let cancelled = false;
    detectCountry().then((detected) => {
      // Keep a choice the visitor made while this was still running.
      if (!cancelled) setCountry((current) => current ?? detected);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!country) return;
    let cancelled = false;

    async function load() {
      let data: WatchProviders | null = null;
      try {
        const res = await fetch(
          `${API_BASE_URL}/movies/${tmdbId}/watch-providers?country=${country}`,
          { signal: AbortSignal.timeout(TIMEOUT_MS) },
        );
        if (res.ok) data = await res.json();
      } catch {
        // Network error or timeout: shown as "couldn't check" below.
      }
      if (!cancelled) setResult({ key, data });
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [country, tmdbId, key]);

  const current = result?.key === key ? result : null;
  const data = current?.data;
  const offers = data ? OFFER_LABELS.filter(([type]) => data.offers[type].length > 0) : [];

  return (
    <section aria-labelledby="where-to-watch" className="mt-8 border-t border-border pt-6 max-sm:mt-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="where-to-watch" className="font-display text-lg text-foreground">
          Where to watch
        </h2>
        {country && (
          <select
            aria-label="Country"
            value={country}
            onChange={(e) => {
              setCountry(e.target.value);
              rememberCountry(e.target.value);
            }}
            className="max-w-[12rem] text-sm max-sm:max-w-40 max-sm:text-base"
          >
            {countryOptions(country).map(({ code, name }) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        )}
      </div>

      <div aria-live="polite" className="mt-4 min-h-12 text-sm">
        {!country || !current ? (
          <p className="text-muted">Checking streaming services…</p>
        ) : !data ? (
          <p className="text-muted">
            Couldn&apos;t check streaming services right now.{" "}
            <button
              type="button"
              onClick={() => setAttempt((a) => a + 1)}
              className="text-foreground underline underline-offset-2 hover:text-accent-hover"
            >
              Try again
            </button>
          </p>
        ) : offers.length === 0 ? (
          <p className="text-muted">
            No streaming, rental or purchase options listed in {countryName(country)} right now. Try
            another country.
          </p>
        ) : (
          <dl className="space-y-4">
            {offers.map(([type, label]) => (
              <div key={type} className="flex flex-col gap-2 sm:flex-row sm:gap-4">
                <dt className="w-28 flex-shrink-0 text-xs uppercase tracking-wide text-muted sm:pt-2.5">
                  {label}
                </dt>
                <dd className="flex flex-wrap gap-2">
                  {data.offers[type].map((provider) => (
                    <span
                      key={provider.id}
                      className="flex items-center gap-2 rounded-md border border-border bg-surface py-1 pl-1 pr-3 text-foreground"
                    >
                      {provider.logo_path ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={`${LOGO_BASE}${provider.logo_path}`}
                          alt=""
                          className="h-8 w-8 rounded"
                        />
                      ) : (
                        <span className="h-8 w-1" />
                      )}
                      {provider.name}
                    </span>
                  ))}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      {data && (
        <p className="mt-4 text-xs text-muted">
          {offers.length > 0 && data.link && (
            <>
              <a
                href={data.link}
                target="_blank"
                rel="noopener noreferrer"
                className="text-foreground underline underline-offset-2 hover:text-accent-hover"
              >
                Find links on TMDB
              </a>
              {"  ·  "}
            </>
          )}
          Availability data from{" "}
          <a
            href="https://www.justwatch.com"
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-2 hover:text-foreground"
          >
            JustWatch
          </a>
        </p>
      )}
    </section>
  );
}
