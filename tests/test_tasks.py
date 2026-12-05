from concurrent.futures import ThreadPoolExecutor
import sqlite3

from fastapi.testclient import TestClient
import pytest

from app import store
from app.dependencies import DEFAULT_API_KEY, write_rate_limiter
from app.main import app

client = TestClient(app)
AUTH_HEADERS = {"x-api-key": DEFAULT_API_KEY}


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    write_rate_limiter.reset()
    yield
    write_rate_limiter.reset()


def test_list_tasks():
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert int(response.headers["X-Total-Count"]) >= len(response.json())


def test_create_tasks_do_not_share_tags():
    created = []
    for i in range(3):
        resp = client.post("/tasks", json={"title": f"Isolated task {i}"}, headers=AUTH_HEADERS)
        assert resp.status_code == 201
        created.append(resp.json())

    for task in created:
        assert task["tags"] == ["new"]


def test_search_handles_quotes_and_sql_like_characters():
    r1 = client.post("/tasks", json={"title": "O'Brien's 100% real_task"}, headers=AUTH_HEADERS)
    r2 = client.post("/tasks", json={"title": "Ordinary task"}, headers=AUTH_HEADERS)
    assert r1.status_code == 201
    assert r2.status_code == 201

    quote_resp = client.get("/tasks/search", params={"q": "O'Brien"})
    assert quote_resp.status_code == 200
    titles = [t["title"] for t in quote_resp.json()]
    assert "O'Brien's 100% real_task" in titles

    sqli_resp = client.get("/tasks/search", params={"q": "' OR '1'='1"})
    assert sqli_resp.status_code == 200
    assert sqli_resp.json() == []

    wildcard_resp = client.get("/tasks/search", params={"q": "%"})
    assert wildcard_resp.status_code == 200
    wildcard_titles = [t["title"] for t in wildcard_resp.json()]
    assert "O'Brien's 100% real_task" in wildcard_titles
    assert "Ordinary task" not in wildcard_titles


def test_concurrent_creates_assign_unique_ids():
    def create_one(idx: int):
        return client.post(
            "/tasks",
            json={"title": f"Concurrent task {idx}"},
            headers=AUTH_HEADERS,
        )

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(create_one, range(20)))

    assert all(r.status_code == 201 for r in responses)
    ids = [r.json()["id"] for r in responses]
    assert len(set(ids)) == 20


def test_update_internal_error_returns_500_not_404(monkeypatch):
    created = client.post("/tasks", json={"title": "Update target"}, headers=AUTH_HEADERS)
    assert created.status_code == 201
    task_id = created.json()["id"]

    real_db = store._db

    class FailingUpdateDB:
        def execute(self, sql, params=()):
            if sql.lstrip().upper().startswith("UPDATE"):
                raise sqlite3.OperationalError("simulated disk I/O error")
            return real_db.execute(sql, params)

        def commit(self):
            return real_db.commit()

    monkeypatch.setattr(store, "_db", FailingUpdateDB())
    error_client = TestClient(app, raise_server_exceptions=False)
    resp = error_client.put(
        f"/tasks/{task_id}",
        json={"title": "Should fail"},
        headers=AUTH_HEADERS,
    )
    assert resp.status_code == 500


def test_update_missing_task_returns_404():
    resp = client.put("/tasks/999999", json={"title": "Missing"}, headers=AUTH_HEADERS)
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [{}, {"title": None}, {"title": ""}, {"title": "   "}],
)
def test_create_validation_rejects_invalid_title(payload):
    resp = client.post("/tasks", json=payload, headers=AUTH_HEADERS)
    assert resp.status_code == 422
    assert "detail" in resp.json()


def test_create_strips_whitespace_and_update_validation():
    created = client.post("/tasks", json={"title": "  Trimmed task  "}, headers=AUTH_HEADERS)
    assert created.status_code == 201
    task = created.json()
    assert task["title"] == "Trimmed task"

    for bad_payload in ({}, {"title": ""}, {"title": "   "}, {"title": None}, {"completed": None}):
        bad_resp = client.put(f"/tasks/{task['id']}", json=bad_payload, headers=AUTH_HEADERS)
        assert bad_resp.status_code == 422

    partial_resp = client.put(
        f"/tasks/{task['id']}",
        json={"completed": True},
        headers=AUTH_HEADERS,
    )
    assert partial_resp.status_code == 200
    assert partial_resp.json()["completed"] is True
    assert partial_resp.json()["title"] == "Trimmed task"


def test_pagination_limit_and_offset():
    for i in range(5):
        resp = client.post("/tasks", json={"title": f"Page item {i}"}, headers=AUTH_HEADERS)
        assert resp.status_code == 201

    page_1 = client.get("/tasks", params={"limit": 2, "offset": 0})
    page_2 = client.get("/tasks", params={"limit": 2, "offset": 2})
    assert page_1.status_code == 200
    assert page_2.status_code == 200

    items_1 = page_1.json()
    items_2 = page_2.json()
    assert len(items_1) == 2
    assert len(items_2) == 2
    assert {t["id"] for t in items_1}.isdisjoint({t["id"] for t in items_2})
    assert int(page_1.headers["X-Total-Count"]) >= 5

    assert client.get("/tasks", params={"limit": 0}).status_code == 422
    assert client.get("/tasks", params={"limit": 101}).status_code == 422
    assert client.get("/tasks", params={"offset": -1}).status_code == 422


def test_auth_protects_write_endpoints_only():
    created = client.post("/tasks", json={"title": "Auth test task"}, headers=AUTH_HEADERS)
    assert created.status_code == 201
    task_id = created.json()["id"]

    # GET endpoints remain open without an API key
    assert client.get("/tasks").status_code == 200
    assert client.get("/tasks/search", params={"q": "Auth test"}).status_code == 200
    assert client.get(f"/tasks/{task_id}").status_code == 200

    # Write endpoints reject missing or wrong API key with 401
    for headers in ({}, {"x-api-key": "wrong-key"}):
        assert client.post("/tasks", json={"title": "Blocked"}, headers=headers).status_code == 401
        assert client.put(f"/tasks/{task_id}", json={"title": "Blocked"}, headers=headers).status_code == 401
        assert client.delete(f"/tasks/{task_id}", headers=headers).status_code == 401

    # Valid API key can delete
    assert client.delete(f"/tasks/{task_id}", headers=AUTH_HEADERS).status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_rate_limiting_on_write_endpoints(monkeypatch):
    monkeypatch.setattr(write_rate_limiter, "max_requests", 3)

    r1 = client.post("/tasks", json={"title": "RL 1"}, headers=AUTH_HEADERS)
    assert r1.status_code == 201
    task_id = r1.json()["id"]

    r2 = client.put(f"/tasks/{task_id}", json={"completed": True}, headers=AUTH_HEADERS)
    assert r2.status_code == 200

    r3 = client.delete(f"/tasks/{task_id}", headers=AUTH_HEADERS)
    assert r3.status_code == 204

    r4 = client.post("/tasks", json={"title": "RL 4 blocked"}, headers=AUTH_HEADERS)
    assert r4.status_code == 429
    assert int(r4.headers["Retry-After"]) >= 1

    # GET endpoints are not rate-limited
    assert client.get("/tasks").status_code == 200
