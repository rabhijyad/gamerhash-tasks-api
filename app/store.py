"""In-memory SQLite store for the Tasks API.

A single shared in-memory SQLite database stands in for a real database, with a
small artificial delay on each operation to simulate a real round-trip.
"""

import sqlite3
import threading
import time

_db = sqlite3.connect(":memory:", check_same_thread=False)
_lock = threading.Lock()

with _lock:
    _db.execute(
        """
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            tags TEXT NOT NULL DEFAULT ''
        )
        """
    )
    _db.execute(
        "INSERT INTO tasks (id, title, completed, tags) VALUES (1, 'Read the task description carefully', 1, '')"
    )
    _db.execute(
        "INSERT INTO tasks (id, title, completed, tags) VALUES (2, 'Find the bugs in Part 1', 0, '')"
    )
    _db.commit()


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


def _fetch_by_id(task_id):
    cursor = _db.execute(
        "SELECT id, title, completed, tags FROM tasks WHERE id = ?", (task_id,)
    )
    row = cursor.fetchone()
    return _row_to_dict(row) if row else None


def get_all(limit=None, offset=0):
    _simulate_latency()
    with _lock:
        if limit is None:
            cursor = _db.execute(
                "SELECT id, title, completed, tags FROM tasks ORDER BY id"
            )
        else:
            cursor = _db.execute(
                "SELECT id, title, completed, tags FROM tasks ORDER BY id LIMIT ? OFFSET ?",
                (limit, offset),
            )
        rows = cursor.fetchall()
    return [_row_to_dict(row) for row in rows]


def count_all():
    with _lock:
        cursor = _db.execute("SELECT COUNT(*) FROM tasks")
        return cursor.fetchone()[0]


def get_by_id(task_id):
    _simulate_latency()
    with _lock:
        return _fetch_by_id(task_id)


def search_by_title(query):
    _simulate_latency()
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    with _lock:
        cursor = _db.execute(
            "SELECT id, title, completed, tags FROM tasks WHERE title LIKE ? ESCAPE '\\' ORDER BY id",
            (pattern,),
        )
        rows = cursor.fetchall()
    return [_row_to_dict(row) for row in rows]


def insert(title, tags=None):
    task_tags = ["new"] if tags is None else [*tags, "new"]
    tags_str = ",".join(task_tags)

    _simulate_latency()  # simulates the round-trip to persist the new row
    with _lock:
        cursor = _db.execute(
            "INSERT INTO tasks (title, completed, tags) VALUES (?, 0, ?)",
            (title, tags_str),
        )
        task_id = cursor.lastrowid
        _db.commit()
        return _fetch_by_id(task_id)


def update(task_id, changes):
    _simulate_latency()
    with _lock:
        task = _fetch_by_id(task_id)
        if task is None:
            return None

        title = changes.get("title", task["title"])
        completed = changes.get("completed", task["completed"])

        _db.execute(
            "UPDATE tasks SET title = ?, completed = ? WHERE id = ?",
            (title, int(completed), task_id),
        )
        _db.commit()
        return _fetch_by_id(task_id)


def remove(task_id):
    _simulate_latency()
    with _lock:
        cursor = _db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        _db.commit()
        return cursor.rowcount > 0
