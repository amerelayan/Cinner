"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import FilmReelIcon from "@/components/FilmReelIcon";

// Features a logged-out visitor can see but needs an account to use. Each one
// gets its own pitch so the prompt explains what signing up actually unlocks.
export type AuthFeature = "for-you" | "profile" | "rate" | "watched" | "watchlist" | "match";

const COPY: Record<AuthFeature, { eyebrow: string; title: string; body: string }> = {
  "for-you": {
    eyebrow: "For You",
    title: "Recommendations made for you",
    body: "Create a free account and Cinner learns your taste from what you rate and favorite, then builds a page of picks just for you.",
  },
  profile: {
    eyebrow: "Your Profile",
    title: "Make Cinner yours",
    body: "Sign up to keep your favorites, ratings, watched movies and watchlist together in one place.",
  },
  rate: {
    eyebrow: "Ratings",
    title: "Rate what you watch",
    body: "Sign up to rate movies. Every rating teaches Cinner more about your taste and sharpens your recommendations.",
  },
  watched: {
    eyebrow: "Watched",
    title: "Keep track of what you've seen",
    body: "Sign up to mark movies as watched and build a record of everything you've seen.",
  },
  watchlist: {
    eyebrow: "Watchlist",
    title: "Save it for later",
    body: "Sign up to build a watchlist of the movies you want to see next.",
  },
  match: {
    eyebrow: "Match %",
    title: "See how well it fits your taste",
    body: "Sign up to get a Match % and a Predicted Rating for any movie, calculated from your own taste.",
  },
};

/** The pitch + Sign up / Log in actions. Used inside the modal and as a full-page gate. */
export function AuthPromptCard({
  feature,
  onDismiss,
  titleId,
}: {
  feature: AuthFeature;
  onDismiss?: () => void;
  titleId?: string;
}) {
  const copy = COPY[feature];
  // After logging in, send the visitor back to the page they were on.
  const pathname = usePathname() || "/";
  const nextParam = `?next=${encodeURIComponent(pathname)}`;

  return (
    <div className="relative w-full max-w-md overflow-hidden rounded border border-border bg-surface shadow-2xl">
      <div className="h-1 w-full bg-accent" />
      <div className="px-8 pb-8 pt-7 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-border bg-surface-2">
          <FilmReelIcon className="h-7 w-7 text-accent" />
        </div>
        <p className="mt-5 text-[11px] uppercase tracking-[0.25em] text-muted">{copy.eyebrow}</p>
        <h2 id={titleId} className="mt-2 font-display text-2xl leading-tight text-foreground">
          {copy.title}
        </h2>
        <p className="mx-auto mt-3 max-w-sm text-sm leading-relaxed text-muted">{copy.body}</p>

        <div className="mt-7 flex flex-col gap-3">
          <Link
            href={`/signup${nextParam}`}
            onClick={onDismiss}
            className="w-full rounded bg-accent py-2.5 font-display text-sm tracking-[0.1em] text-white transition-colors hover:bg-accent-hover"
          >
            SIGN UP — IT&apos;S FREE
          </Link>
          <Link
            href={`/login${nextParam}`}
            onClick={onDismiss}
            className="w-full rounded border border-border py-2.5 font-display text-sm tracking-[0.1em] text-foreground transition-colors hover:border-accent"
          >
            LOG IN
          </Link>
        </div>

        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            className="mt-5 text-xs tracking-wide text-muted transition-colors hover:text-foreground"
          >
            Not now, keep browsing
          </button>
        )}
      </div>
    </div>
  );
}

const AuthPromptContext = createContext<(feature: AuthFeature) => void>(() => {});

/** Returns a function that opens the "sign up or log in" dialog for a feature. */
export function useAuthPrompt() {
  return useContext(AuthPromptContext);
}

export function AuthPromptProvider({ children }: { children: React.ReactNode }) {
  const [feature, setFeature] = useState<AuthFeature | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const open = useCallback((f: AuthFeature) => setFeature(f), []);
  const close = useCallback(() => setFeature(null), []);

  useEffect(() => {
    if (!feature) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    dialogRef.current?.querySelector<HTMLElement>("a")?.focus();
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [feature, close]);

  return (
    <AuthPromptContext.Provider value={open}>
      {children}
      {feature && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center bg-black/75 px-4 backdrop-blur-sm"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) close();
          }}
        >
          <div
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-prompt-title"
            className="relative w-full max-w-md"
          >
            <button
              type="button"
              onClick={close}
              aria-label="Close"
              className="absolute right-3 top-4 z-10 flex h-8 w-8 items-center justify-center rounded-full text-muted transition-colors hover:text-foreground"
            >
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
            <AuthPromptCard feature={feature} onDismiss={close} titleId="auth-prompt-title" />
          </div>
        </div>
      )}
    </AuthPromptContext.Provider>
  );
}
