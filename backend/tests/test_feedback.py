from contextlib import asynccontextmanager

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import get_optional_user
from app.feedback import MAX_MESSAGE_LENGTH, MAX_MESSAGES_PER_DAY, router


class FakePool:
    """Stands in for both the pool and its connection."""

    def __init__(self, sent_today=0, error=None):
        self.sent_today = sent_today
        self.error = error
        self.saved = []

    @asynccontextmanager
    async def acquire(self):
        yield self

    async def fetchval(self, query):
        if self.error:
            raise self.error
        return self.sent_today

    async def execute(self, query, *args):
        self.saved.append(args)


def make_client(pool, user=None):
    app = FastAPI()
    app.state.pool = pool
    app.include_router(router)
    app.dependency_overrides[get_optional_user] = lambda: user
    return TestClient(app)


def test_logged_out_message_is_saved_without_a_user():
    pool = FakePool()
    res = make_client(pool).post("/feedback", json={"message": "  Nice site  ", "email": ""})
    assert res.status_code == 201
    assert pool.saved == [(None, "Nice site", None)]


def test_logged_in_message_is_linked_to_the_account():
    pool = FakePool()
    res = make_client(pool, user={"sub": "user-1"}).post(
        "/feedback", json={"message": "Hi", "email": "a@example.com"}
    )
    assert res.status_code == 201
    assert pool.saved == [("user-1", "Hi", "a@example.com")]


@pytest.mark.parametrize(
    "body",
    [
        {"message": "   "},
        {"message": "x" * (MAX_MESSAGE_LENGTH + 1)},
        {"message": "Hi", "email": "not-an-email"},
    ],
)
def test_invalid_messages_are_rejected(body):
    pool = FakePool()
    assert make_client(pool).post("/feedback", json=body).status_code == 422
    assert pool.saved == []


def test_honeypot_submissions_are_dropped():
    pool = FakePool()
    res = make_client(pool).post("/feedback", json={"message": "spam", "website": "http://x"})
    assert res.status_code == 201
    assert pool.saved == []


def test_daily_cap():
    pool = FakePool(sent_today=MAX_MESSAGES_PER_DAY)
    assert make_client(pool).post("/feedback", json={"message": "Hi"}).status_code == 429
    assert pool.saved == []


def test_missing_table_is_reported_as_unavailable():
    pool = FakePool(error=asyncpg.UndefinedTableError("no table"))
    assert make_client(pool).post("/feedback", json={"message": "Hi"}).status_code == 503
