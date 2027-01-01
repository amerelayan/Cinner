"""What happens to movies when OMDb (the IMDb/RT ratings source) is down or
its free daily limit is used up. No network or database: OMDb is a mock
transport, and the database connection records what it's asked to do."""

import httpx
import pytest

from app import omdb, tmdb

GOOD = {
    "Response": "True",
    "imdbRating": "8.4",
    "Ratings": [{"Source": "Rotten Tomatoes", "Value": "91%"}],
}
REAL = {"imdb_rating": 8.4, "rotten_tomatoes_rating": 91.0}


class FakeOmdb:
    def __init__(self):
        self.calls = 0
        self.status, self.body, self.error = 200, GOOD, None

    def __call__(self, request):
        self.calls += 1
        if self.error:
            raise self.error
        return httpx.Response(self.status, json=self.body)


class FakeConn:
    def __init__(self, table_bytes=0):
        self.table_bytes = table_bytes
        self.executed = []

    async def fetchval(self, query, *args):
        return self.table_bytes if "pg_total_relation_size" in query else None

    async def execute(self, query, *args):
        self.executed.append((query, args))


@pytest.fixture
def fake_omdb(monkeypatch):
    fake = FakeOmdb()
    monkeypatch.setattr(omdb, "OMDB_API_KEY", "secret-key")
    monkeypatch.setattr(omdb, "_answers", {})
    monkeypatch.setattr(omdb, "_paused_until", 0.0)
    monkeypatch.setattr(omdb, "_client", httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    return fake


def _details(imdb_id="tt1"):
    return {
        "id": 1, "title": "A", "release_date": None, "poster_path": None, "synopsis": None,
        "director": None, "genres": [], "main_cast": [], "language": "en",
        "runtime_minutes": 90, "keywords": [], "vote_count": 1, "popularity": 1.0,
        "tmdb_rating": 7.0, "imdb_id": imdb_id, "collection_id": None,
    }


def _saved(**overrides):
    return {"imdb_id": "tt1", **omdb.EMPTY_RATINGS, **overrides}


@pytest.mark.asyncio
async def test_answers_are_remembered(fake_omdb):
    assert await omdb.fetch_ratings_or_empty("tt1") == REAL
    assert await omdb.fetch_ratings_or_empty("tt1") == REAL
    assert fake_omdb.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status, body",
    [(401, {}), (500, {}), (200, {"Response": "False", "Error": "Request limit reached!"})],
)
async def test_failures_pause_requests_then_recover(fake_omdb, monkeypatch, status, body):
    fake_omdb.status, fake_omdb.body = status, body
    assert await omdb.fetch_ratings_or_empty("tt1") == omdb.EMPTY_RATINGS
    assert await omdb.fetch_ratings_or_empty("tt2") == omdb.EMPTY_RATINGS
    assert fake_omdb.calls == 1

    fake_omdb.status, fake_omdb.body = 200, GOOD
    monkeypatch.setattr(omdb, "_paused_until", 0.0)
    assert await omdb.fetch_ratings_or_empty("tt1") == REAL


@pytest.mark.asyncio
async def test_network_errors_do_not_log_the_api_key(fake_omdb, caplog):
    fake_omdb.error = httpx.ConnectError("failed for ?apikey=secret-key")
    assert await omdb.fetch_ratings_or_empty("tt1") == omdb.EMPTY_RATINGS
    assert "OMDb unavailable" in caplog.text
    assert "secret-key" not in caplog.text


@pytest.mark.asyncio
async def test_movie_is_still_saved_for_favorites_when_limit_is_reached(fake_omdb, monkeypatch):
    fake_omdb.status = 401

    async def details(tmdb_id):
        return _details()

    monkeypatch.setattr(tmdb, "fetch_movie_details", details)
    conn = FakeConn()
    await tmdb.ensure_movie_cached(conn, 1)
    assert len(conn.executed) == 1
    assert "INSERT INTO public.movies" in conn.executed[0][0]


@pytest.mark.asyncio
async def test_missing_ratings_are_refilled_and_saved(fake_omdb):
    conn, movie = FakeConn(), _saved()
    await tmdb.refill_missing_ratings(conn, [movie])
    assert movie == _saved(**REAL)
    assert conn.executed[0][1] == ("tt1", 8.4, 91.0)


@pytest.mark.asyncio
async def test_movie_without_any_rating_is_not_asked_about_on_every_view(fake_omdb):
    fake_omdb.body = {"Response": "True", "imdbRating": "N/A", "Ratings": []}
    conn = FakeConn()
    for _ in range(3):
        await tmdb.refill_missing_ratings(conn, [_saved()])
    assert fake_omdb.calls == 1
    assert conn.executed == []


@pytest.mark.asyncio
async def test_movies_with_a_rating_cost_no_request(fake_omdb):
    await tmdb.refill_missing_ratings(FakeConn(), [_saved(imdb_rating=7.1)])
    assert fake_omdb.calls == 0


@pytest.mark.asyncio
async def test_page_views_stop_saving_when_the_table_is_full():
    full = FakeConn(table_bytes=tmdb.MAX_MOVIES_TABLE_BYTES)
    assert not await tmdb.save_viewed_movie(full, _details(), omdb.EMPTY_RATINGS)
    assert full.executed == []
    assert await tmdb.save_viewed_movie(FakeConn(), _details(), omdb.EMPTY_RATINGS)
