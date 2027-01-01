"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { supabase } from "@/lib/supabaseClient";
import { API_BASE_URL } from "@/lib/api";
import { chooseUsernamePath, isAuthPage, knownToHaveProfile, rememberHasProfile } from "@/lib/auth";

// Pages a person can read without finishing their account.
const OPEN_PAGES = ["/privacy"];

/**
 * An account can exist without a username: a sign-up that was interrupted, or a first
 * Google login. Wherever such a person lands, this sends them to choose one.
 */
export default function ProfileGate() {
  const pathname = usePathname() || "/";
  const router = useRouter();

  useEffect(() => {
    if (isAuthPage(pathname) || OPEN_PAGES.includes(pathname)) return;
    let cancelled = false;

    async function check() {
      const { data } = await supabase.auth.getSession();
      const session = data.session;
      if (!session || knownToHaveProfile(session.user.id)) return;
      const res = await fetch(`${API_BASE_URL}/profile`, {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      if (res.ok) rememberHasProfile(session.user.id);
      else if (res.status === 404 && !cancelled) router.replace(chooseUsernamePath(pathname));
    }
    // A failed check only means no redirect; the next page visit checks again.
    check().catch(() => {});

    return () => {
      cancelled = true;
    };
  }, [pathname, router]);

  return null;
}
