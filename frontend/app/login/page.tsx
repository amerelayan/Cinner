"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { supabase } from "@/lib/supabaseClient";
import { loginEmail, nextFromUrl, postLoginPath } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");

  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMessage("");
    setBusy(true);
    try {
      const { data, error } = await supabase.auth.signInWithPassword({
        // Accounts made before usernames were enough still log in with their email.
        email: name.includes("@") ? name.trim() : loginEmail(name),
        password,
      });
      if (error) {
        setMessage(
          error.code === "invalid_credentials"
            ? "Wrong username or password. If you signed up with an email, enter that email instead."
            : `Login failed: ${error.message}`
        );
      } else {
        // Return to the page that asked them to log in (set by the sign-up prompt).
        router.push(await postLoginPath(data.session.access_token, nextFromUrl()));
        return;
      }
    } catch {
      setMessage("Couldn't reach the server. Please try again.");
    }
    setBusy(false);
  }

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16 max-sm:py-8">
      <div className="w-full max-w-sm rounded border border-border bg-surface p-8 max-sm:p-6">
        <h1 className="font-display text-2xl text-foreground">Log in</h1>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="username" className="mb-1 block text-xs uppercase tracking-wide text-muted">Username</label>
            <input
              id="username"
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className="w-full"
            />
          </div>
          <div>
            <label htmlFor="password" className="mb-1 block text-xs uppercase tracking-wide text-muted">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded bg-accent py-2.5 font-display tracking-[0.05em] text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
          >
            {busy ? "Logging in..." : "Log in"}
          </button>
        </form>
        {message && <p role="alert" className="mt-4 text-sm text-accent-hover">{message}</p>}
        <p className="mt-6 text-center text-sm text-muted">
          New to Cinner?{" "}
          <Link href="/signup" className="text-foreground underline underline-offset-4 hover:text-accent-hover">
            Sign up
          </Link>
        </p>
      </div>
    </main>
  );
}
