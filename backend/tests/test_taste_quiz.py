"""The taste quiz: what its answers do to Match %, and saving them."""
import datetime
from contextlib import asynccontextmanager

import asyncpg
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import taste_quiz
from app.auth import get_current_user
from app.main import app
from app.recommendations.answers import ERA_YEARS, ERAS, eras_to_date_range, fits_answers
from app.recommendations.score import compute_match_percentage, explain_match
from app.recommendations.taste import _build_taste_vector, add_loved_movies
from app.recommendations.vectorize import LANGUAGES, vectorize_movie
from app.recommendations.answers import LANGUAGE_NAMES

NOTHING = {"favorites": set(), "ratings": {}, "watched": set(), "watchlist": set()}


def movie(**overrides):
    return {
        "id": 1, "genres": ["Comedy"], "main_cast": ["A"], "director": "D", "language": "en",
        "release_date": datetime.date(2016, 1, 1), "keywords": ["k"],
        "imdb_rating": None, "tmdb_rating": 7.5, "vote_count": 5000, **overrides,
    }


def match(m, **answers):
    return compute_match_percentage(
        _build_taste_vector(NOTHING, {}, answers), vectorize_movie(m), m, answers
    )


class TestAnswersChangeMatch:
    def test_each_answer_raises_the_movies_it_describes(self):
        comedy, western = movie(), movie(genres=["Western"])
        assert match(comedy, preferred_genres=["Comedy"]) > match(western, preferred_genres=["Comedy"])
        old = movie(release_date=datetime.date(1965, 1, 1))
        assert match(old, preferred_eras=["classics"]) > match(movie(), preferred_eras=["classics"])
        arabic = movie(language="ar")
        assert match(arabic, preferred_languages=["ar"]) > match(movie(), preferred_languages=["ar"])

    def test_avoided_genre_scores_low_even_for_a_great_movie_and_says_why(self):
        horror = movie(genres=["Comedy", "Horror"], tmdb_rating=9.0)
        answers = {"preferred_genres": ["Comedy"], "avoided_genres": ["Horror"]}
        assert match(horror, **answers) <= 25
        assert explain_match(horror, answers, [])[0] == "Lower because you never want to see Horror"
        assert not fits_answers(horror, answers)

    def test_any_and_skipped_rule_nothing_out(self):
        foreign = movie(language="ko", genres=["Horror"])
        for answers in (None, {}, {"avoided_genres": [], "preferred_languages": []}):
            assert fits_answers(foreign, answers)

    def test_languages_rule_out_others_but_not_silent_movies_or_cantonese(self):
        answers = {"preferred_languages": ["zh"]}
        assert not fits_answers(movie(language="fr"), answers)
        assert fits_answers(movie(language="cn"), answers)
        assert fits_answers(movie(language="xx"), answers)

    def test_loved_movies_count_as_favorites(self):
        interactions = {**NOTHING, "favorites": {1}}
        add_loved_movies(interactions, {"loved_movie_ids": [1, 2]})
        assert interactions["favorites"] == {1, 2}

    def test_skipping_everything_still_gives_a_usable_score(self):
        assert np.isfinite(match(movie())) and match(movie()) > 0


def test_eras_cover_every_year_and_match_their_vector_years():
    for year in range(1900, 2031):
        assert sum((lo or 0) <= year <= (hi or 9999) for lo, hi in ERAS.values()) == 1
    for era, years in ERA_YEARS.items():
        lo, hi = ERAS[era]
        assert all((lo or 0) <= y <= (hi or 9999) for y in years)


def test_every_language_on_offer_has_its_own_slot():
    assert set(LANGUAGE_NAMES) <= set(LANGUAGES)


def test_era_date_range():
    assert eras_to_date_range(None) == eras_to_date_range([]) == (None, None)
    assert eras_to_date_range(["80s_90s", "2000s"]) == ("1980-01-01", "2009-12-31")
    assert eras_to_date_range(["classics"]) == (None, "1979-12-31")
    assert eras_to_date_range(["recent"]) == ("2010-01-01", None)


def test_quiz_is_asked_once_and_never_before_the_sql_has_run():
    new = {"preferred_genres": None, "taste_quiz_at": None}
    assert taste_quiz.needs_quiz(new)
    assert not taste_quiz.needs_quiz({**new, "taste_quiz_at": "now"})
    assert not taste_quiz.needs_quiz({**new, "preferred_genres": ["Drama"]})
    assert not taste_quiz.needs_quiz({"preferred_genres": None})


