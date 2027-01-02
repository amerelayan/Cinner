"""What a user's taste-quiz answers say about a movie: the eras and languages
on offer, and the two checks that rule movies out. Everything here accepts a
profile without these answers (skipped, or an older account) and then has no
opinion.
"""

from datetime import date

# Answer -> (first year, last year). None means open-ended. Together they cover
# every year, so no movie is left without an answer that includes it.
ERAS: dict[str, tuple[int | None, int | None]] = {
    "classics": (None, 1979),
    "80s_90s": (1980, 1999),
    "2000s": (2000, 2009),
    "recent": (2010, None),
}

# The decades each answer stands for in a movie vector (see vectorize.ERA_CENTERS).
ERA_YEARS: dict[str, list[int]] = {
    "classics": [1955, 1965, 1975],
    "80s_90s": [1985, 1995],
    "2000s": [2005],
    "recent": [2015, 2025],
}

LANGUAGE_NAMES = {
    "en": "English", "ar": "Arabic", "he": "Hebrew", "ko": "Korean", "ja": "Japanese",
    "fr": "French", "es": "Spanish", "hi": "Hindi", "zh": "Chinese", "de": "German",
    "it": "Italian",
}

# TMDB files Cantonese movies under its own code, "cn".
TMDB_LANGUAGE_CODES = {"zh": ["zh", "cn"]}


def normalize_language(language: str | None) -> str | None:
    return "zh" if language == "cn" else language


def eras_to_date_range(eras: list[str] | None) -> tuple[str | None, str | None]:
    """The span from the oldest to the newest chosen era. Choosing classics and
    recent leaves the years between in the span; the taste vector ranks those lower."""
    if not eras:
        return None, None
    starts, ends = zip(*(ERAS[era] for era in eras))
    return (
        None if None in starts else date(min(starts), 1, 1).isoformat(),
        None if None in ends else date(max(ends), 12, 31).isoformat(),
    )


def avoided_genres_in(movie: dict, profile: dict | None) -> list[str]:
    avoided = set((profile or {}).get("avoided_genres") or [])
    return sorted(avoided & set(movie.get("genres") or []))


def in_an_unwatched_language(movie: dict, profile: dict | None) -> bool:
    watched = (profile or {}).get("preferred_languages")
    language = normalize_language(movie.get("language"))
    # "xx" is TMDB's code for a movie without dialogue.
    return bool(watched) and language not in (None, "xx") and language not in watched


def fits_answers(movie: dict, profile: dict | None) -> bool:
    """False for movies that should never be recommended to this person."""
    return not avoided_genres_in(movie, profile) and not in_an_unwatched_language(movie, profile)
