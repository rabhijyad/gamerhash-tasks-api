from fastapi import FastAPI

from app.routes import tasks

app = FastAPI(title="Tasks API — Python Backend Skill Test")

app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])


@app.get("/health")
def health():
    return {"status": "ok"}
