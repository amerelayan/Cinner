"""Turns a user's taste vector and a candidate movie into two numbers people
actually care about — Match % and Predicted Rating — plus a short, honest
explanation of why.

    Match %            how likely this movie is to be a good pick for them:
                        how similar it is to what they like, plus how well
                        regarded it is in general
    Predicted Rating    the actual 1-10 score we think they'd give it: the
                        movie's worldwide rating, corrected for how generous
                        this person is and for what they in particular like
"""

from typing import NamedTuple

import numpy as np
from sklearn.linear_model import Ridge

from app.recommendations.answers import LANGUAGE_NAMES, avoided_genres_in, in_an_unwatched_language

MIN_RATINGS_FOR_REGRESSION = 5

# Ridge's built-in caution: higher means the personal model needs more evidence
# before it moves a prediction away from the movie's general reputation.
RIDGE_ALPHA = 1.0

# Same idea as IMDB's own weighted-rating formula: a movie's own worldwide
# score is only as trustworthy as the number of people who voted on it.
# QUALITY_PRIOR_VOTE_WEIGHT is "how many votes worth of trust" a neutral prior
# gets — a movie with far fewer votes than that gets pulled hard toward the
# prior; one with far more is trusted almost at face value.
QUALITY_PRIOR_MEAN = 6.5
QUALITY_PRIOR_VOTE_WEIGHT = 200.0


class RatedMovie(NamedTuple):
    vector: np.ndarray
    rating: float
    quality: float  # quality_anchor() of the movie


class RatingModel(NamedTuple):
    offset: float
    ridge: Ridge


def quality_anchor(movie: dict) -> float:
    """The movie's own worldwide reception, independent of any one user's
    taste. Prefers the real IMDb rating (via OMDb) when we have it, since it's
    a more widely-trusted "is this actually good" signal than TMDB's own —
    falling back to TMDB's rating for movies OMDb has no match for."""
    imdb_rating = movie.get("imdb_rating")
    rating = float(imdb_rating) if imdb_rating else float(movie.get("tmdb_rating") or 0)
    vote_count = float(movie.get("vote_count") or 0)
    if rating <= 0:
        return QUALITY_PRIOR_MEAN
    return (vote_count * rating + QUALITY_PRIOR_VOTE_WEIGHT * QUALITY_PRIOR_MEAN) / (
        vote_count + QUALITY_PRIOR_VOTE_WEIGHT
    )


# One extra point of worldwide rating is worth as much as 0.25 of cosine
# similarity. Similarity alone can't tell a great heist movie from a terrible
# one, and a good rating alone isn't personal; offline, the two together beat
# either one by a wide margin.
QUALITY_WEIGHT = 0.25

# Where real scores land (measured on ~11,000 movies): a random movie is around
# 1.9, and the best pick on someone's For You page around 2.7. Stretching this
# range over 0-100 makes the number readable; it does not change the order.
MATCH_SCORE_FLOOR = 1.4
MATCH_SCORE_CEILING = 2.9

# A great horror movie is still a bad match for someone who never wants to see horror.
# A language they don't watch in is a smaller obstacle. Multiplying keeps the order.
AVOIDED_GENRE_FACTOR = 0.25
UNWATCHED_LANGUAGE_FACTOR = 0.75


def compute_match_percentage(
    taste_vector: np.ndarray, movie_vector: np.ndarray, movie: dict, profile: dict | None = None
) -> float:
    taste_norm = np.linalg.norm(taste_vector)
    movie_norm = np.linalg.norm(movie_vector)
    # Nothing known about their taste (or the movie) yet: no similarity to claim,
    # so only the movie's general quality counts.
    similarity = 0.0
    if taste_norm > 0 and movie_norm > 0:
        similarity = float(np.dot(taste_vector, movie_vector) / (taste_norm * movie_norm))
    score = similarity + QUALITY_WEIGHT * quality_anchor(movie)
    stretched = (score - MATCH_SCORE_FLOOR) / (MATCH_SCORE_CEILING - MATCH_SCORE_FLOOR)
    match = max(0.0, min(1.0, stretched)) * 100
    if avoided_genres_in(movie, profile):
        match *= AVOIDED_GENRE_FACTOR
    if in_an_unwatched_language(movie, profile):
        match *= UNWATCHED_LANGUAGE_FACTOR
    return round(match, 1)


