import numpy as np

from app.recommendations.score import (
    compute_match_percentage,
    explain_match,
)
from app.recommendations.vectorize import VECTOR_DIMS


def _movie(imdb_rating=None, tmdb_rating=7.0, vote_count=1000):
    return {"imdb_rating": imdb_rating, "tmdb_rating": tmdb_rating, "vote_count": vote_count}


def _vector(seed: int, dims: int = VECTOR_DIMS) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.random(dims)


class TestMatchPercentage:
    def test_a_perfect_fit_scores_near_100_if_the_movie_is_good(self):
        v = _vector(1)
        assert compute_match_percentage(v, v, _movie(tmdb_rating=8.0)) == 100.0
        assert 85 < compute_match_percentage(v, v, _movie(tmdb_rating=7.0)) < 100

    def test_unknown_taste_scores_low_but_still_ranks_by_quality(self):
        unknown = np.zeros(VECTOR_DIMS)
        good = compute_match_percentage(unknown, _vector(2), _movie(tmdb_rating=8.5))
        bad = compute_match_percentage(unknown, _vector(2), _movie(tmdb_rating=6.0))
        assert 50 > good > bad

    def test_between_equally_similar_movies_the_better_rated_one_wins(self):
        taste, movie = _vector(1), _vector(2)
        good = compute_match_percentage(taste, movie, _movie(tmdb_rating=8.0))
        bad = compute_match_percentage(taste, movie, _movie(tmdb_rating=5.0))
        assert good > bad

    def test_result_is_always_within_0_to_100(self):
        for seed in range(20):
            taste = _vector(seed)
            movie = _vector(seed + 100)
            pct = compute_match_percentage(taste, movie, _movie())
            assert 0.0 <= pct <= 100.0

    def test_more_similar_vectors_score_higher(self):
        taste = np.ones(VECTOR_DIMS)
        close_movie = np.ones(VECTOR_DIMS)
        close_movie[0] = 0.9
        far_movie = np.zeros(VECTOR_DIMS)
        far_movie[0] = 1.0
        assert compute_match_percentage(
            taste, close_movie, _movie()
        ) > compute_match_percentage(taste, far_movie, _movie())


HEAT = {
    "id": 1, "title": "Heat", "director": "Michael Mann",
    "main_cast": ["Al Pacino"], "genres": ["Action", "Crime", "Drama"],
}


def _candidate(**overrides):
    return {"id": 2, "director": None, "main_cast": [], "genres": [], **overrides}


class TestExplainMatch:
    def test_most_specific_reason_comes_first(self):
        movie = _candidate(
            director="Michael Mann", main_cast=["Al Pacino"], genres=["Crime", "Drama"]
        )
        assert explain_match(movie, {"preferred_genres": ["Crime"]}, [HEAT]) == [
            "Directed by Michael Mann, who also made Heat",
            "Features Al Pacino, also in Heat",
            "Crime and Drama, like Heat",
        ]

    def test_names_the_favorite_with_the_closest_genres(self):
        other = {**HEAT, "id": 3, "title": "Se7en", "genres": ["Crime", "Thriller"]}
        movie = _candidate(genres=["Crime", "Thriller"])
        assert explain_match(movie, {}, [HEAT, other]) == ["Crime and Thriller, like Se7en"]

    def test_one_shared_genre_is_not_called_alike(self):
        movie = _candidate(genres=["Drama", "Romance"])
        assert explain_match(movie, {}, [HEAT]) == []
        assert explain_match(movie, {"preferred_genres": ["Romance"]}, [HEAT]) == [
            "Matches your taste for Romance"
        ]

    def test_a_favorite_is_not_compared_with_itself(self):
        assert explain_match(HEAT, {}, [HEAT]) == []

    def test_falls_back_to_the_rating_when_nothing_personal_fits(self):
        good, bad = _candidate(imdb_rating=8.7), _candidate(imdb_rating=6.1)
        assert explain_match(good, {}, [HEAT]) == ["Highly rated by audiences worldwide"]
        assert explain_match(bad, {}, [HEAT]) == []
