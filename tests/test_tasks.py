from concurrent.futures import ThreadPoolExecutor
import sqlite3

from fastapi.testclient import TestClient

from app import store
from app.main import app

client = TestClient(app)


def test_list_tasks():
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_tasks_do_not_share_tags():
    created = []
    for i in range(3):
        resp = client.post("/tasks", json={"title": f"Isolated task {i}"})
        assert resp.status_code == 201
        created.append(resp.json())

    for task in created:
        assert task["tags"] == ["new"]


def test_search_handles_quotes_and_sql_like_characters():
    r1 = client.post("/tasks", json={"title": "O'Brien's 100% real_task"})
    r2 = client.post("/tasks", json={"title": "Ordinary task"})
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
        return client.post("/tasks", json={"title": f"Concurrent task {idx}"})

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(create_one, range(20)))

    assert all(r.status_code == 201 for r in responses)
    ids = [r.json()["id"] for r in responses]
    assert len(set(ids)) == 20


def test_update_internal_error_returns_500_not_404(monkeypatch):
    created = client.post("/tasks", json={"title": "Update target"})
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
    resp = error_client.put(f"/tasks/{task_id}", json={"title": "Should fail"})
    assert resp.status_code == 500


def test_update_missing_task_returns_404():
    resp = client.put("/tasks/999999", json={"title": "Missing"})
    assert resp.status_code == 404
