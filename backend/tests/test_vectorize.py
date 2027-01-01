import datetime

import numpy as np

from app.recommendations.vectorize import VECTOR_DIMS, vectorize_movie


def _movie(**overrides):
    base = {
        "genres": ["Action", "Drama"],
        "main_cast": ["Actor One", "Actor Two"],
        "director": "Some Director",
        "language": "en",
        "release_date": datetime.date(2015, 6, 1),
        "runtime_minutes": 120,
        "vote_count": 5000,
        "popularity": 50.0,
        "tmdb_rating": 7.5,
        "keywords": ["heist", "revenge"],
    }
    base.update(overrides)
    return base


class TestVectorizeMovie:
    def test_output_has_expected_dimensionality(self):
        vector = vectorize_movie(_movie())
        assert vector.shape == (VECTOR_DIMS,)

    def test_handles_completely_missing_optional_fields(self):
        sparse_movie = {
            "genres": None,
            "main_cast": None,
            "director": None,
            "language": None,
            "release_date": None,
            "runtime_minutes": None,
            "vote_count": None,
            "popularity": None,
            "tmdb_rating": None,
            "keywords": None,
        }
        vector = vectorize_movie(sparse_movie)
        assert vector.shape == (VECTOR_DIMS,)
        assert np.all(np.isfinite(vector))

    def test_same_input_is_deterministic(self):
        movie = _movie()
        assert np.array_equal(vectorize_movie(movie), vectorize_movie(movie))

    def test_different_genres_produce_different_vectors(self):
        action = vectorize_movie(_movie(genres=["Action"]))
        romance = vectorize_movie(_movie(genres=["Romance"]))
        assert not np.array_equal(action, romance)

    def test_unknown_language_falls_back_to_other_bucket(self):
        known = vectorize_movie(_movie(language="en"))
        unknown = vectorize_movie(_movie(language="xx-not-real"))
        assert not np.array_equal(known, unknown)

    def test_similarity_does_not_depend_on_how_many_keywords_a_movie_has(self):
        """Regression test: well-known movies have the most keywords, and used
        to get a lower Match % just for that."""
        def similarity(a, b):
            return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

        taste = vectorize_movie(_movie(keywords=["space"]))
        few = vectorize_movie(_movie(keywords=["a", "b", "c"]))
        many = vectorize_movie(_movie(keywords=[f"tag {i}" for i in range(30)]))
        assert abs(similarity(taste, few) - similarity(taste, many)) < 0.06

    def test_movies_from_nearby_years_are_more_alike_than_distant_ones(self):
        y1999, y2001, y1960 = (
            vectorize_movie(_movie(release_date=datetime.date(y, 1, 1))) for y in (1999, 2001, 1960)
        )
        assert np.dot(y1999, y2001) > np.dot(y1999, y1960)
