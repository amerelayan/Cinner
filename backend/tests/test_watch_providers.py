import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, tmdb, watch_providers

NETFLIX = {"provider_id": 8, "provider_name": "Netflix", "logo_path": "/n.jpg", "display_priority": 0}
APPLE = {"provider_id": 2, "provider_name": "Apple TV", "logo_path": "/a.jpg", "display_priority": 4}
GOOGLE = {"provider_id": 3, "provider_name": "Google Play", "logo_path": None, "display_priority": 1}
BODY = {
    "id": 550,
    "results": {
        "IL": {"link": "https://www.themoviedb.org/movie/550/watch?locale=IL", "flatrate": [NETFLIX]},
        "US": {"link": "https://www.themoviedb.org/movie/550/watch?locale=US", "rent": [APPLE, GOOGLE]},
    },
}


@pytest.fixture
def tmdb_api(monkeypatch):
    """Serves canned TMDB responses; set `.reply` to change them, read `.calls` to count them."""

    class FakeTmdb:
        calls: list[httpx.Request] = []
        reply = staticmethod(lambda request: httpx.Response(200, json=BODY))

        def handle(self, request):
            self.calls.append(request)
            return self.reply(request)

    fake = FakeTmdb()
    fake.calls = []
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake.handle))
    monkeypatch.setattr(tmdb, "_client", client)
    watch_providers._cache.clear()
    yield fake
    watch_providers._cache.clear()


def get(country="IL", movie=550):
    # No `with`: startup would try to connect to the database, which this endpoint never uses.
    return TestClient(main.app).get(f"/movies/{movie}/watch-providers", params={"country": country})


def test_returns_offers_for_the_requested_country(tmdb_api):
    body = get("il").json()
    assert body["country"] == "IL"
    assert body["link"].endswith("locale=IL")
    assert body["offers"]["flatrate"] == [{"id": 8, "name": "Netflix", "logo_path": "/n.jpg"}]
    assert body["offers"]["rent"] == []
    assert tmdb_api.calls[0].url.path == "/3/movie/550/watch/providers"


def test_switching_country_reuses_the_cached_response_and_sorts_by_priority(tmdb_api):
    get("IL")
    names = [p["name"] for p in get("US").json()["offers"]["rent"]]
    assert names == ["Google Play", "Apple TV"]
    assert len(tmdb_api.calls) == 1


def test_country_without_data_is_empty_not_an_error(tmdb_api):
    response = get("FR")
    assert response.status_code == 200
    assert response.json()["link"] is None
    assert not any(response.json()["offers"].values())


def test_cache_expires(tmdb_api, monkeypatch):
    get()
    monkeypatch.setattr(watch_providers, "_TTL_SECONDS", 0)
    get()
    assert len(tmdb_api.calls) == 2


def test_cache_is_bounded(tmdb_api, monkeypatch):
    monkeypatch.setattr(watch_providers, "_MAX_CACHED_MOVIES", 2)
    for movie in (1, 2, 3):
        get(movie=movie)
    assert list(watch_providers._cache) == [2, 3]


def _timeout(request):
    raise httpx.ReadTimeout("slow", request=request)


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        (lambda r: httpx.Response(404), 404),
        (lambda r: httpx.Response(500), 502),
        (lambda r: httpx.Response(200, text="not json"), 502),
        (_timeout, 502),
    ],
)
def test_tmdb_failures_are_reported_and_not_cached(tmdb_api, reply, status):
    tmdb_api.reply = reply
    assert get().status_code == status
    assert not watch_providers._cache


@pytest.mark.parametrize("country", ["", "ISR", "1L"])
def test_rejects_invalid_country(tmdb_api, country):
    assert get(country).status_code == 422
    assert not tmdb_api.calls
