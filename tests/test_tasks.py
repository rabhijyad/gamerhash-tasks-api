from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_tasks():
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


# TODO (candidate): add tests covering:
# - creating several tasks in a row doesn't cause their `tags` to keep growing
#   into each other (mutable default argument bug)
# - searching with a title containing a single quote (e.g. "O'Brien's task")
#   doesn't break or leak unintended results (SQL injection)
# - firing many concurrent POST /tasks requests never produces two tasks with
#   the same id (race condition)
# - sending an update that would raise an internal error surfaces a real 500,
#   not a misleading 404 (bare except swallowing errors)
# - any Part 2 features you implement (validation, pagination, rate limiting,
#   auth dependency)
