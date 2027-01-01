"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { usePathname } from "next/navigation";
import FilmReelIcon from "@/components/FilmReelIcon";
import { API_BASE_URL } from "@/lib/api";

// The free Render backend sleeps when idle and can take up to a minute to wake.
// On a visitor's first page load this screen covers the site, polls /health
// until the backend is up, then mounts the page (so its data requests hit an
// awake server) and fades out once the visible posters have loaded.

const SESSION_KEY = "cinner:server-awake";
const POLL_INTERVAL_MS = 2500;
const ATTEMPT_TIMEOUT_MS = 15_000;
const GIVE_UP_MS = 120_000;
const SHOW_DELAY_MS = 800; // if /health answers before this, never show the overlay
const NO_IMAGES_GRACE_MS = 2500; // pages without posters (login, forms)
const MAX_PAGE_WAIT_MS = 10_000;
const FADE_MS = 700;

// Pages that never call the backend, so they show without waiting for it.
const STATIC_PAGES = ["/privacy"];

type Phase = "waking" | "slow" | "page" | "done";

function serverKnownAwake() {
  try {
    return sessionStorage.getItem(SESSION_KEY) === "1";
  } catch {
    return false;
  }
}

function rememberServerAwake() {
  try {
    sessionStorage.setItem(SESSION_KEY, "1");
  } catch {
    // Storage blocked (private mode etc.): the loader may just show again.
  }
}

const noSubscribe = () => () => {};

function visiblePostersLoaded() {
  const onScreen = Array.from(document.images).filter((img) => {
    const r = img.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < window.innerHeight;
  });
  return { count: onScreen.length, loaded: onScreen.every((img) => img.complete) };
}

