"""In-memory SQLite store for the Tasks API.

A single shared in-memory SQLite database stands in for a real database, with a
small artificial delay on each operation to simulate a real round-trip.
"""

import sqlite3
import time

_db = sqlite3.connect(":memory:", check_same_thread=False)
_db.execute(
    """
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        completed INTEGER NOT NULL DEFAULT 0,
        tags TEXT NOT NULL DEFAULT ''
    )
    """
)
_db.execute("INSERT INTO tasks (id, title, completed, tags) VALUES (1, 'Read the task description carefully', 1, '')")
_db.execute("INSERT INTO tasks (id, title, completed, tags) VALUES (2, 'Find the bugs in Part 1', 0, '')")
_db.commit()

_counter = {"next_id": 3}


def _simulate_latency():
    time.sleep(0.02)


def _row_to_dict(row):
    task_id, title, completed, tags = row
    return {
        "id": task_id,
        "title": title,
        "completed": bool(completed),
        "tags": tags.split(",") if tags else [],
    }


def get_all():
    _simulate_latency()
    cursor = _db.execute("SELECT id, title, completed, tags FROM tasks ORDER BY id")
    return [_row_to_dict(row) for row in cursor.fetchall()]


def get_by_id(task_id):
    _simulate_latency()
    cursor = _db.execute(
        "SELECT id, title, completed, tags FROM tasks WHERE id = ?", (task_id,)
    )
    row = cursor.fetchone()
    return _row_to_dict(row) if row else None


def search_by_title(query):
    _simulate_latency()
    sql = f"SELECT id, title, completed, tags FROM tasks WHERE title LIKE '%{query}%'"
    cursor = _db.execute(sql)
    return [_row_to_dict(row) for row in cursor.fetchall()]


def insert(title, tags=[]):
    tags.append("new")

    task_id = _counter["next_id"]
    _simulate_latency()  # simulates the round-trip to persist the new row
    _counter["next_id"] = task_id + 1

    tags_str = ",".join(tags)
    _db.execute(
        "INSERT INTO tasks (id, title, completed, tags) VALUES (?, ?, 0, ?)",
        (task_id, title, tags_str),
    )
    _db.commit()
    return get_by_id(task_id)


def update(task_id, changes):
    _simulate_latency()
    try:
        task = get_by_id(task_id)
        if task is None:
            return None

        title = changes.get("title", task["title"])
        completed = changes.get("completed", task["completed"])

        _db.execute(
            "UPDATE tasks SET title = ?, completed = ? WHERE id = ?",
            (title, int(completed), task_id),
        )
        _db.commit()
        return get_by_id(task_id)
    except:
        return None


def remove(task_id):
    _simulate_latency()
    cursor = _db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    _db.commit()
    return cursor.rowcount > 0
