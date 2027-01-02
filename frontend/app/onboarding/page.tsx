"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { getAccessToken } from "@/lib/supabaseClient";
import LoadingSpinner from "@/components/LoadingSpinner";
import PosterPicker, { type QuizMovie } from "@/components/PosterPicker";
import { API_BASE_URL } from "@/lib/api";
import { errorDetail } from "@/lib/auth";

type Option = { value: string; label: string };
type Options = { movies: QuizMovie[]; genres: string[]; languages: Option[] };

// Keep in step with ERAS in backend/app/recommendations/answers.py.
const ERAS: Option[] = [
  { value: "classics", label: "Classics (before 1980)" },
  { value: "80s_90s", label: "80s and 90s" },
  { value: "2000s", label: "2000s" },
  { value: "recent", label: "Recent (2010 to now)" },
];

const GOOD_NUMBER_OF_MOVIES = 5;
const MAX_MOVIES = 30;
const MAX_GENRES = 5;

const STEPS = [
  {
    title: "Which of these movies do you love?",
    hint: "Tap at least 5. This helps your matches the most.",
  },
  { title: "Which genres do you enjoy?", hint: `Pick up to ${MAX_GENRES}.` },
  {
    title: "Anything you never want to see?",
    hint: "Cinner won't recommend these.",
  },
  { title: "Older or newer movies?", hint: "Pick as many as you like." },
  {
    title: "Which languages do you watch in?",
    hint: "Cinner will only recommend movies in these languages.",
  },
];

const CHIP =
  "min-h-11 rounded-full border border-border px-4 py-2 text-sm text-foreground transition-colors hover:border-accent disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-border";
const CHIP_ACTIVE = "min-h-11 rounded-full border border-accent bg-accent px-4 py-2 text-sm text-white";
const PRIMARY_BUTTON =
  "min-h-11 rounded bg-accent px-6 py-2.5 font-display text-sm tracking-[0.05em] text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60";
const QUIET_BUTTON =
  "min-h-11 px-2 text-sm text-muted transition-colors hover:text-foreground disabled:opacity-60";

/** `value` is null until answered, and an empty list once "any" (or "nothing") is tapped. */
function Chips({
  options,
  value,
  onChange,
  emptyLabel,
  max = Infinity,
}: {
  options: Option[];
  value: string[] | null;
  onChange: (value: string[] | null) => void;
  emptyLabel?: string;
  max?: number;
}) {
  const chosen = value ?? [];
  function toggle(option: string) {
    const next = chosen.includes(option)
      ? chosen.filter((o) => o !== option)
      : [...chosen, option];
    onChange(next.length ? next : null);
  }
  return (
    <div className="flex flex-wrap justify-center gap-2.5">
      {options.map((o) => {
        const on = chosen.includes(o.value);
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            disabled={!on && chosen.length >= max}
            onClick={() => toggle(o.value)}
            className={on ? CHIP_ACTIVE : CHIP}
          >
            {o.label}
          </button>
        );
      })}
      {emptyLabel && (
        <button
          type="button"
          aria-pressed={value?.length === 0}
          onClick={() => onChange(value?.length === 0 ? null : [])}
          className={value?.length === 0 ? CHIP_ACTIVE : CHIP}
        >
          {emptyLabel}
        </button>
      )}
    </div>
  );
}

