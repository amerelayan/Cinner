"""Turns a movie's metadata into a fixed-length numeric feature vector, so any
two movies can be compared directly with cosine similarity.

A movie is described by six independent "blocks":

    genres      19 dims  - multi-hot over TMDB's 19 canonical genres   (weight 3)
    keywords   256 dims  - hashed thematic tags                        (weight 3)
    era         11 dims  - release year, spread over nearby decades    (weight 3)
    cast       256 dims  - hashed                                      (weight 1)
    director   256 dims  - hashed                                      (weight 1)
    language    12 dims  - one-hot over common languages, plus "other" (weight 1)

Each block is scaled to length 1 BEFORE its weight is applied. That step is
the important one. Without it, a movie with 25 keywords has a far longer
keyword block than a movie with 3, which shrinks its cosine similarity to
everything else. Famous movies have the most keywords, so an earlier version
of this file quietly gave its lowest Match % to the best-known movies. With
unit-length blocks, the similarity of two movies is simply the weighted
average of six easy-to-read similarities (how alike are the genres, the
keywords, the era, ...), however much metadata either movie has.

How good or how popular a movie is does NOT belong in this vector: it says
nothing about what the movie is like. score.py adds quality separately.

Cast, director, and keywords use the "hashing trick": each name/tag is mapped
into one of a fixed number of buckets, so new actors and keywords never need a
vocabulary or retraining. 256 buckets keeps accidental collisions rare.
"""

import hashlib

import numpy as np

from app.recommendations.answers import normalize_language
from app.tmdb import VALID_GENRES

LANGUAGES = ["en", "ko", "ja", "fr", "es", "hi", "zh", "de", "it", "ar", "he"]
LANGUAGE_DIMS = len(LANGUAGES) + 1  # + one "other" bucket

DIRECTOR_DIMS = 256
CAST_DIMS = 256
KEYWORD_DIMS = 256

# One slot per decade. A release year lights up the closest decades most and
# fades with distance, so 1999 and 2001 look alike while 1960 and 2020 do not.
ERA_CENTERS = np.arange(1925, 2035, 10)
ERA_WIDTH_YEARS = 10.0
ERA_DIMS = len(ERA_CENTERS)

# Round numbers on purpose, not fitted ones: what a movie is about counts three
# times as much as who made it. In offline tests, several other reasonable
# weightings performed about the same.
GENRE_WEIGHT = 3.0
LANGUAGE_WEIGHT = 1.0
ERA_WEIGHT = 3.0
DIRECTOR_WEIGHT = 1.0
CAST_WEIGHT = 1.0
KEYWORD_WEIGHT = 3.0

VECTOR_DIMS = (
    len(VALID_GENRES) + LANGUAGE_DIMS + ERA_DIMS + DIRECTOR_DIMS + CAST_DIMS + KEYWORD_DIMS
)


def _hash_bucket_and_sign(token: str, dims: int) -> tuple[int, float]:
    digest = hashlib.md5(token.strip().lower().encode()).hexdigest()
    bucket = int(digest[:8], 16) % dims
    # A second slice of the same hash decides the sign, so two different names
    # that happen to land in the same bucket partially cancel out instead of
    # just stacking — that keeps one lucky collision from looking like a much
    # stronger signal than it actually is.
    sign = 1.0 if int(digest[8:16], 16) % 2 == 0 else -1.0
    return bucket, sign


def _hashed_encode(tokens: list[str], dims: int) -> np.ndarray:
    vector = np.zeros(dims)
    for token in tokens:
        if not token:
            continue
        bucket, sign = _hash_bucket_and_sign(token, dims)
        vector[bucket] += sign
    return vector


def _encode_genres(genres: list[str] | None) -> np.ndarray:
    vector = np.zeros(len(VALID_GENRES))
    for genre in genres or []:
        if genre in VALID_GENRES:
            vector[VALID_GENRES.index(genre)] = 1.0
    return vector


def _encode_language(language: str | None) -> np.ndarray:
    vector = np.zeros(LANGUAGE_DIMS)
    language = normalize_language(language)
    if language in LANGUAGES:
        vector[LANGUAGES.index(language)] = 1.0
    else:
        vector[-1] = 1.0
    return vector


def _encode_era(years: list[float] | None) -> np.ndarray:
    vector = np.zeros(ERA_DIMS)
    for year in years or []:
        vector += np.exp(-(((year - ERA_CENTERS) / ERA_WIDTH_YEARS) ** 2))
    return vector


def _weighted_block(block: np.ndarray, weight: float) -> np.ndarray:
    """Scales a block to length 1, then applies its weight. The square root is
    there because a dot product multiplies the weight in twice, once from each
    vector, so each block ends up counting exactly `weight`."""
    length = np.linalg.norm(block)
    return block * (np.sqrt(weight) / length) if length > 0 else block


def combine_blocks(
    genres: list[str] | None = None,
    languages: list[str | None] | None = None,
    years: list[float] | None = None,
    director: list[str] | None = None,
    cast: list[str] | None = None,
    keywords: list[str] | None = None,
) -> np.ndarray:
    """Assembles the full vector. Shared by real movies and by the synthetic
    onboarding-preference vector (taste.py), so both are on the same scale."""
    language_block = sum((_encode_language(code) for code in languages or []), np.zeros(LANGUAGE_DIMS))
    return np.concatenate(
        [
            _weighted_block(_encode_genres(genres), GENRE_WEIGHT),
            _weighted_block(language_block, LANGUAGE_WEIGHT),
            _weighted_block(_encode_era(years), ERA_WEIGHT),
            _weighted_block(_hashed_encode(director or [], DIRECTOR_DIMS), DIRECTOR_WEIGHT),
            _weighted_block(_hashed_encode(cast or [], CAST_DIMS), CAST_WEIGHT),
            _weighted_block(_hashed_encode(keywords or [], KEYWORD_DIMS), KEYWORD_WEIGHT),
        ]
    )


def vectorize_movie(movie: dict) -> np.ndarray:
    """Build a movie's feature vector.

    `movie` should have the same shape as a row from the `movies` table:
    genres, main_cast, director, language, release_date, keywords.
    """
    release_date = movie.get("release_date")
    return combine_blocks(
        genres=movie.get("genres"),
        languages=[movie.get("language")],
        years=[release_date.year] if release_date else None,
        director=[movie["director"]] if movie.get("director") else [],
        cast=movie.get("main_cast"),
        keywords=movie.get("keywords"),
    )
