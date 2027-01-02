"""The taste quiz new users get after signing up: which movies to offer, and
saving the answers. Any question can be skipped, which stores NULL for it.
"""

import asyncio
import logging
import random
from itertools import chain, zip_longest

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator, model_validator

from app.auth import get_current_user
from app.featured import get_featured_pool
from app.movie_lists import _CachedList
from app.recommendations.answers import ERAS, LANGUAGE_NAMES
from app.recommendations.taste import fetch_profile
from app.tmdb import (
    GENRE_NAME_TO_TMDB_ID,
    VALID_GENRES,
    ensure_movies_cached_bulk,
    fetch_discover_by_genres,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/taste-quiz")

MAX_LOVED_MOVIES = 30
MAX_GENRES = 5
PROFILE_FAVORITES = 5
# TMDB's "TV Movie" says how a movie was released, not what it is like.
QUIZ_GENRES = [g for g in VALID_GENRES if g != "TV Movie"]

RECENT_FROM = "2015-01-01"
# The most-voted recent movies are mostly superhero sequels, which say little about
# anyone's taste. So each genre gets its own few, and action movies count only as action.
RECENT_GENRES = [
    "Drama", "Comedy", "Action", "Horror", "Romance", "Science Fiction", "Animation", "Thriller",
    "Mystery", "Crime", "Fantasy", "Family", "Music", "History", "War",
]
RECENT_PER_GENRE = 4
MOVIES_PER_LANGUAGE = 6


def needs_quiz(profile: dict) -> bool:
    """Asked once. Accounts that answered the older questions are left alone, and so
    is everyone while sql/taste_quiz.sql hasn't been run, since nothing could be saved."""
    return (
        "taste_quiz_at" in profile
        and profile["taste_quiz_at"] is None
        and profile["preferred_genres"] is None
    )


def take_turns(lists: list[list[dict]], per_list: int) -> list[dict]:
    """One movie from each list in turn. A movie in several lists goes to the first,
    and the others move on to their next one."""
    taken: dict[int, dict] = {}
    queues = [iter(movies) for movies in lists]
    for _ in range(per_list):
        for queue in queues:
            movie = next((m for m in queue if m["tmdb_id"] not in taken), None)
            if movie:
                taken[movie["tmdb_id"]] = movie
    return list(taken.values())


async def _fetch_recent_and_world() -> list[list[dict]]:
    """Newer hits of every kind, then well-known movies in each other language on offer. The
    homepage's list of classics alone would tell us little about either."""
    action = GENRE_NAME_TO_TMDB_ID["Action"]
    lists = await asyncio.gather(
        *(
            fetch_discover_by_genres(
                [GENRE_NAME_TO_TMDB_ID[genre]],
                release_date_gte=RECENT_FROM,
                sort_by="vote_count.desc",
                without_genre_id=None if genre == "Action" else action,
            )
            for genre in RECENT_GENRES
        ),
        *(
            fetch_discover_by_genres(
                [], vote_count_gte=20, sort_by="vote_count.desc", languages=[code]
            )
            for code in LANGUAGE_NAMES
            if code != "en"
        ),
    )
    recent = take_turns(lists[: len(RECENT_GENRES)], RECENT_PER_GENRE)
    world = take_turns(lists[len(RECENT_GENRES) :], MOVIES_PER_LANGUAGE)
    if not recent and not world:
        raise HTTPException(status_code=502, detail="TMDB is currently unavailable")
    return [recent, world]


_recent_and_world = _CachedList(_fetch_recent_and_world)


def mix(classics: list[dict], recent: list[dict], world: list[dict]) -> list[dict]:
    """Two classics, two recent hits, one from elsewhere, and so on, without repeats."""
    rows = zip_longest(classics[::2], recent[::2], world, classics[1::2], recent[1::2])
    unique = {m["tmdb_id"]: m for m in chain.from_iterable(rows) if m and m["poster_path"]}
    return [
        {key: m[key] for key in ("tmdb_id", "title", "release_date", "poster_path")}
        for m in unique.values()
    ]


@router.get("/options")
async def get_options(request: Request):
    classics = await get_featured_pool(request.app.state.pool)
    try:
        recent, world = await _recent_and_world.get()
    except HTTPException:
        recent, world = [], []  # the classics are enough to answer the question
    return {
        "movies": mix(random.sample(classics, len(classics)), recent, world),
        "genres": QUIZ_GENRES,
        "languages": [{"value": code, "label": name} for code, name in LANGUAGE_NAMES.items()],
    }


class TasteAnswers(BaseModel):
    """None means skipped. An empty list means "any" for eras and languages, and
    "nothing" for avoided genres."""

    loved_movie_ids: list[int] | None = None
    genres: list[str] | None = None
    avoided_genres: list[str] | None = None
    eras: list[str] | None = None
    languages: list[str] | None = None

    @field_validator("loved_movie_ids", "genres", "avoided_genres", "eras", "languages")
    @classmethod
    def drop_repeats(cls, value: list | None) -> list | None:
        return None if value is None else list(dict.fromkeys(value))

    @model_validator(mode="after")
    def validate_answers(self):
        for name, allowed in (
            ("genres", QUIZ_GENRES),
            ("avoided_genres", QUIZ_GENRES),
            ("eras", ERAS),
            ("languages", LANGUAGE_NAMES),
        ):
            invalid = [v for v in getattr(self, name) or [] if v not in allowed]
            if invalid:
                raise ValueError(f"invalid {name}: {invalid}")
        if len(self.genres or []) > MAX_GENRES:
            raise ValueError(f"pick at most {MAX_GENRES} genres")
        if set(self.genres or []) & set(self.avoided_genres or []):
            raise ValueError("a genre can't be both enjoyed and avoided")
        ids = self.loved_movie_ids or []
        if len(ids) > MAX_LOVED_MOVIES:
            raise ValueError(f"pick at most {MAX_LOVED_MOVIES} movies")
        if any(not 0 < i < 2**31 for i in ids):
            raise ValueError("invalid movie id")
        return self


@router.get("/answers")
async def get_answers(request: Request, user: dict = Depends(get_current_user)):
    """The saved answers, so the quiz can be opened again to change them."""
    async with request.app.state.pool.acquire() as conn:
        profile = await fetch_profile(conn, user["sub"])
        if profile is None:
            raise HTTPException(status_code=404, detail="Profile not found")
        loved_ids = profile.get("loved_movie_ids")
        rows = await conn.fetch(
            """
            SELECT id AS tmdb_id, title, release_date, poster_path
            FROM public.movies WHERE id = ANY($1::int[])
            """,
            loved_ids or [],
        )
    by_id = {row["tmdb_id"]: dict(row) for row in rows}
    return {
        "loved_movies": [by_id[i] for i in loved_ids or [] if i in by_id],
        # The older quiz had no limit and offered every genre.
        "genres": [g for g in profile["preferred_genres"] or [] if g in QUIZ_GENRES][:MAX_GENRES] or None,
        "avoided_genres": profile.get("avoided_genres"),
        "eras": profile.get("preferred_eras"),
        "languages": profile.get("preferred_languages"),
    }


@router.put("/answers", status_code=204)
async def save_answers(
    payload: TasteAnswers, request: Request, user: dict = Depends(get_current_user)
):
    user_id, pool = user["sub"], request.app.state.pool
    loved = payload.loved_movie_ids or []
    await ensure_movies_cached_bulk(pool, loved)

    try:
        async with pool.acquire() as conn, conn.transaction():
            known = {
                row["id"]
                for row in await conn.fetch("SELECT id FROM public.movies WHERE id = ANY($1::int[])", loved)
            }
            loved = [i for i in loved if i in known]
            if payload.loved_movie_ids and not loved:
                raise HTTPException(status_code=502, detail="TMDB is currently unavailable")

            # Locked, so a double click can't fill the favorites twice.
            profile = await conn.fetchrow(
                "SELECT taste_quiz_at FROM public.profiles WHERE id = $1 FOR UPDATE", user_id
            )
            if profile is None:
                raise HTTPException(status_code=404, detail="Profile not found")
            await conn.execute(
                """
                UPDATE public.profiles
                SET loved_movie_ids = $2, preferred_genres = $3, avoided_genres = $4,
                    preferred_eras = $5, preferred_languages = $6,
                    taste_quiz_at = now(), updated_at = now()
                WHERE id = $1
                """,
                user_id,
                None if payload.loved_movie_ids is None else loved,
                payload.genres or None,
                payload.avoided_genres,
                payload.eras,
                payload.languages,
            )
            # A movie they love is one they've seen, which also keeps it out of
            # their recommendations.
            await conn.execute(
                """
                INSERT INTO public.watched (user_id, movie_id)
                SELECT $1, unnest($2::int[]) ON CONFLICT DO NOTHING
                """,
                user_id,
                loved,
            )
            # The first time only, so that changing an answer later never puts back a
            # favorite they removed from their profile.
            if profile["taste_quiz_at"] is None:
                have = await conn.fetch(
                    "SELECT movie_id FROM public.favorites WHERE user_id = $1", user_id
                )
                have_ids = {row["movie_id"] for row in have}
                new = [i for i in loved if i not in have_ids][: max(0, PROFILE_FAVORITES - len(have_ids))]
                await conn.execute(
                    """
                    INSERT INTO public.favorites (user_id, movie_id, created_at)
                    SELECT $1, id, now() + place * interval '1 microsecond'
                    FROM unnest($2::int[]) WITH ORDINALITY AS picked (id, place)
                    ON CONFLICT DO NOTHING
                    """,
                    user_id,
                    new,
                )
    except asyncpg.UndefinedColumnError:
        logger.error("Taste answers can't be saved: run backend/sql/taste_quiz.sql")
        raise HTTPException(status_code=503, detail="Your answers can't be saved right now.")
