import json
import time
from collections import OrderedDict

from app.tmdb import TMDB_BASE_URL, MovieNotFoundError, _get_client, _headers

# Streaming rights change, so this data is only ever held in memory, and briefly —
# it is deliberately never written to the movies table.
_TTL_SECONDS = 3600
# Bounds memory use. What's kept is TMDB's raw response, which covers every
# country at once (so switching country costs no second TMDB request) and is far
# smaller as bytes than as parsed Python dicts.
_MAX_CACHED_MOVIES = 100
# Shorter than the shared client's default: this is an extra on the movie page.
_TIMEOUT_SECONDS = 5.0

# TMDB's offer types, in the order the movie page shows them.
OFFER_TYPES = ("flatrate", "free", "ads", "rent", "buy")

_cache: OrderedDict[int, tuple[float, bytes]] = OrderedDict()


async def _fetch_all_countries(tmdb_id: int) -> dict:
    cached = _cache.get(tmdb_id)
    if cached and time.monotonic() - cached[0] < _TTL_SECONDS:
        return json.loads(cached[1])

    response = await _get_client().get(
        f"{TMDB_BASE_URL}/movie/{tmdb_id}/watch/providers",
        headers=_headers(),
        timeout=_TIMEOUT_SECONDS,
    )
    if response.status_code == 404:
        raise MovieNotFoundError(f"TMDB movie {tmdb_id} not found")
    response.raise_for_status()
    results = response.json().get("results") or {}

    _cache[tmdb_id] = (time.monotonic(), json.dumps(results).encode())
    _cache.move_to_end(tmdb_id)
    while len(_cache) > _MAX_CACHED_MOVIES:
        _cache.popitem(last=False)
    return results


async def fetch_watch_providers(tmdb_id: int, country: str) -> dict:
    """Where one movie can be streamed, rented or bought in one country.

    The data is JustWatch's, served by TMDB, and TMDB's terms require JustWatch
    to be credited wherever it is shown. There are no deep links to the services
    themselves; `link` is TMDB's own page for the movie, which has them."""
    results = await _fetch_all_countries(tmdb_id)
    local = results.get(country) or {}

    return {
        "country": country,
        "link": local.get("link"),
        "offers": {
            offer_type: [
                {
                    "id": provider["provider_id"],
                    "name": provider["provider_name"],
                    "logo_path": provider.get("logo_path"),
                }
                for provider in sorted(
                    local.get(offer_type) or [], key=lambda p: p.get("display_priority", 999)
                )
            ]
            for offer_type in OFFER_TYPES
        },
    }
