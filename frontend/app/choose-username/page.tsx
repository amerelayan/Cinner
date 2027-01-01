"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabaseClient";
import { API_BASE_URL } from "@/lib/api";
import {
  errorDetail,
  nextFromUrl,
  postLoginPath,
  rememberHasProfile,
  USERNAME_PATTERN,
  USERNAME_RULES,
} from "@/lib/auth";
import LoadingSpinner from "@/components/LoadingSpinner";

/** Finishes an account that has a login but no username yet. */
export default function ChooseUsernamePage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [username, setUsername] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    async function init() {
      const { data } = await supabase.auth.getSession();
      if (!data.session) {
        router.replace("/login");
        return;
      }
      const next = nextFromUrl();
      const path = await postLoginPath(data.session.access_token, next);
      if (!path.startsWith("/choose-username")) {
        router.replace(path);
        return;
      }
      // Kept from a sign-up that stopped before the username was saved.
      const wanted = data.session.user.user_metadata?.username;
      if (typeof wanted === "string") setUsername(wanted);
      setReady(true);
    }
    init().catch(() => setReady(true));
  }, [router]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMessage("");
    setBusy(true);
    try {
      const { data } = await supabase.auth.getSession();
      if (!data.session) {
        router.replace("/login");
        return;
      }
      const res = await fetch(`${API_BASE_URL}/profile`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${data.session.access_token}`,
        },
        body: JSON.stringify({ username }),
      });
      if (res.ok) {
        rememberHasProfile(data.session.user.id);
        router.replace("/onboarding");
        return;
      }
      setMessage(await errorDetail(res, "Couldn't save your username. Please try again."));
    } catch {
      setMessage("Couldn't reach the server. Please try again.");
    }
    setBusy(false);
  }

  if (!ready) {
    return (
      <main className="flex flex-1 items-center justify-center px-4">
        <LoadingSpinner size="lg" />
      </main>
    );
  }

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16">
      <div className="w-full max-w-sm rounded border border-border bg-surface p-8">
        <h1 className="font-display text-2xl text-foreground">Choose a username</h1>
        <p className="mt-2 text-sm text-muted">One last step to finish your account.</p>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="username" className="mb-1 block text-xs uppercase tracking-wide text-muted">
              Username
            </label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              pattern={USERNAME_PATTERN}
              title={USERNAME_RULES}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              aria-describedby="username-rules"
              className="w-full"
            />
            <p id="username-rules" className="mt-1 text-xs text-muted">{USERNAME_RULES}</p>
          </div>
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded bg-accent py-2.5 font-display tracking-[0.05em] text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
          >
            {busy ? "Saving..." : "Continue"}
          </button>
        </form>
        {message && <p role="alert" className="mt-4 text-sm text-accent-hover">{message}</p>}
      </div>
    </main>
  );
}
