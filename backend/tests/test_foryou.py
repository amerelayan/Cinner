"""How the For You page fills its sections. No network or database: TMDB and
the scoring step are replaced with fixed movies."""

import pytest

from app.recommendations import foryou


def _movie(tmdb_id, match_pct=50.0, collection_id=None):
    return {"tmdb_id": tmdb_id, "match_pct": match_pct, "collection_id": collection_id}


def test_row_skips_movies_already_shown_and_marks_its_own_as_shown():
    shown = {1, 2}
    row = foryou._pick_row([_movie(i) for i in range(1, 12)], shown)
    assert [m["tmdb_id"] for m in row] == list(range(3, 12))
    assert shown == set(range(1, 12))


def test_short_row_is_topped_up_with_repeats_best_match_first():
    candidates = [_movie(i, match_pct=100.0 - i) for i in range(1, 8)]
    row = foryou._pick_row(candidates, {1, 2, 3, 4, 5, 6})
    assert [m["tmdb_id"] for m in row] == [1, 2, 3, 4, 7]


class FakeConn:
    async def fetch(self, query, *args):
        if "FROM public.favorites f" in query:
            return [{"movie_id": 900, "title": "Heat", "genres": ["Crime"], "release_date": None}]
        return []

    async def fetchrow(self, query, *args):
        return None


class FakePool:
    def acquire(self):
        return self

    async def __aenter__(self):
        return FakeConn()

    async def __aexit__(self, *args):
        pass


@pytest.mark.asyncio
async def test_page_has_many_top_matches_and_scores_each_movie_once(monkeypatch):
    def source(ids):
        async def fetch(*args, **kwargs):
            return [{"tmdb_id": i} for i in ids]
        return fetch

    calls = []

    async def score(pool, candidates, *args):
        calls.append(candidates)
        return [
            {**_movie(i, match_pct=100.0 - i / 10), "release_date": None, "imdb_rating": None,
             "tmdb_rating": 5.0 if i == 0 else 7.5, "vote_count": 1000}
            for i in sorted({c["tmdb_id"] for c in candidates})
        ]

    async def taste(conn, user_id):
        return None, None

    async def references(conn, user_id, profile):
        return []

    monkeypatch.setattr(foryou, "fetch_discover_by_genres", source(range(0, 60)))
    monkeypatch.setattr(foryou, "fetch_recommendations", source(range(20, 45)))
    monkeypatch.setattr(foryou, "_score_pool", score)
    monkeypatch.setattr(foryou, "gather_user_taste", taste)
    monkeypatch.setattr(foryou, "get_reference_movies", references)

    page = await foryou.build_for_you(FakePool(), "user")

    assert len(calls) == 1
    top = [m["tmdb_id"] for m in page["highest_match"]]
    assert top == list(range(1, 25))  # 0 is the best match, but badly rated
    because = [m["tmdb_id"] for m in page["because_you_liked"]["movies"]]
    assert because == list(range(25, 40))
    assert page["because_you_liked"]["seed_title"] == "Heat"
    assert not set(because) & {m["tmdb_id"] for m in page["hidden_gems"]}
