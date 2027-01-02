"""Username rules, profile creation and account deletion, against a fake connection."""
from contextlib import asynccontextmanager

import asyncpg
import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user
from app.main import USER_DATA_TABLES, app


class FakeConn:
    """Answers the few queries these routes make and records every write."""

    def __init__(self, profiles=None, auth_delete_works=True, fail_on=None, insert_error=None):
        self.profiles = dict(profiles or {})  # user id -> username
        self.auth_delete_works = auth_delete_works
        self.fail_on = fail_on
        self.insert_error = insert_error
        self.writes = []
        self.rolled_back = False

    async def fetchval(self, sql, arg):
        if "lower(username)" in sql:
            return arg.lower() in {name.lower() for name in self.profiles.values()}
        return self.profiles.get(arg)

    async def execute(self, sql, *args):
        if self.fail_on and self.fail_on in sql:
            raise asyncpg.InsufficientPrivilegeError("permission denied")
        if sql.startswith("INSERT") and self.insert_error:
            raise self.insert_error
        if "pg_advisory_xact_lock" in sql:
            return "SELECT 1"
        self.writes.append((sql, args))
        return "DELETE 0" if "auth.users" in sql and not self.auth_delete_works else "DELETE 1"

    @asynccontextmanager
    async def transaction(self):
        try:
            yield
        except BaseException:
            self.rolled_back = True
            raise

    @asynccontextmanager
    async def acquire(self):
        yield self


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: {"sub": "me"}
    yield TestClient(app)  # not used as a context manager, so no real pool is opened
    app.dependency_overrides.clear()


def use(conn):
    app.state.pool = conn
    return conn


@pytest.mark.parametrize("name", ["ab", "a" * 21, "has space", "dash-ed", "עמר", "", "abc\n"])
def test_invalid_usernames_get_a_readable_message(client, name):
    conn = use(FakeConn())
    for res in (
        client.get("/username-available", params={"username": name}),
        client.post("/profile", json={"username": name}),
    ):
        assert res.status_code == 422
        assert "3-20 characters" in res.json()["detail"]
    assert conn.writes == []


def test_availability_ignores_case(client):
    use(FakeConn({"other": "Amer"}))
    assert client.get("/username-available", params={"username": "amer"}).json() == {"available": False}
    assert client.get("/username-available", params={"username": "amer2"}).json() == {"available": True}


def test_taken_username_is_rejected(client):
    conn = use(FakeConn({"other": "Amer"}))
    res = client.post("/profile", json={"username": "amer"})
    assert (res.status_code, res.json()["detail"]) == (409, "Username is already taken")
    assert conn.writes == []


def test_username_taken_between_check_and_insert(client):
    use(FakeConn(insert_error=asyncpg.UniqueViolationError("duplicate")))
    assert client.post("/profile", json={"username": "amer"}).status_code == 409


def test_old_token_cannot_recreate_a_deleted_account(client):
    use(FakeConn(insert_error=asyncpg.ForeignKeyViolationError("no such user")))
    assert client.post("/profile", json={"username": "amer"}).status_code == 401


@pytest.mark.parametrize(
    "email, username, status",
    [
        ("amer@users.cinner.invalid", "Amer", 201),
        ("amer@users.cinner.invalid", "someone", 422),
        ("amer@gmail.com", "someone", 201),  # older accounts log in with their email
    ],
)
def test_username_matches_the_login_name(client, email, username, status):
    app.dependency_overrides[get_current_user] = lambda: {"sub": "me", "email": email}
    use(FakeConn())
    assert client.post("/profile", json={"username": username}).status_code == status


def test_repeated_create_keeps_the_existing_profile(client):
    conn = use(FakeConn({"me": "amer"}))
    res = client.post("/profile", json={"username": "someone_else"})
    assert res.status_code == 201
    assert res.json()["username"] == "amer"
    assert conn.writes == []


def test_delete_account_removes_all_data_and_the_login(client):
    conn = use(FakeConn({"me": "amer"}))
    assert client.delete("/account").status_code == 204
    deleted = [sql.split()[2] for sql, _ in conn.writes]
    assert deleted == [f"public.{t}" for t in USER_DATA_TABLES] + ["public.profiles", "auth.users"]
    assert all(args == ("me",) for _, args in conn.writes)
    assert not conn.rolled_back


@pytest.mark.parametrize("conn_args", [{"fail_on": "auth.users"}, {"auth_delete_works": False}])
def test_failed_login_removal_rolls_everything_back(client, conn_args):
    conn = use(FakeConn({"me": "amer"}, **conn_args))
    res = client.delete("/account")
    assert res.status_code == 500
    assert "Nothing was removed" in res.json()["detail"]
    assert conn.rolled_back


def test_delete_account_needs_a_login():
    use(FakeConn())
    assert TestClient(app).delete("/account").status_code == 422  # Authorization header missing
