# Engineering Notes — Tasks API Assessment

## Part 1 — Bug Investigation & Fixes

### 1. Shared State Across Sequential Task Creations (Mutable Default Argument)
- **What was wrong:** `app/store.py:insert(title, tags=[])` used a mutable list literal (`[]`) as a default parameter value and mutated it with `tags.append("new")`.
- **Why it is a problem in production:** Python evaluates default arguments once at function definition time, not per call. Every request using the default shared and grew the same list in memory (`["new"]`, `["new", "new"]`, ...), leaking state across unrelated requests and inflating stored `tags` indefinitely.
- **How it was fixed:** Changed the default to `tags=None` and created a fresh list on every call (`task_tags = ["new"] if tags is None else [*tags, "new"]`), avoiding mutation of both module-level state and any caller-supplied list.

### 2. Unsafe Search Queries (SQL Injection & Unescaped `LIKE` Wildcards)
- **What was wrong:** `app/store.py:search_by_title(query)` constructed SQL using an f-string (`f"... WHERE title LIKE '%{query}%'"`).
- **Why it is a problem in production:** Any apostrophe in user input (e.g., `"O'Brien's task"`) causes a `sqlite3.OperationalError` (`500`), while crafted input such as `' OR '1'='1` alters query semantics and returns unintended rows. Additionally, unescaped `%` and `_` characters behave as wildcards instead of literal characters.
- **How it was fixed:** Escaped `\`, `%`, and `_` in `query` and switched to a parameterized query with `ESCAPE '\'`:
  ```sql
  SELECT id, title, completed, tags FROM tasks WHERE title LIKE ? ESCAPE '\' ORDER BY id
  ```

### 3. Duplicate IDs / Collisions Under Concurrent `POST /tasks`
- **What was wrong:** `app/store.py:insert` read `_counter["next_id"]`, slept in `_simulate_latency()`, and only incremented `_counter["next_id"]` afterward. In addition, a single shared `sqlite3` connection (`check_same_thread=False`) was accessed by multiple worker threads without synchronization.
- **Why it is a problem in production:** Concurrent requests read the same `next_id` before any thread updated `_counter`, failing with `sqlite3.IntegrityError: UNIQUE constraint failed: tasks.id` (or overwriting/duplicating IDs in non-keyed stores). Concurrent unsynchronized use of one `sqlite3.Connection` can also interleave transactions and raise database errors under load.
- **How it was fixed:** Added a module-level `threading.Lock()` (`_lock`) around all database reads, writes, and commits, removed `_counter`, and switched the `tasks.id` column to `INTEGER PRIMARY KEY AUTOINCREMENT` so SQLite allocates unique IDs atomically (`cursor.lastrowid`) inside the lock.

### 4. Swallowed Server Errors Masquerading as `404 Not Found`
- **What was wrong:** `app/store.py:update` wrapped its body in a bare `except: return None`, and `app/routes/tasks.py:update_task` mapped any `None` return value to `HTTPException(status_code=404, detail="Task not found")`.
- **Why it is a problem in production:** Any real server failure (`sqlite3.OperationalError`, `TypeError` from unexpected values, disk/lock failures) was silently converted into a `404` client error. Callers were misled into thinking their task did not exist, and operators lost visibility into `500` server errors.
- **How it was fixed:** Removed the bare `except:` block. `update` now returns `None` only when `_fetch_by_id(task_id)` finds no matching row; unexpected exceptions propagate so FastAPI surfaces a real `500 Internal Server Error`.

---

## Part 2 — Feature Additions & Design Choices

### 1. Input Validation (`app/routes/tasks.py`)
- **`TaskCreate`:** Added a Pydantic `@field_validator("title")` that strips leading/trailing whitespace and rejects empty or whitespace-only strings (`""`, `"   "`) with `422 Unprocessable Entity`. Missing or `null` `title` is also rejected with `422`.
- **`TaskUpdate`:** Preserved the starter API's partial-update behavior (`exclude_unset=True`, so `{"completed": true}` continues to work without forcing clients to resend `title`), while validating that:
  - At least one field is provided (`{}` is rejected with `422`).
  - Whenever `title` is present in the payload, it is non-null and non-empty after stripping.
  - Whenever `completed` is present in the payload, it is non-null.

### 2. Pagination (`GET /tasks?limit=&offset=`)
- Added `limit: int = Query(default=20, ge=1, le=100)` and `offset: int = Query(default=0, ge=0)` to `GET /tasks`, backed by SQL `ORDER BY id LIMIT ? OFFSET ?` in `app/store.py:get_all`.
- Kept the response body as a JSON array (rather than wrapping in `{items, total}`) so the existing contract tested by `test_list_tasks` remains compatible, and added an `X-Total-Count` response header so clients can compute page counts.
- *Trade-off:* Offset pagination is simple and matches `limit`/`offset` conventions, though under heavy concurrent inserts/deletes cursor pagination (`after_id`) would avoid page drift.

### 3. API Key Authentication (`app/dependencies.py`)
- Implemented `require_api_key` reading the `x-api-key` header with `Header(default=None, alias="x-api-key")` so missing headers return **`401 Unauthorized`** (rather than FastAPI's default `422`).
- Uses `secrets.compare_digest` against `TASKS_API_KEY` (defaulting to `"dev-secret-key"` for local development and tests).
- Applied to `POST /tasks`, `PUT /tasks/{task_id}`, and `DELETE /tasks/{task_id}`; all `GET` endpoints remain open.

### 4. Write-Endpoint Rate Limiting (`app/dependencies.py`)
- Implemented a thread-safe in-memory sliding-window `RateLimiter` keyed by client IP (`request.client.host`) using `collections.deque`, `time.monotonic()`, and `threading.Lock()`.
- Default limits are `30` write requests per `60` seconds (configurable via `TASKS_RATE_LIMIT_MAX` and `TASKS_RATE_LIMIT_WINDOW`), returning **`429 Too Many Requests`** with a `Retry-After` header when exceeded.
- Applied after `require_api_key` on `POST`, `PUT`, and `DELETE` so unauthenticated callers fail with `401` before consuming quota.
- *Trade-off:* An in-memory per-process limiter works cleanly for a single-instance service; multi-worker deployments would move this state to Redis.

---

## Running Locally & Testing

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Run the test suite
pytest -v

# Start the API server
uvicorn app.main:app --reload
```

### Example Authenticated Write Request
Default local API key: `dev-secret-key` (override with `TASKS_API_KEY`).

```bash
curl -X POST http://localhost:8000/tasks/ \
  -H "Content-Type: application/json" \
  -H "x-api-key: dev-secret-key" \
  -d '{"title": "Ship the API"}'
```
