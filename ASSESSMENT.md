# Backend (Python) Skill Test

## 🩹 Part 1 — Find and Fix the Bugs

The API has **several real issues** hiding in it — spanning data safety, security,
concurrency, and error handling. We're not going to point out exactly where they
are; part of the exercise is finding them the way you would in a real code review
or while writing tests.

To guide your investigation, here's what should hold true in a **correct**
implementation — if any of these don't, there's a bug to fix:

- [ ] Creating several tasks in a row shouldn't cause unrelated tasks to end up sharing state with each other.
- [ ] Searching for a task by title should behave safely no matter what characters are in the search text — including quotes or SQL-like syntax.
- [ ] Firing many `POST /tasks` requests at the same time should never result in two tasks getting the same id.
- [ ] When something genuinely goes wrong on the server, the API should surface a real error — not silently return a misleading "not found."

> 💡 Tip: Writing a quick script (or test) that creates a few tasks back-to-back, another that searches using an unusual title, and another that fires several creates concurrently, will surface most of these faster than reading top to bottom.

For each bug you find, briefly explain in your `NOTES.md`:
- What was wrong
- Why it was a problem (what could go wrong in production, under real traffic or real user input)
- How you fixed it

---

## ✨ Part 2 — Add Features

Once the API is correct, extend it with the following:

1. **Input validation** — enforce that `title` is a required, non-empty string on create and update (Pydantic validators/constraints are a natural fit here), returning a clear `422`/`400` with a descriptive error body on invalid input.
2. **Pagination** — support `GET /tasks?limit=&offset=` (or cursor-based, your call) so clients can page through large task lists instead of always getting everything back.
3. **Rate limiting** — apply basic rate limiting to the write endpoints (`POST`/`PUT`/`DELETE`), returning `429` once a client exceeds the limit.
4. **Auth dependency** — protect the write endpoints behind a simple API key check (e.g. an `x-api-key` header, validated via a FastAPI dependency), returning `401` when it's missing or invalid. `GET` endpoints can stay open.

You don't need to gold-plate every feature — working, well-tested, reasonably clean code for all four is the goal. If you run out of time, implement as many as you can and note what's left in `NOTES.md`.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Runtime | Python 3.11+ |
| Framework | FastAPI |
| Storage | SQLite (stdlib `sqlite3`, in-memory) |
| Testing | Pytest + FastAPI's `TestClient` |

You're welcome to bring in small, well-justified libraries (a rate-limiter, etc.) — just note your choices in `NOTES.md`. Swapping SQLite for a different database is not required, but you're welcome to if you'd rather — just make sure `pytest` still works without external setup.

---

## ✅ Evaluation Criteria

| Criteria | What we're looking for |
|---|---|
| **Correctness** | Bugs are actually fixed, not just papered over |
| **Security awareness** | Parameterized queries, no swallowed exceptions, safe handling of user input |
| **Python idioms** | Awareness of classic footguns (mutable defaults, bare `except`), clean use of FastAPI/Pydantic |
| **Testing** | Meaningful tests covering both the fixes and the new features, including at least one concurrency test |
| **Communication** | Clear `NOTES.md` explaining what you found and why you made the choices you did |

---
