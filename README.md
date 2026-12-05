# Backend (Python) Skill Test — Starter Codebase

This is the starter project for the Python backend skill test.

It's a small **Tasks API** (FastAPI, SQLite in-memory store): clients can list,
search, create, update, and delete tasks.

The API **runs**, but it has real bugs. Your job (Part 1) is to find and fix them.
Part 2 asks you to extend it with new features. See the full task description
(shared separately) for details.

## Project structure

```
backend-python-skill-test/
├── app/
│   ├── main.py             # FastAPI app setup
│   ├── store.py             # SQLite-backed store — several bugs live here
│   └── routes/
│       └── tasks.py          # route handlers — this is where the rest live
├── tests/
│   └── test_tasks.py         # starter test file (incomplete — extend it)
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.11+
- pip (and optionally a virtual environment)

## Getting started

```bash
python -m venv venv
source venv/bin/activate   # on Windows: venv\Scripts\activate

pip install -r requirements.txt

uvicorn app.main:app --reload   # start the API on http://localhost:8000
pytest                            # run the test suite
```

FastAPI's interactive docs are available at `http://localhost:8000/docs` once the
server is running — useful for poking at the API by hand.

## API overview

| Method | Path | Description |
|---|---|---|
| GET | `/tasks` | List all tasks |
| GET | `/tasks/search?q=` | Search tasks by title |
| POST | `/tasks` | Create a task (`{ "title": "..." }`) |
| PUT | `/tasks/{id}` | Update a task |
| DELETE | `/tasks/{id}` | Delete a task |