export default function LoadingScreen({ children }: { children: React.ReactNode }) {
  // Already woke the server earlier this session? Then skip the loader entirely.
  // (The server snapshot is false, so hydration always matches the server HTML.)
  const knownAwake = useSyncExternalStore(noSubscribe, serverKnownAwake, () => false);
  const isStaticPage = STATIC_PAGES.includes(usePathname());
  const [phase, setPhase] = useState<Phase>("waking");
  const [visible, setVisible] = useState(false);
  const [fading, setFading] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const visibleRef = useRef(false);

  // 1. Wait for the backend.
  useEffect(() => {
    if (attempt === 0 && knownAwake) return;

    let stopped = false;
    let controller: AbortController | null = null;
    let pollTimer: number | undefined;
    const startedAt = Date.now();

    const show = () => {
      visibleRef.current = true;
      setVisible(true);
    };
    const showTimer = window.setTimeout(show, attempt === 0 ? SHOW_DELAY_MS : 0);
    const ticker = window.setInterval(
      () => setElapsed(Math.floor((Date.now() - startedAt) / 1000)),
      1000,
    );
    const stopAll = () => {
      stopped = true;
      window.clearTimeout(showTimer);
      window.clearInterval(ticker);
      window.clearTimeout(pollTimer);
      window.clearTimeout(giveUpTimer);
      controller?.abort();
    };
    const giveUpTimer = window.setTimeout(() => {
      stopAll();
      show();
      setPhase("slow");
    }, GIVE_UP_MS);

    async function check() {
      if (stopped) return;
      controller = new AbortController();
      const abortTimer = window.setTimeout(() => controller?.abort(), ATTEMPT_TIMEOUT_MS);
      let healthy = false;
      try {
        const res = await fetch(`${API_BASE_URL}/health`, {
          cache: "no-store",
          signal: controller.signal,
        });
        if (res.ok) {
          const body = await res.json();
          healthy = body?.status === "ok";
        }
      } catch {
        // Network error, 502 while booting, or attempt timeout: try again.
      }
      window.clearTimeout(abortTimer);
      if (stopped) return;

      if (healthy) {
        stopAll();
        rememberServerAwake();
        // Fast path: the backend was already awake, so skip the overlay entirely.
        setPhase(visibleRef.current ? "page" : "done");
        return;
      }
      pollTimer = window.setTimeout(check, POLL_INTERVAL_MS);
    }
    check();

    return stopAll;
  }, [attempt, knownAwake]);

  // 2. Backend is up and the page is mounted underneath: wait for its posters.
  useEffect(() => {
    if (phase !== "page") return;
    const mountedAt = Date.now();
    let readyChecks = 0;
    let fadeTimer: number | undefined;

    const poll = window.setInterval(() => {
      const waited = Date.now() - mountedAt;
      const { count, loaded } = visiblePostersLoaded();
      const ready = count > 0 ? loaded : waited >= NO_IMAGES_GRACE_MS;
      readyChecks = ready ? readyChecks + 1 : 0;

      // Two ready checks in a row, so a list that renders in stages isn't cut off.
      if (readyChecks >= 2 || waited >= MAX_PAGE_WAIT_MS) {
        window.clearInterval(poll);
        setFading(true);
        fadeTimer = window.setTimeout(() => setPhase("done"), FADE_MS);
      }
    }, 200);

    return () => {
      window.clearInterval(poll);
      window.clearTimeout(fadeTimer);
    };
  }, [phase]);

  function retry() {
    setElapsed(0);
    setFading(false);
    setPhase("waking");
    setAttempt((a) => a + 1);
  }

  const showPage = isStaticPage || knownAwake || phase === "page" || phase === "done";
  const showOverlay = !isStaticPage && !knownAwake && phase !== "done" && visible;
  const slow = phase === "slow";

  return (
    <>
      {showPage && children}

      {showOverlay && (
        <div
          className="cinner-loader-in fixed inset-0 z-[200] flex flex-col overflow-hidden bg-background transition-opacity ease-out"
          style={{ opacity: fading ? 0 : 1, transitionDuration: `${FADE_MS}ms` }}
        >
          <FilmStrip />

          <div className="relative flex flex-1 flex-col items-center justify-center px-6 text-center">
            {/* Soft red projector glow behind the reel */}
            <div
              aria-hidden
              className="cinner-loader-glow pointer-events-none absolute left-1/2 top-1/2 h-[28rem] w-[28rem] -translate-x-1/2 -translate-y-[60%] rounded-full"
              style={{
                background:
                  "radial-gradient(circle, rgba(224,38,46,0.16) 0%, rgba(161,29,36,0.06) 40%, transparent 70%)",
              }}
            />

            <div className="relative flex h-32 w-32 items-center justify-center" aria-hidden>
              <svg viewBox="0 0 120 120" className="absolute inset-0 h-full w-full">
                <circle cx="60" cy="60" r="56" fill="none" stroke="var(--border)" strokeWidth="2" />
              </svg>
              {!slow && (
                <svg viewBox="0 0 120 120" className="cinner-spin absolute inset-0 h-full w-full">
                  <circle
                    cx="60"
                    cy="60"
                    r="56"
                    fill="none"
                    stroke="#e0262e"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeDasharray="70 282"
                  />
                </svg>
              )}
              {/* The reel turns slower than the ring, so they read as reel + film. */}
              <div
                className={slow ? "" : "cinner-spin"}
                style={{ color: "#e0262e", animationDuration: "3.2s" }}
              >
                <FilmReelIcon className="h-14 w-14" />
              </div>
            </div>

            <h1
              className="relative mt-10 font-display text-4xl tracking-[0.35em] sm:text-5xl"
              style={{ color: "#e0262e", marginRight: "-0.35em" }}
            >
              CINNER
            </h1>
            <p className="relative mt-3 text-[11px] uppercase tracking-[0.4em] text-muted">
              Watch · Rate · Remember
            </p>

            <div className="relative mt-10 h-[2px] w-56 overflow-hidden rounded-full bg-border" aria-hidden>
              {!slow && <div className="cinner-loader-bar h-full w-1/3 rounded-full bg-accent" />}
            </div>

            <div role="status" aria-live="polite" className="relative mt-6 max-w-md text-balance">
              {slow ? (
                <>
                  <p className="font-display text-lg text-foreground">This is taking longer than usual</p>
                  <p className="mt-2 text-sm leading-relaxed text-muted">
                    The server hasn&apos;t responded yet. Give it another try.
                  </p>
                </>
              ) : phase === "page" ? (
                <p className="text-sm leading-relaxed text-muted">Server is awake. Loading movies…</p>
              ) : (
                <p className="text-sm leading-relaxed text-muted">
                  Waking up the server… this can take up to a minute the first time.
                </p>
              )}
            </div>

            {slow ? (
              <button
                type="button"
                onClick={retry}
                className="relative mt-7 rounded bg-accent px-8 py-2.5 font-display text-sm tracking-[0.1em] text-white transition-colors hover:bg-accent-hover"
              >
                TRY AGAIN
              </button>
            ) : (
              <p className="relative mt-4 font-mono text-xs tabular-nums text-muted/70" aria-hidden>
                {elapsed}s
              </p>
            )}
          </div>

          <FilmStrip />
        </div>
      )}
    </>
  );
}

/** Decorative film-strip band with moving sprocket holes. */
function FilmStrip() {
  return (
    <div aria-hidden className="flex h-9 shrink-0 items-center border-y border-border bg-surface/60">
      <div
        className="cinner-loader-strip h-3 w-full opacity-60"
        style={{
          backgroundImage:
            "repeating-linear-gradient(90deg, var(--surface-2) 0 14px, var(--border) 14px 30px, var(--surface-2) 30px 48px)",
        }}
      />
    </div>
  );
}
