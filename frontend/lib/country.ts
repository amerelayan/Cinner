const STORAGE_KEY = "cinner:watch-country";
const FALLBACK = "US";
const LOOKUP_TIMEOUT_MS = 2000;

// Countries JustWatch covers. The picker also adds whichever country is
// selected, so a visitor from anywhere else still sees their own.
const COUNTRY_CODES =
  "AD AE AG AL AR AT AU AZ BA BB BE BF BG BH BM BO BR BS BY BZ CA CD CH CI CL CM CO CR CU CV CY CZ DE DK DO DZ EC EE EG ES FI FJ FR GB GF GG GH GI GP GQ GR GT GY HK HN HR HU ID IE IL IN IQ IS IT JM JO JP KE KR KW LB LC LI LT LU LV LY MA MC MD ME MG MK ML MT MU MW MX MY MZ NE NG NI NL NO NZ OM PA PE PF PG PH PK PL PS PT PY QA RO RS RU SA SC SE SG SI SK SM SN SV TC TD TH TN TR TT TW TZ UA UG US UY VA VE XK YE ZA ZM ZW".split(
    " ",
  );

const names = new Intl.DisplayNames(["en"], { type: "region", fallback: "code" });

export function countryName(code: string): string {
  return names.of(code) ?? code;
}

export function countryOptions(selected: string): { code: string; name: string }[] {
  return Array.from(new Set([...COUNTRY_CODES, selected]))
    .map((code) => ({ code, name: countryName(code) }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function isCountryCode(value: unknown): value is string {
  return typeof value === "string" && /^[A-Z]{2}$/.test(value);
}

export function rememberCountry(code: string) {
  try {
    localStorage.setItem(STORAGE_KEY, code);
  } catch {
    // Storage blocked (private mode etc.): the choice lasts for this page only.
  }
}

function rememberedCountry(): string | null {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return isCountryCode(saved) ? saved : null;
  } catch {
    return null;
  }
}

function browserRegion(): string | null {
  for (const language of navigator.languages ?? []) {
    try {
      const region = new Intl.Locale(language).region;
      if (isCountryCode(region)) return region;
    } catch {
      // Malformed language tag: try the next one.
    }
  }
  return null;
}

/** The visitor's own earlier choice, else where they are, else their browser's region. */
export async function detectCountry(): Promise<string> {
  const remembered = rememberedCountry();
  if (remembered) return remembered;
  try {
    const res = await fetch("/api/country", { signal: AbortSignal.timeout(LOOKUP_TIMEOUT_MS) });
    const { country } = await res.json();
    if (isCountryCode(country)) return country;
  } catch {
    // Slow or unavailable: fall through to the browser's own settings.
  }
  return browserRegion() ?? FALLBACK;
}
