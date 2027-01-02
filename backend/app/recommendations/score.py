"""Turns a user's taste vector and a candidate movie into the one number people
see, Match %, plus a short, honest explanation of why.

    Match %            how likely this movie is to be a good pick for them:
                        how similar it is to what they like, plus how well
                        regarded it is in general
"""

import numpy as np

from app.recommendations.answers import (
    LANGUAGE_NAMES,
    avoided_genres_in,
    in_an_unwatched_language,
    normalize_language,
)
# Same idea as IMDB's own weighted-rating formula: a movie's own worldwide
# score is only as trustworthy as the number of people who voted on it.
# QUALITY_PRIOR_VOTE_WEIGHT is "how many votes worth of trust" a neutral prior
# gets — a movie with far fewer votes than that gets pulled hard toward the
# prior; one with far more is trusted almost at face value.
QUALITY_PRIOR_MEAN = 6.5
QUALITY_PRIOR_VOTE_WEIGHT = 200.0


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


def _name_list(names: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def _genre_reason(movie: dict, profile: dict, reference_movies: list[dict]) -> str | None:
    """Names the favorite whose genres are closest to this movie's, which says
    more than a bare genre list. One shared genre ("Drama") is too weak for that,
    so it falls back to the genres they picked themselves."""
    genres = movie.get("genres") or []

    def shared_with(ref: dict) -> list[str]:
        return [g for g in genres if g in (ref.get("genres") or [])]

    def closeness(ref: dict) -> float:
        return len(shared_with(ref)) / len(set(genres) | set(ref["genres"]))

    alike = [ref for ref in reference_movies if len(shared_with(ref)) >= 2]
    if alike:
        closest = max(alike, key=closeness)
        return f"{_name_list(shared_with(closest)[:3])}, like {closest['title']}"

    preferred = set(profile.get("preferred_genres") or [])
    shared = [g for g in genres if g in preferred]
    return f"Matches your taste for {_name_list(shared[:3])}" if shared else None


def explain_match(movie: dict, profile: dict, reference_movies: list[dict]) -> list[str]:
    """Short, honest reasons for the score, most specific first. Each one is
    backed by an actual comparison against real data, not a canned line."""
    reasons: list[str] = []
    # A favorite is not a reason to recommend itself.
    reference_movies = [ref for ref in reference_movies if ref["id"] != movie["id"]]

    # Reasons for a low score come first, since they decide it.
    avoided = avoided_genres_in(movie, profile)
    if avoided:
        reasons.append(f"Lower because you never want to see {_name_list(avoided)}")
    if in_an_unwatched_language(movie, profile):
        name = LANGUAGE_NAMES.get(normalize_language(movie["language"]))
        reasons.append(
            f"Lower because it's in {name}, which isn't one of your languages"
            if name
            else "Lower because it isn't in one of your languages"
        )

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

    genre_reason = _genre_reason(movie, profile, reference_movies)
    if genre_reason:
        reasons.append(genre_reason)

    acclaimed_rating = movie.get("imdb_rating") or movie.get("tmdb_rating")
    if (
        profile.get("prefers_imdb_top_250")
        and (movie.get("vote_count") or 0) >= 5000
        and float(acclaimed_rating or 0) >= 7.5
    ):
        reasons.append("A widely acclaimed classic, matching your love of critically-rated films")

    # Nothing personal to point to, so the movie's own reputation is what raised the score.
    if not reasons and float(acclaimed_rating or 0) >= 7.5:
        reasons.append("Highly rated by audiences worldwide")

    return reasons[:3]