def test_mix_alternates_sources_without_repeats():
    def items(*ids):
        return [{"tmdb_id": i, "title": "", "release_date": None, "poster_path": "/p"} for i in ids]
    mixed = taste_quiz.mix(items(1, 2, 3), items(1, 10), items(20))
    assert sorted(m["tmdb_id"] for m in mixed) == [1, 2, 3, 10, 20]
    assert 20 in [m["tmdb_id"] for m in mixed[:3]]


def test_take_turns_skips_repeats_and_uneven_lists():
    a, b, c = ([{"tmdb_id": i} for i in ids] for ids in ([1, 2, 3], [1, 4], []))
    assert [m["tmdb_id"] for m in taste_quiz.take_turns([a, b, c], 2)] == [1, 4, 2]


@pytest.mark.asyncio
async def test_recent_movies_give_action_only_its_own_share(monkeypatch):
    """Like TMDB, where the most-voted movies of nearly every genre are action movies."""
    async def discover(genre_ids, languages=None, without_genre_id=None, **kwargs):
        if languages:
            return []
        action = [{"tmdb_id": i} for i in range(1, 21)]
        own = [{"tmdb_id": genre_ids[0] * 100 + i} for i in range(20)]
        return own if without_genre_id == 28 else action

    monkeypatch.setattr(taste_quiz, "fetch_discover_by_genres", discover)
    recent, _ = await taste_quiz._fetch_recent_and_world()
    assert len(recent) == 60
    assert sum(m["tmdb_id"] <= 20 for m in recent) == taste_quiz.RECENT_PER_GENRE


class FakeConn:
    def __init__(self, finished_before=False, favorites=(), missing_columns=False):
        self.finished_before, self.favorites = finished_before, favorites
        self.missing_columns = missing_columns
        self.writes = []

    async def fetch(self, sql, arg):
        if "public.movies" in sql:
            return [{"id": i} for i in arg if i != 404]
        return [{"movie_id": i} for i in self.favorites]

    async def fetchrow(self, sql, *args):
        if self.missing_columns:
            raise asyncpg.UndefinedColumnError("taste_quiz_at")
        return {"taste_quiz_at": "earlier" if self.finished_before else None}

    async def execute(self, sql, *args):
        self.writes.append((" ".join(sql.split()), args))

    @asynccontextmanager
    async def transaction(self):
        yield

    @asynccontextmanager
    async def acquire(self):
        yield self

    def written(self, table):
        return [args for sql, args in self.writes if f"public.{table}" in sql]


@pytest.fixture
def save(monkeypatch):
    async def cached(pool, ids):
        pass

    monkeypatch.setattr(taste_quiz, "ensure_movies_cached_bulk", cached)
    app.dependency_overrides[get_current_user] = lambda: {"sub": "me"}

    def put(conn, **answers):
        app.state.pool = conn
        return TestClient(app).put("/taste-quiz/answers", json=answers)

    yield put
    app.dependency_overrides.clear()


def test_first_save_fills_favorites_up_to_five_in_order(save):
    conn = FakeConn(favorites=[7])
    assert save(conn, loved_movie_ids=[9, 7, 404, 3, 5, 1, 2], genres=["Drama"]).status_code == 204
    assert conn.written("favorites") == [("me", [9, 3, 5, 1])]
    assert conn.written("watched") == [("me", [9, 7, 3, 5, 1, 2])]
    assert conn.written("profiles")[0][1] == [9, 7, 3, 5, 1, 2]


def test_later_saves_leave_favorites_alone(save):
    conn = FakeConn(finished_before=True)
    assert save(conn, loved_movie_ids=[1]).status_code == 204
    assert conn.written("favorites") == []


def test_skipping_everything_is_saved_as_finished(save):
    conn = FakeConn()
    assert save(conn).status_code == 204
    sql, args = conn.writes[0]
    assert "taste_quiz_at = now()" in sql
    assert args == ("me", None, None, None, None, None)


def test_missing_columns_give_a_readable_error(save):
    res = save(FakeConn(missing_columns=True), genres=["Drama"])
    assert res.status_code == 503 and "can't be saved" in res.json()["detail"]


@pytest.mark.parametrize("bad", [
    {"genres": ["Nope"]},
    {"genres": ["Action", "Comedy", "Drama", "Crime", "War", "Music"]},
    {"genres": ["Horror"], "avoided_genres": ["Horror"]},
    {"eras": ["1920s"]},
    {"languages": ["xx"]},
    {"loved_movie_ids": list(range(1, 32))},
    {"loved_movie_ids": [2**31]},
])
def test_invalid_answers_are_rejected(save, bad):
    assert save(FakeConn(), **bad).status_code == 422
