import { API_BASE_URL } from "@/lib/api";

export const USERNAME_RULES = "3-20 characters: letters, numbers and underscores only.";
export const USERNAME_PATTERN = "[A-Za-z0-9_]{3,20}";

// Supabase needs an email for a password login, so each username gets one that can never
// receive mail (".invalid" is a reserved ending). Supabase keeps emails unique, which also
// makes usernames unique whatever their capital letters. Keep in step with backend/app/main.py.
const LOGIN_EMAIL_SUFFIX = "@users.cinner.invalid";

export function loginEmail(username: string) {
  return username.trim().toLowerCase() + LOGIN_EMAIL_SUFFIX;
}

/** The name this login belongs to, or null for older accounts that use a real email. */
export function loginName(email: string | undefined): string | null {
  return email?.endsWith(LOGIN_EMAIL_SUFFIX) ? email.slice(0, -LOGIN_EMAIL_SUFFIX.length) : null;
}

const HAS_PROFILE_KEY = "cinner:has-profile";
const AUTH_PAGES = ["/login", "/signup", "/choose-username"];

export function isAuthPage(path: string) {
  return AUTH_PAGES.includes(path.split(/[?#]/)[0]);
}

/** Only same-site paths are accepted, so `next` can't redirect off Cinner. */
export function safeNextPath(next: string | null): string | null {
  if (!next || !next.startsWith("/")) return null;
  try {
    // Resolved the way the browser would, which catches "//evil.com" and "/\evil.com".
    const url = new URL(next, window.location.origin);
    if (url.origin !== window.location.origin) return null;
    const path = url.pathname + url.search + url.hash;
    return path.startsWith("//") || isAuthPage(path) ? null : path;
  } catch {
    return null;
  }
}

export function nextFromUrl(): string | null {
  return safeNextPath(new URLSearchParams(window.location.search).get("next"));
}

// sessionStorage throws when storage is blocked; none of these uses are essential.
function readSession(key: string): string | null {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeSession(key: string, value: string | null) {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch {}
}

export function knownToHaveProfile(userId: string) {
  return readSession(HAS_PROFILE_KEY) === userId;
}

export function rememberHasProfile(userId: string | null) {
  writeSession(HAS_PROFILE_KEY, userId);
}

export function chooseUsernamePath(next: string | null) {
  return next ? `/choose-username?next=${encodeURIComponent(next)}` : "/choose-username";
}

/** The text of an API error, or the fallback when the body isn't a plain message. */
export async function errorDetail(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : fallback;
}

/** Where a freshly logged-in user goes: pick a username, finish onboarding, or carry on. */
export async function postLoginPath(accessToken: string, next: string | null): Promise<string> {
  const headers = { Authorization: `Bearer ${accessToken}` };
  const [favRes, profRes] = await Promise.all([
    fetch(`${API_BASE_URL}/favorites`, { headers }),
    fetch(`${API_BASE_URL}/profile`, { headers }),
  ]);
  if (profRes.status === 404) return chooseUsernamePath(next);
  if (!favRes.ok || !profRes.ok) throw new Error("Could not load the account");

  const { favorites } = await favRes.json();
  const profile = await profRes.json();
  const onboardingComplete =
    favorites.length === 5 &&
    profile.preferred_genres !== null &&
    profile.preferred_movie_age !== null &&
    profile.prefers_imdb_top_250 !== null;
  return onboardingComplete ? (next ?? "/profile") : "/onboarding";
}
