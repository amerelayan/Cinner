"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabaseClient";
import FilmReelIcon from "@/components/FilmReelIcon";
import { useAuthPrompt, type AuthFeature } from "@/components/AuthPrompt";

const BUTTON_FONT = "font-display tracking-[0.1em]";
const NAV_LINK =
  "relative pb-1 transition-colors hover:text-foreground after:absolute after:bottom-0 after:left-0 after:h-[2px] after:w-0 after:bg-accent after:transition-all after:duration-300 hover:after:w-full";
// The two pages members open most, kept out of the menu on phones.
const PHONE_LINK =
  "whitespace-nowrap px-1.5 py-3 font-display text-xs tracking-wide text-muted transition-colors hover:text-foreground md:hidden";

export default function NavBar() {
  const [loggedIn, setLoggedIn] = useState<boolean | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const promptAuth = useAuthPrompt();

  // Logged-out visitors still see members-only links; clicking one explains
  // what signing up unlocks instead of navigating to an empty page.
  function gate(feature: AuthFeature) {
    return (e: React.MouseEvent) => {
      setMenuOpen(false);
      if (loggedIn === false) {
        e.preventDefault();
        promptAuth(feature);
      }
    };
  }

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setLoggedIn(!!data.session));
    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      setLoggedIn(!!session);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  async function handleLogout() {
    await supabase.auth.signOut();
    window.location.href = "/";
  }

  return (
    <header className="sticky top-0 z-50 border-b border-border bg-background/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 max-md:py-1.5 sm:px-6">
        <Link href="/" className="flex items-center gap-2" style={{ color: "#e0262e" }}>
          <FilmReelIcon className="h-5 w-5 max-[359px]:hidden" />
          <span className="font-display text-xl tracking-[0.15em] max-[359px]:text-base">CINNER</span>
        </Link>

        <nav className="hidden items-center gap-4 font-display text-[13px] tracking-wide text-muted md:flex lg:gap-6">
          <Link href="/search" className={NAV_LINK}>
            MOVIES
          </Link>
          <Link href="/pick-for-me" className={NAV_LINK}>
            PICK FOR ME
          </Link>
          <Link href="/for-you" className={NAV_LINK} onClick={gate("for-you")}>
            FOR YOU
          </Link>
          <Link href="/profile" className={NAV_LINK} onClick={gate("profile")}>
            PROFILE
          </Link>
        </nav>

        <div className="flex items-center gap-2 max-[359px]:gap-1 sm:gap-3">
          {loggedIn === true && (
            <>
              <Link href="/for-you" className={PHONE_LINK}>
                FOR YOU
              </Link>
              <Link href="/profile" className={PHONE_LINK}>
                PROFILE
              </Link>
              <button
                onClick={handleLogout}
                className={`rounded border border-border whitespace-nowrap px-4 py-1.5 text-sm text-foreground transition-colors hover:border-accent max-md:hidden ${BUTTON_FONT}`}
              >
                LOG OUT
              </button>
            </>
          )}
          {loggedIn === false && (
            <>
              <Link
                href="/login"
                className={`rounded border border-border whitespace-nowrap px-2.5 py-1.5 text-xs max-[359px]:px-2 sm:px-4 sm:text-sm text-foreground transition-colors hover:border-accent ${BUTTON_FONT}`}
              >
                LOG IN
              </Link>
              <Link
                href="/signup"
                className={`rounded bg-accent whitespace-nowrap px-2.5 py-1.5 text-xs max-[359px]:px-2 sm:px-4 sm:text-sm text-white transition-colors hover:bg-accent-hover ${BUTTON_FONT}`}
              >
                SIGN UP
              </Link>
            </>
          )}

          <button
            onClick={() => setMenuOpen((open) => !open)}
            aria-label="Toggle menu"
            aria-expanded={menuOpen}
            className="-mr-2 flex h-11 w-10 items-center justify-center text-muted transition-colors hover:text-foreground md:hidden"
          >
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              {menuOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
            </svg>
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav className="flex flex-col border-t border-border px-4 py-1.5 font-display text-[13px] tracking-wide text-muted md:hidden">
          <Link href="/search" className="py-3" onClick={() => setMenuOpen(false)}>
            MOVIES
          </Link>
          <Link href="/pick-for-me" className="py-3" onClick={() => setMenuOpen(false)}>
            PICK FOR ME
          </Link>
          {loggedIn === false && (
            <Link href="/for-you" className="py-3" onClick={gate("for-you")}>
              FOR YOU
            </Link>
          )}
          {loggedIn === false && (
            <Link href="/profile" className="py-3" onClick={gate("profile")}>
              PROFILE
            </Link>
          )}
          {loggedIn === true && (
            <button onClick={handleLogout} className="py-3 text-left">
              LOG OUT
            </button>
          )}
        </nav>
      )}
    </header>
  );
}
