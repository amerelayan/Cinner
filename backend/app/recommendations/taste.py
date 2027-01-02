"""Builds a user's "taste vector" — a point in the same space
movies live in (see vectorize.py), but representing what this person tends to
like, so any movie's vector can be compared directly against it.

Built from everything they've told us, weighted by how strong a signal each
source is:
    ratings              weight about -1..1  (how far above or below
                                         this person's usual rating it is, so
                                         a bad rating pulls the taste vector
                                         away from that movie's features, not
                                         just less toward them)
    favorites            weight  1.0   (picked on purpose, no ambiguity),
                                         including every movie they said
                                         they love in the taste quiz
    watched (unrated)    weight  0.3   (finished it — a mild positive signal)
    watchlist            weight  0.15  (interested, but unconfirmed)
    quiz answers         weight  2.0   (their stated genres, eras and
                                         languages, encoded as a synthetic
                                         "movie" in the same vector space)

A movie that shows up in more than one of these — e.g. both favorited and
separately rated — only counts once, via whichever is the strongest signal
(rating beats favorite beats watched beats watchlist), so conflicting
signals about the same movie can't double-count.

gather_user_taste() is the one entry point this module is meant to be used
through: it fetches everything above in 3 database round trips total rather
than the 8 an earlier version needed (a separate query per table, plus a
second, overlapping fetch for the ratings used to train the predicted-rating
model). Each round trip to a remote database has real, compounding latency,
so this mattered more than the vector math itself once measured.
"""

from datetime import date

import numpy as np

from app.recommendations.answers import ERA_YEARS
from app.recommendations.score import RatedMovie, quality_anchor
from app.recommendations.vectorize import VECTOR_DIMS, combine_blocks, vectorize_movie

FAVORITE_WEIGHT = 1.0
WATCHED_WEIGHT = 0.3
WATCHLIST_WEIGHT = 0.15
# Direct answers are worth two favorites: enough to matter next to the handful of
# movies a new user picks, and soon outweighed once they rate and save more.
PREFERENCE_WEIGHT = 2.0

# Accounts made before the taste quiz answered a different era question. This
# maps it onto a typical release year. "no_preference" is left out entirely
# rather than mapped to a mid-point, since it's a statement of indifference, not a preference for medium-aged movies.
ERA_TO_YEARS_AGO = {
    "new": 0,
    "last_5_years": 3,
    "last_10_years": 5,
    "last_20_years": 10,
    "25_plus_years": 40,
}

# What "a typical rating" means before someone has rated much: people mostly
# rate movies they chose to watch, so the average sits near 7, not 5.5. It
# counts as 3 imaginary ratings, and their own average soon takes over.
TYPICAL_RATING = 7.0
TYPICAL_RATING_STRENGTH = 3


def _usual_rating(ratings: list[float]) -> float:
    return (sum(ratings) + TYPICAL_RATING_STRENGTH * TYPICAL_RATING) / (
        len(ratings) + TYPICAL_RATING_STRENGTH
    )


def _rating_weight(rating: float, usual_rating: float = TYPICAL_RATING) -> float:
    """How strongly a rating pulls taste toward (+) or away from (-) a movie,
    relative to how this person usually rates: a 7 is praise from someone who
    averages 5, and a complaint from someone who averages 9."""
    return (rating - usual_rating) / 4.5


def _encode_preferences(profile: dict) -> np.ndarray:
    """Turns the quiz answers into a vector in the same space as a real
    movie, so they blend into the taste vector like any other signal, just
    with their own weight."""
    years = [year for era in profile.get("preferred_eras") or [] for year in ERA_YEARS[era]]
    years_ago = ERA_TO_YEARS_AGO.get(profile.get("preferred_movie_age"))
    if profile.get("preferred_eras") is None and years_ago is not None:
        years = [date.today().year - years_ago]
    return combine_blocks(
        genres=profile.get("preferred_genres"),
        languages=profile.get("preferred_languages"),
        years=years,
    )


async def fetch_profile(conn, user_id: str) -> dict | None:
    """Selects * so that the app keeps working, just without the quiz answers,
    if it is deployed before sql/taste_quiz.sql has been run."""
    row = await conn.fetchrow("SELECT * FROM public.profiles WHERE id = $1", user_id)
    return dict(row) if row else None


def add_loved_movies(interactions: dict, profile: dict | None) -> None:
    """Movies loved in the taste quiz count as favorites. The profile page shows
    only five, but the rest say just as much about someone's taste."""
    interactions["favorites"] |= set((profile or {}).get("loved_movie_ids") or [])


