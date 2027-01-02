"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { supabase } from "@/lib/supabaseClient";
import { API_BASE_URL } from "@/lib/api";
import { errorDetail, loginEmail, USERNAME_PATTERN, USERNAME_RULES } from "@/lib/auth";

export default function SignupPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  /** Creates the account. Returns an error to show, or null when done. */
  async function signUp(): Promise<string | null> {
    // Checked first, so a bad username never leaves a half-made account behind.
    const check = await fetch(
      `${API_BASE_URL}/username-available?username=${encodeURIComponent(username)}`
    );
    if (!check.ok) return errorDetail(check, "Couldn't check that username. Please try again.");
    if (!(await check.json()).available) return "That username is already taken. Try another one.";

    const email = loginEmail(username);
    // The username is kept with the login too, so an interrupted sign-up can be finished.
    let { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { data: { username } },
    });
    if (error?.code === "user_already_exists") {
      // Either someone else's name, or this person's own sign-up that was interrupted
      // before the profile was saved. Only the right password tells them apart.
      ({ data, error } = await supabase.auth.signInWithPassword({ email, password }));
      if (error) return "That username is already taken. Try another one.";
    }
    if (error) return `Signup failed: ${error.message}`;
    // No session means "Confirm email" was switched on in Supabase, which must stay off.
    if (!data.session) return "Sign-up isn't available right now. Please try again later.";

    const res = await fetch(`${API_BASE_URL}/profile`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${data.session.access_token}`,
      },
      body: JSON.stringify({ username }),
    }).catch(() => null);
    // The login exists by now, so any failure continues on the page that finishes it.
    router.push(res?.ok ? "/onboarding" : "/choose-username");
    return null;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMessage("");
    setBusy(true);
    const problem = await signUp().catch(() => "Couldn't reach the server. Please try again.");
    if (problem) {
      setMessage(problem);
      setBusy(false);
    }
  }

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16 max-sm:py-8">
      <div className="w-full max-w-sm rounded border border-border bg-surface p-8 max-sm:p-6">
        <h1 className="font-display text-2xl text-foreground">Sign up</h1>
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
          <div>
            <label htmlFor="password" className="mb-1 block text-xs uppercase tracking-wide text-muted">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
              aria-describedby="password-rules"
              className="w-full"
            />
            <p id="password-rules" className="mt-1 text-xs text-muted">
              At least 6 characters. Save it somewhere safe: without an email, it can&apos;t be
              reset.
            </p>
          </div>
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded bg-accent py-2.5 font-display tracking-[0.05em] text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
          >
            {busy ? "Creating account..." : "Sign up"}
          </button>
        </form>
        {message && <p role="alert" className="mt-4 text-sm text-accent-hover">{message}</p>}
        <p className="mt-6 text-center text-sm text-muted">
          Already have an account?{" "}
          <Link href="/login" className="text-foreground underline underline-offset-4 hover:text-accent-hover">
            Log in
          </Link>
        </p>
      </div>
    </main>
  );
}
