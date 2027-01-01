"use client";

import Link from "next/link";
import { useState } from "react";
import { API_BASE_URL } from "@/lib/api";
import { getAccessToken } from "@/lib/supabaseClient";

const MAX_LENGTH = 2000; // matches MAX_MESSAGE_LENGTH in backend/app/feedback.py

export default function FeedbackForm() {
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState("");
  const [website, setWebsite] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setStatus("sending");
    try {
      const token = await getAccessToken();
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE_URL}/feedback`, {
        method: "POST",
        headers,
        body: JSON.stringify({ message, email, website }),
      });
      if (res.ok) {
        setStatus("sent");
        return;
      }
      const body = await res.json().catch(() => ({}));
      setError(
        typeof body.detail === "string"
          ? body.detail
          : "That didn't go through. Check your message and email, then try again.",
      );
    } catch {
      setError("Couldn't reach the server. Your message is still here, so try again in a minute.");
    }
    setStatus("idle");
  }

  if (status === "sent") {
    return (
      <div role="status" className="mt-8 rounded border border-border bg-surface p-6">
        <p className="font-display text-lg text-foreground">Thanks, your message was sent.</p>
        <Link
          href="/"
          className="mt-3 inline-block text-sm text-muted underline underline-offset-2 hover:text-foreground"
        >
          Back to movies
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="mt-8 space-y-5">
      <div>
        <label htmlFor="feedback-message" className="mb-1 block text-sm text-foreground">
          Your message
        </label>
        <textarea
          id="feedback-message"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          required
          maxLength={MAX_LENGTH}
          rows={6}
          className="w-full"
        />
      </div>
      <div>
        <label htmlFor="feedback-email" className="mb-1 block text-sm text-foreground">
          Email <span className="text-muted">(optional, only if you want a reply)</span>
        </label>
        <input
          id="feedback-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          maxLength={254}
          className="w-full"
        />
      </div>
      {/* Spam trap: people never see this field, bots fill it in. */}
      <div className="hidden" aria-hidden>
        <label htmlFor="feedback-website">Leave this empty</label>
        <input
          id="feedback-website"
          tabIndex={-1}
          autoComplete="off"
          value={website}
          onChange={(e) => setWebsite(e.target.value)}
        />
      </div>
      <button
        type="submit"
        disabled={status === "sending"}
        className="rounded bg-accent px-6 py-2.5 font-display text-sm tracking-[0.1em] text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
      >
        {status === "sending" ? "SENDING…" : "SEND"}
      </button>
      {error && (
        <p role="alert" className="text-sm text-foreground">
          {error}
        </p>
      )}
      <p className="text-xs leading-relaxed text-muted">
        If you&apos;re logged in, your message is linked to your account. See the{" "}
        <Link href="/privacy" className="underline underline-offset-2 hover:text-foreground">
          privacy page
        </Link>
        .
      </p>
    </form>
  );
}