def _generosity_offset(rated_movies: list[RatedMovie]) -> float:
    """How much higher or lower than the rest of the world this person rates,
    on average. The +2 keeps one or two ratings from counting as a pattern."""
    return sum(m.rating - m.quality for m in rated_movies) / (len(rated_movies) + 2)


def fit_rating_model(rated_movies: list[RatedMovie]) -> RatingModel | None:
    """Fits the per-user model once, so scoring many candidate movies (e.g. an
    entire For You page) reuses it instead of refitting for every candidate.

    Ridge does not learn the rating itself, only what is left over once the
    movie's worldwide rating and this person's generosity are accounted for:
    "likes sci-fi more than most people do". With little evidence it learns
    almost nothing, and the prediction safely falls back to those two."""
    if len(rated_movies) < MIN_RATINGS_FOR_REGRESSION:
        return None
    offset = _generosity_offset(rated_movies)
    X = np.array([m.vector / (np.linalg.norm(m.vector) or 1.0) for m in rated_movies])
    y = np.array([m.rating - m.quality - offset for m in rated_movies])
    return RatingModel(offset, Ridge(alpha=RIDGE_ALPHA, fit_intercept=False).fit(X, y))


def predict_rating_with_model(
    model: RatingModel | None,
    rated_movies: list[RatedMovie],
    movie_vector: np.ndarray,
    match_pct: float,
    movie: dict,
) -> tuple[float, str]:
    """Returns (predicted_rating, method) — method is "regression" when a
    fitted model is available, "fallback" otherwise, so callers/UI can be
    honest about which one produced the number."""
    quality = quality_anchor(movie)

    if model is not None:
        unit_vector = movie_vector / (np.linalg.norm(movie_vector) or 1.0)
        personal = float(model.ridge.predict(unit_vector.reshape(1, -1))[0])
        predicted, method = quality + model.offset + personal, "regression"
    else:
        # Too few ratings to learn specific tastes from, so nudge by Match %
        # instead — at most half a point, since it's only a rough signal.
        nudge = (match_pct - 50) / 50 * 0.5
        predicted, method = quality + _generosity_offset(rated_movies) + nudge, "fallback"

    return round(min(10.0, max(1.0, predicted)), 1), method


def predict_rating(
    rated_movies: list[RatedMovie],
    movie_vector: np.ndarray,
    match_pct: float,
    movie: dict,
) -> tuple[float, str]:
    """Convenience wrapper for scoring a single movie (fits and predicts in
    one call) — see fit_rating_model/predict_rating_with_model for scoring
    many candidates against one fitted model."""
    model = fit_rating_model(rated_movies)
    return predict_rating_with_model(model, rated_movies, movie_vector, match_pct, movie)


def explain_match(movie: dict, profile: dict, reference_movies: list[dict]) -> list[str]:
    """Short, honest reasons for the score — each one backed by an actual
    comparison against real data, not a canned line."""
    reasons: list[str] = []

    # Reasons for a low score come first, since they decide it.
    avoided = avoided_genres_in(movie, profile)
    if avoided:
        reasons.append(f"Lower because you never want to see {', '.join(avoided)}")
    if in_an_unwatched_language(movie, profile):
        name = LANGUAGE_NAMES.get(movie["language"])
        reasons.append(
            f"Lower because it's in {name}, which isn't one of your languages"
            if name else "Lower because it isn't in one of your languages"
        )

    preferred_genres = set(profile.get("preferred_genres") or [])
    shared_genres = preferred_genres & set(movie.get("genres") or [])
    if shared_genres:
        reasons.append(f"Matches your taste for {', '.join(sorted(shared_genres))}")

    if movie.get("director"):
        same_director = next(
            (ref["title"] for ref in reference_movies if ref.get("director") == movie["director"]),
            None,
        )
        if same_director:
            reasons.append(f"Directed by {movie['director']}, who also made {same_director}")

    movie_cast = set(movie.get("main_cast") or [])
    for ref in reference_movies:
        shared_cast = movie_cast & set(ref.get("main_cast") or [])
        if shared_cast:
            reasons.append(f"Features {sorted(shared_cast)[0]}, also in {ref['title']}")
            break

    acclaimed_rating = movie.get("imdb_rating") or movie.get("tmdb_rating")
    if (
        profile.get("prefers_imdb_top_250")
        and (movie.get("vote_count") or 0) >= 5000
        and float(acclaimed_rating or 0) >= 7.5
    ):
        reasons.append("A widely acclaimed classic, matching your love of critically-rated films")

    return reasons[:3]