export default function OnboardingPage() {
  const router = useRouter();
  const headingRef = useRef<HTMLHeadingElement>(null);

  const [options, setOptions] = useState<Options | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const [loved, setLoved] = useState<QuizMovie[]>([]);
  const [genres, setGenres] = useState<string[] | null>(null);
  const [avoided, setAvoided] = useState<string[] | null>(null);
  const [eras, setEras] = useState<string[] | null>(null);
  const [languages, setLanguages] = useState<string[] | null>(null);

  useEffect(() => {
    async function init() {
      const token = await getAccessToken();
      if (!token) {
        router.replace("/login");
        return;
      }
      const [optionsRes, answersRes] = await Promise.all([
        fetch(`${API_BASE_URL}/taste-quiz/options`),
        fetch(`${API_BASE_URL}/taste-quiz/answers`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);
      if (!optionsRes.ok || !answersRes.ok) throw new Error("Could not load the quiz");
      const loaded: Options = await optionsRes.json();
      const saved = await answersRes.json();

      // Movies picked earlier go first, so they can be seen and unpicked.
      const savedIds = new Set(saved.loved_movies.map((m: QuizMovie) => m.tmdb_id));
      setOptions({
        ...loaded,
        movies: [...saved.loved_movies, ...loaded.movies.filter((m) => !savedIds.has(m.tmdb_id))],
      });
      setLoved(saved.loved_movies);
      setGenres(saved.genres);
      setAvoided(saved.avoided_genres);
      setEras(saved.eras);
      setLanguages(saved.languages);
    }
    init().catch(() => setLoadFailed(true));
  }, [router]);

  function goTo(next: number) {
    setError("");
    setStep(next);
    window.scrollTo(0, 0);
    headingRef.current?.focus({ preventScroll: true });
  }

  function toggleMovie(movie: QuizMovie) {
    setLoved((prev) => {
      if (prev.some((m) => m.tmdb_id === movie.tmdb_id)) {
        return prev.filter((m) => m.tmdb_id !== movie.tmdb_id);
      }
      return prev.length < MAX_MOVIES ? [...prev, movie] : prev;
    });
  }

  async function finish() {
    setError("");
    setSaving(true);
    try {
      const token = await getAccessToken();
      if (!token) {
        router.replace("/login");
        return;
      }
      const res = await fetch(`${API_BASE_URL}/taste-quiz/answers`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          loved_movie_ids: loved.length ? loved.map((m) => m.tmdb_id) : null,
          genres,
          avoided_genres: avoided,
          eras,
          languages,
        }),
      });
      if (res.ok) {
        router.push("/for-you");
        return;
      }
      setError(await errorDetail(res, "Couldn't save your answers. Please try again."));
    } catch {
      setError("Couldn't reach the server. Please try again.");
    }
    setSaving(false);
  }

  if (loadFailed) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-4 px-4 text-center">
        <p className="text-muted">The questions couldn&apos;t be loaded.</p>
        <button type="button" onClick={() => window.location.reload()} className={PRIMARY_BUTTON}>
          Try again
        </button>
        <button type="button" onClick={() => router.push("/")} className={QUIET_BUTTON}>
          Go to Cinner
        </button>
      </main>
    );
  }

  if (!options) {
    return (
      <main className="flex flex-1 items-center justify-center px-4">
        <LoadingSpinner size="lg" />
      </main>
    );
  }

  const genreOptions = options.genres.map((g) => ({ value: g, label: g }));
  const isLast = step === STEPS.length - 1;
  const answered = [loved.length > 0, genres, avoided, eras, languages].map(Boolean)[step];

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 pt-8 sm:px-6 sm:pt-12">
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm text-muted">
          Question {step + 1} of {STEPS.length}
        </p>
        <button type="button" disabled={saving} onClick={finish} className={QUIET_BUTTON}>
          {isLast ? "Finish now" : "Skip the rest"}
        </button>
      </div>
      <div className="mt-2 flex gap-2" aria-hidden="true">
        {STEPS.map((s, i) => (
          <span
            key={s.title}
            className={`h-1.5 flex-1 rounded-full transition-colors ${i <= step ? "bg-accent" : "bg-border"}`}
          />
        ))}
      </div>

      <h1
        ref={headingRef}
        tabIndex={-1}
        className="mt-8 text-center font-display text-2xl text-foreground outline-none sm:text-3xl"
      >
        {STEPS[step].title}
      </h1>
      <p className="mt-2 text-center text-sm text-muted">{STEPS[step].hint}</p>

      <section className="mt-6 pb-8">
        {step === 0 && (
          <PosterPicker
            movies={options.movies}
            picked={loved}
            onToggle={toggleMovie}
            full={loved.length >= MAX_MOVIES}
          />
        )}
        {step === 1 && (
          <Chips
            options={genreOptions}
            value={genres}
            max={MAX_GENRES}
            onChange={(next) => {
              setGenres(next);
              // A genre can't be both enjoyed and avoided.
              setAvoided((prev) => {
                const rest = prev?.filter((g) => !next?.includes(g));
                return prev?.length && !rest?.length ? null : (rest ?? null);
              });
            }}
          />
        )}
        {step === 2 && (
          <Chips
            options={genreOptions.filter((g) => !genres?.includes(g.value))}
            value={avoided}
            onChange={setAvoided}
            emptyLabel="Nothing, show me everything"
          />
        )}
        {step === 3 && <Chips options={ERAS} value={eras} onChange={setEras} emptyLabel="Any" />}
        {step === 4 && (
          <Chips
            options={options.languages}
            value={languages}
            onChange={setLanguages}
            emptyLabel="Any language"
          />
        )}
      </section>

      <div className="sticky bottom-0 z-20 -mx-4 border-t border-border bg-background px-4 py-3 sm:-mx-6 sm:px-6">
        {error && (
          <div role="alert" className="mb-3 text-center text-sm text-accent-hover">
            {error}{" "}
            <button type="button" onClick={() => router.push("/")} className="underline underline-offset-4">
              Continue without saving
            </button>
          </div>
        )}
        <div className="flex items-center justify-between gap-4">
          <button
            type="button"
            disabled={step === 0 || saving}
            onClick={() => goTo(step - 1)}
            className={`${QUIET_BUTTON} ${step === 0 ? "invisible" : ""}`}
          >
            Back
          </button>
          {step === 0 && (
            <p aria-live="polite" className="text-sm text-muted">
              {loved.length < GOOD_NUMBER_OF_MOVIES
                ? `${loved.length} of ${GOOD_NUMBER_OF_MOVIES} picked`
                : `${loved.length} picked`}
            </p>
          )}
          <button
            type="button"
            disabled={saving}
            onClick={() => (isLast ? finish() : goTo(step + 1))}
            className={PRIMARY_BUTTON}
          >
            {saving ? "Saving..." : isLast ? "See my matches" : answered ? "Continue" : "Skip"}
          </button>
        </div>
      </div>
    </main>
  );
}
