import logging
import os
import time

import httpx

logger = logging.getLogger(__name__)

OMDB_API_KEY = os.environ.get("OMDB_API_KEY")
OMDB_BASE_URL = "http://www.omdbapi.com/"

# Neither IMDb nor Rotten Tomatoes offer a public API, so OMDb (a free-tier
# service that legitimately licenses and re-serves both) is the practical
# source for real scores here, rather than the placeholder nulls the movies
# table shipped with.
_client: httpx.AsyncClient | None = None

EMPTY_RATINGS = {"imdb_rating": None, "rotten_tomatoes_rating": None}

# The free key allows about 1,000 requests a day. Every answer, including "no
# rating for this title", is remembered for a day so repeat views are free.
ANSWER_TTL_SECONDS = 24 * 3600
MAX_REMEMBERED_ANSWERS = 5000
_answers: dict[str, tuple[float, dict]] = {}

# After a failure, stop asking for a while rather than making every page wait
# for another one. OMDb answers 401 once the daily limit is used up.
LIMIT_PAUSE_SECONDS = 30 * 60
ERROR_PAUSE_SECONDS = 60
_paused_until = 0.0


class OmdbUnavailableError(Exception):
    """OMDb could not be asked, which is different from it having no rating."""


def _pause(seconds: float, reason: str) -> OmdbUnavailableError:
    global _paused_until
    _paused_until = max(_paused_until, time.monotonic() + seconds)
    # Never log the httpx error itself: its text contains the URL with the API key.
    logger.warning("OMDb unavailable (%s), pausing for %d seconds", reason, seconds)
    return OmdbUnavailableError(reason)


def _remember(imdb_id: str, ratings: dict) -> None:
    _answers.pop(imdb_id, None)
    if len(_answers) >= MAX_REMEMBERED_ANSWERS:
        del _answers[next(iter(_answers))]
    _answers[imdb_id] = (time.monotonic(), ratings)


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, pool=15.0))
    return _client


def _parse_rotten_tomatoes(ratings: list[dict]) -> float | None:
    for entry in ratings:
        if entry.get("Source") == "Rotten Tomatoes":
            value = entry.get("Value", "")
            if value.endswith("%"):
                try:
                    return float(value[:-1])
                except ValueError:
                    return None
    return None


async def fetch_ratings(imdb_id: str | None) -> dict:
    """Real IMDb and Rotten Tomatoes scores for one title, looked up by IMDb
    ID (cross-referenced from TMDB's own `imdb_id` field) rather than title
    and year — title matching is ambiguous for remakes and identically-titled
    films, an ID lookup isn't.

    Raises OmdbUnavailableError when OMDb can't be asked right now. Most
    callers want fetch_ratings_or_empty instead."""
    if not imdb_id:
        return dict(EMPTY_RATINGS)

    remembered = _answers.get(imdb_id)
    if remembered and time.monotonic() - remembered[0] < ANSWER_TTL_SECONDS:
        return dict(remembered[1])

    if not OMDB_API_KEY:
        raise OmdbUnavailableError("no API key")
    if time.monotonic() < _paused_until:
        raise OmdbUnavailableError("paused")

    try:
        response = await _get_client().get(
            OMDB_BASE_URL, params={"i": imdb_id, "apikey": OMDB_API_KEY}
        )
    except httpx.RequestError as error:
        raise _pause(ERROR_PAUSE_SECONDS, type(error).__name__) from None
    if response.status_code in (401, 403, 429):
        raise _pause(LIMIT_PAUSE_SECONDS, f"HTTP {response.status_code}")
    if response.status_code != 200:
        raise _pause(ERROR_PAUSE_SECONDS, f"HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        raise _pause(ERROR_PAUSE_SECONDS, "invalid JSON") from None

    if data.get("Response") != "True":
        if "limit" in (data.get("Error") or "").lower():
            raise _pause(LIMIT_PAUSE_SECONDS, "request limit")
        _remember(imdb_id, EMPTY_RATINGS)
        return dict(EMPTY_RATINGS)

    imdb_rating = None
    raw_imdb_rating = data.get("imdbRating")
    if raw_imdb_rating and raw_imdb_rating != "N/A":
        try:
            imdb_rating = float(raw_imdb_rating)
        except ValueError:
            imdb_rating = None

    ratings = {
        "imdb_rating": imdb_rating,
        "rotten_tomatoes_rating": _parse_rotten_tomatoes(data.get("Ratings") or []),
    }
    _remember(imdb_id, ratings)
    return dict(ratings)


async def fetch_ratings_or_empty(imdb_id: str | None) -> dict:
    """Ratings are nice to have, so a movie must never fail to open or save
    because OMDb is down or over its limit."""
    try:
        return await fetch_ratings(imdb_id)
    except OmdbUnavailableError:
        return dict(EMPTY_RATINGS)
