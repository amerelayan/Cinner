"use client";

import { useState } from "react";
import { getAccessToken, supabase } from "@/lib/supabaseClient";
import { API_BASE_URL } from "@/lib/api";
import { errorDetail, rememberHasProfile } from "@/lib/auth";

export default function DeleteAccount({ username }: { username: string }) {
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleDelete(e: React.FormEvent) {
    e.preventDefault();
    if (typed !== username) return;
    setBusy(true);
    setError("");
    try {
      const token = await getAccessToken();
      if (!token) {
        setError("Your session has expired. Log in again, then delete your account.");
        setBusy(false);
        return;
      }
      const res = await fetch(`${API_BASE_URL}/account`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        setError(await errorDetail(res, "Your account could not be deleted. Please try again."));
        setBusy(false);
        return;
      }
    } catch {
      setError("Couldn't reach the server. Please try again.");
      setBusy(false);
      return;
    }
    rememberHasProfile(null);
    await supabase.auth.signOut({ scope: "local" });
    // A full page load, so nothing from the deleted account stays in memory.
    window.location.assign("/");
  }

  return (
    <section className="mt-6 rounded border border-border bg-surface p-6 max-sm:p-4 sm:p-8">
      <h2 className="font-display text-lg text-foreground">Delete account</h2>
      <p className="mt-2 text-sm leading-relaxed text-muted">
        This permanently deletes your login, profile, favorites, ratings, watched movies and
        watchlist. It can&apos;t be undone.
      </p>
      {open ? (
        <form onSubmit={handleDelete} className="mt-5">
          <label htmlFor="confirm-username" className="block text-sm text-foreground">
            Type <strong>{username}</strong> to confirm
          </label>
          <input
            id="confirm-username"
            type="text"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            autoFocus
            className="mt-2 w-full max-w-xs"
          />
          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={busy || typed !== username}
              className="rounded bg-accent px-4 py-1.5 text-sm text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
            >
              {busy ? "Deleting..." : "Delete my account forever"}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setOpen(false);
                setTyped("");
                setError("");
              }}
              className="rounded border border-border px-4 py-1.5 text-sm text-foreground transition-colors hover:border-accent"
            >
              Cancel
            </button>
          </div>
          {error && <p role="alert" className="mt-3 text-sm text-accent-hover">{error}</p>}
        </form>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="mt-4 rounded border border-border px-4 py-1.5 text-sm text-foreground transition-colors hover:border-accent"
        >
          Delete my account
        </button>
      )}
    </section>
  );
}
