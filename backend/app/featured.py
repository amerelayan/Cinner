import asyncio
import logging
import random
import time

from app.tmdb import ensure_movies_cached_bulk, fetch_movie_basic, refill_missing_ratings

logger = logging.getLogger(__name__)

# A curated pool of ~100 iconic, widely-recognizable movies spanning multiple decades
# and genres, used to populate the homepage's floating poster wall. IDs verified
# directly against the TMDB API (title + release year cross-checked) rather than
# assumed, to avoid picking the wrong entry (e.g. a remake or unrelated movie).
FEATURED_MOVIE_IDS = [
    238, 155, 680, 550, 27205, 157336, 769, 13, 278, 603,
    807, 103, 111, 274, 62, 539, 578, 597, 105, 120,
    98, 857, 424, 497, 1422, 1359, 1124, 68718, 106646, 500,
    629, 28, 348, 679, 78, 280, 1366, 489, 244786, 37165,
    38, 6977, 37799, 949, 524, 510, 14, 694, 289, 423,
    11, 1891, 1892, 329, 601, 85, 8587, 862, 12, 14160,
    10681, 129, 12477, 496243, 313369, 194, 598, 490132, 389, 1585,
    872, 239, 213, 426, 567, 829, 185, 600, 792, 197,
    745, 77, 115, 275, 7345, 16869, 24, 466272, 475557, 299534,
    24428, 1726, 284054, 419430, 376867, 399055, 354912, 150540, 2062, 9806,
]

_pool_cache: list[dict] | None = None
# Kept so the running task is not garbage-collected.
_enrich_task: asyncio.Task | None = None
_enriched_at = 0.0
_pool_lock = asyncio.Lock()

# How often to look again for IMDb ratings that were unavailable earlier.
ENRICH_RETRY_SECONDS = 3600

# Below this, a fetch attempt is treated as failed rather than cached — a
# transient TMDB error (rate limit, network blip) hitting most of the ~100
# concurrent calls would otherwise get permanently cached as a near-empty
# pool for the rest of the process's lifetime, with no way to recover short
# of a restart.
MIN_VIABLE_POOL_SIZE = 20


async def get_featured_pool(db_pool) -> list[dict]:
    """Fetch (once) and cache in-memory the display info for the featured pool.

    This is a static, hand-curated list of classics that essentially never changes,
    so a simple process-lifetime in-memory cache avoids repeated TMDB calls. IMDb
    ratings come from the movies table, see _enrich_with_imdb_ratings.
    """
    global _pool_cache
    if _pool_cache is not None:
        _start_enriching_if_needed(db_pool)
        return _pool_cache

    async with _pool_lock:
        if _pool_cache is not None:
            return _pool_cache

        # Fetched concurrently rather than one-by-one — sequentially awaiting ~100
        # TMDB calls took upwards of 9 seconds on a cold cache, which is exactly
        # the delay a visitor would see before the homepage's posters appear.
        results = await asyncio.gather(
            *(fetch_movie_basic(tmdb_id) for tmdb_id in FEATURED_MOVIE_IDS),
            return_exceptions=True,
        )
        movies = [r for r in results if not isinstance(r, Exception)]
        if len(movies) < MIN_VIABLE_POOL_SIZE:
            return movies

        # The homepage never waits for ratings. TMDB's own rating is shown
        # first, and a background task fills in the IMDb ones by updating
        # these same dicts in place.
        for movie in movies:
            movie["imdb_rating"] = None

        _pool_cache = movies
        _start_enriching_if_needed(db_pool)
        return _pool_cache


def _start_enriching_if_needed(db_pool) -> None:
    global _enrich_task, _enriched_at
    if all(movie["imdb_rating"] is not None for movie in _pool_cache):
        return
    if _enrich_task is not None and time.monotonic() - _enriched_at < ENRICH_RETRY_SECONDS:
        return
    _enriched_at = time.monotonic()
    _enrich_task = asyncio.create_task(_enrich_with_imdb_ratings(db_pool, _pool_cache))


async def _enrich_with_imdb_ratings(db_pool, movies: list[dict]) -> None:
    """Reads the ratings from our own database. Only movies not saved yet, or
    saved without a rating, cost an OMDb request, so a server restart doesn't
    spend ~100 of the day's requests again."""
    try:
        ids = [movie["tmdb_id"] for movie in movies]
        await ensure_movies_cached_bulk(db_pool, ids)
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, imdb_id, imdb_rating, rotten_tomatoes_rating
                FROM public.movies WHERE id = ANY($1::int[])
                """,
                ids,
            )
            saved = [dict(row) for row in rows]
            await refill_missing_ratings(conn, saved)
    except Exception:
        logger.exception("Could not load IMDb ratings for the homepage")
        return

    ratings = {row["id"]: row["imdb_rating"] for row in saved}
    for movie in movies:
        rating = ratings.get(movie["tmdb_id"])
        movie["imdb_rating"] = float(rating) if rating is not None else None


def pick_random_featured(pool: list[dict], count: int) -> list[dict]:
    return random.sample(pool, min(count, len(pool)))