async def _fetch_user_interactions(conn, user_id: str) -> dict:
    """Every table a taste profile draws from, in one round trip instead of
    four, tagged by source so the caller can split them back apart."""
    rows = await conn.fetch(
        """
        SELECT movie_id, 'favorite' AS source, NULL::numeric AS rating
            FROM public.favorites WHERE user_id = $1
        UNION ALL
        SELECT movie_id, 'rating' AS source, rating
            FROM public.ratings WHERE user_id = $1
        UNION ALL
        SELECT movie_id, 'watched' AS source, NULL
            FROM public.watched WHERE user_id = $1
        UNION ALL
        SELECT movie_id, 'watchlist' AS source, NULL
            FROM public.watchlist WHERE user_id = $1
        """,
        user_id,
    )
    return {
        "favorites": {r["movie_id"] for r in rows if r["source"] == "favorite"},
        "ratings": {r["movie_id"]: float(r["rating"]) for r in rows if r["source"] == "rating"},
        "watched": {r["movie_id"] for r in rows if r["source"] == "watched"},
        "watchlist": {r["movie_id"] for r in rows if r["source"] == "watchlist"},
    }


def _build_taste_vector(
    interactions: dict,
    movie_vectors: dict[int, np.ndarray],
    profile: dict | None,
) -> np.ndarray:
    weighted_vectors: list[tuple[np.ndarray, float]] = []
    rated_ids = set(interactions["ratings"])
    usual_rating = _usual_rating(list(interactions["ratings"].values()))

    for movie_id, rating in interactions["ratings"].items():
        if movie_id in movie_vectors:
            weighted_vectors.append((movie_vectors[movie_id], _rating_weight(rating, usual_rating)))

    for movie_id in interactions["favorites"] - rated_ids:
        if movie_id in movie_vectors:
            weighted_vectors.append((movie_vectors[movie_id], FAVORITE_WEIGHT))

    for movie_id in interactions["watched"] - rated_ids - interactions["favorites"]:
        if movie_id in movie_vectors:
            weighted_vectors.append((movie_vectors[movie_id], WATCHED_WEIGHT))

    for movie_id in (
        interactions["watchlist"] - rated_ids - interactions["favorites"] - interactions["watched"]
    ):
        if movie_id in movie_vectors:
            weighted_vectors.append((movie_vectors[movie_id], WATCHLIST_WEIGHT))

    if profile is not None:
        weighted_vectors.append((_encode_preferences(profile), PREFERENCE_WEIGHT))

    if not weighted_vectors:
        return np.zeros(VECTOR_DIMS)

    total = np.zeros(VECTOR_DIMS)
    weight_sum = 0.0
    for vector, weight in weighted_vectors:
        total += weight * vector
        weight_sum += abs(weight)

    return total / weight_sum if weight_sum > 0 else total


async def gather_user_taste(
    conn, user_id: str
) -> tuple[np.ndarray, list[RatedMovie], dict | None]:
    """Everything a match calculation needs about a user: their taste vector,
    the rated movies used to train the predicted-rating model, and their raw
    profile (reused for match-reason explanations) — built from one shared fetch instead of three separate, overlapping ones
    that each queried the profile and/or ratings and movies on their own."""
    profile = await fetch_profile(conn, user_id)
    interactions = await _fetch_user_interactions(conn, user_id)
    add_loved_movies(interactions, profile)

    all_ids = (
        interactions["favorites"]
        | set(interactions["ratings"])
        | interactions["watched"]
        | interactions["watchlist"]
    )
    movie_vectors: dict[int, np.ndarray] = {}
    quality_by_id: dict[int, float] = {}
    if all_ids:
        rows = await conn.fetch(
            """
            SELECT id, genres, main_cast, director, language, release_date,
                   runtime_minutes, vote_count, popularity, tmdb_rating, imdb_rating, keywords
            FROM public.movies WHERE id = ANY($1::int[])
            """,
            list(all_ids),
        )
        movie_vectors = {r["id"]: vectorize_movie(dict(r)) for r in rows}
        quality_by_id = {r["id"]: quality_anchor(dict(r)) for r in rows}

    taste_vector = _build_taste_vector(interactions, movie_vectors, profile)
    rated_movies = [
        RatedMovie(movie_vectors[movie_id], rating, quality_by_id[movie_id])
        for movie_id, rating in interactions["ratings"].items()
        if movie_id in movie_vectors
    ]

    return taste_vector, rated_movies, profile


async def get_reference_movies(conn, user_id: str, loved_ids: list[int]) -> list[dict]:
    """Favorites, movies loved in the taste quiz and highly-rated movies (8+), used to explain a match in
    terms of real overlap — "also directed by...", "also stars..."."""
    rows = await conn.fetch(
        """
        SELECT DISTINCT m.title, m.director, m.main_cast
        FROM public.movies m
        WHERE m.id = ANY($2::int[]) OR m.id IN (
            SELECT movie_id FROM public.favorites WHERE user_id = $1
            UNION
            SELECT movie_id FROM public.ratings WHERE user_id = $1 AND rating >= 8
        )
        """,
        user_id,
        loved_ids,
    )
    return [dict(r) for r in rows]
