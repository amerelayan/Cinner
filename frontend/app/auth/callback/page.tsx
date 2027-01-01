"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabaseClient";
import { postLoginPath, takeRememberedNext } from "@/lib/auth";
import LoadingSpinner from "@/components/LoadingSpinner";

/** Google (through Supabase) sends people back here. */
export default function AuthCallbackPage() {
  const router = useRouter();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    async function finish() {
      // supabase-js reads the session from the URL when it starts; getSession waits for that.
      const { data } = await supabase.auth.getSession();
      if (!data.session) {
        setFailed(true);
        return;
      }
      router.replace(await postLoginPath(data.session.access_token, takeRememberedNext()));
    }
    finish().catch(() => setFailed(true));
  }, [router]);

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16">
      {failed ? (
        <div className="w-full max-w-sm rounded border border-border bg-surface p-8 text-center">
          <h1 className="font-display text-2xl text-foreground">Login didn&apos;t finish</h1>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            It was cancelled or something went wrong. Nothing was changed, so you can try again.
          </p>
          <Link
            href="/login"
            className="mt-6 block w-full rounded bg-accent py-2.5 font-display tracking-[0.05em] text-white transition-colors hover:bg-accent-hover"
          >
            Back to log in
          </Link>
        </div>
      ) : (
        <LoadingSpinner size="lg" />
      )}
    </main>
  );
}
