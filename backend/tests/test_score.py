import numpy as np

from app.recommendations.score import (
    compute_match_percentage,
    fit_rating_model,
    predict_rating_with_model,
    MIN_RATINGS_FOR_REGRESSION,
    RatedMovie,
)
from app.recommendations.vectorize import VECTOR_DIMS


def _movie(imdb_rating=None, tmdb_rating=7.0, vote_count=1000):
    return {"imdb_rating": imdb_rating, "tmdb_rating": tmdb_rating, "vote_count": vote_count}


def _rated(vector, rating, quality=7.0):
    return RatedMovie(vector, rating, quality)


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


class TestPredictRatingFallback:
    """No fitted model yet — fewer than MIN_RATINGS_FOR_REGRESSION ratings."""

    def test_new_user_with_no_ratings_uses_neutral_baseline(self):
        movie = _movie(imdb_rating=None, tmdb_rating=0, vote_count=0)
        predicted, method = predict_rating_with_model(
            model=None,
            rated_movies=[],
            movie_vector=_vector(1),
            match_pct=50.0,
            movie=movie,
        )
        assert method == "fallback"
        # No personal history and no quality signal -> should land near the
        # documented neutral baseline/prior (6.5), not at either extreme.
        assert 5.0 <= predicted <= 8.0

    def test_fallback_never_leaves_1_to_10_range(self):
        movie = _movie(imdb_rating=9.5, tmdb_rating=9.5, vote_count=100000)
        predicted, _ = predict_rating_with_model(
            model=None,
            rated_movies=[_rated(_vector(1), 10.0), _rated(_vector(2), 10.0)],
            movie_vector=_vector(3),
            match_pct=100.0,
            movie=movie,
        )
        assert 1.0 <= predicted <= 10.0

    def test_higher_match_pct_nudges_fallback_prediction_up(self):
        movie = _movie(imdb_rating=7.0, tmdb_rating=7.0, vote_count=1000)
        rated_movies = [_rated(_vector(1), 7.0), _rated(_vector(2), 7.0)]
        low_match, _ = predict_rating_with_model(None, rated_movies, _vector(3), 10.0, movie)
        high_match, _ = predict_rating_with_model(None, rated_movies, _vector(3), 90.0, movie)
        assert high_match > low_match


class TestPredictRatingRegression:
    """Enough ratings to fit a real per-user model."""

    def test_uses_regression_once_enough_ratings_exist(self):
        rated_movies = [_rated(_vector(i), float(5 + (i % 5))) for i in range(MIN_RATINGS_FOR_REGRESSION)]
        model = fit_rating_model(rated_movies)
        assert model is not None
        predicted, method = predict_rating_with_model(
            model, rated_movies, _vector(999), 50.0, _movie()
        )
        assert method == "regression"
        assert 1.0 <= predicted <= 10.0

    def test_no_model_below_minimum_ratings_threshold(self):
        rated_movies = [_rated(_vector(i), 8.0) for i in range(MIN_RATINGS_FOR_REGRESSION - 1)]
        assert fit_rating_model(rated_movies) is None

    def test_a_generous_rater_still_gets_low_predictions_for_bad_movies(self):
        """Someone who rates everything 9.5 should not be told they'd give a
        badly reviewed movie a 9.5 too."""
        rated_movies = [_rated(_vector(i), 9.5) for i in range(10)]
        model = fit_rating_model(rated_movies)
        bad, _ = predict_rating_with_model(
            model, rated_movies, _vector(500), 50.0, _movie(tmdb_rating=3.0, vote_count=50000)
        )
        good, _ = predict_rating_with_model(
            model, rated_movies, _vector(500), 50.0, _movie(tmdb_rating=8.0, vote_count=50000)
        )
        assert bad < 7 < good

    def test_learns_a_personal_taste_that_differs_from_the_crowd(self):
        liked, disliked = np.zeros(VECTOR_DIMS), np.zeros(VECTOR_DIMS)
        liked[0] = disliked[1] = 1.0
        rated_movies = [_rated(liked, 9.0)] * 5 + [_rated(disliked, 5.0)] * 5
        model = fit_rating_model(rated_movies)
        a, _ = predict_rating_with_model(model, rated_movies, liked, 50.0, _movie())
        b, _ = predict_rating_with_model(model, rated_movies, disliked, 50.0, _movie())
        assert a > 8 and b < 6

    def test_regression_prediction_never_leaves_1_to_10_range(self):
        rated_movies = [_rated(_vector(i), float(1 + i % 10)) for i in range(20)]
        model = fit_rating_model(rated_movies)
        for seed in range(30):
            predicted, _ = predict_rating_with_model(
                model, rated_movies, _vector(seed + 1000), 50.0, _movie()
            )
            assert 1.0 <= predicted <= 10.0
