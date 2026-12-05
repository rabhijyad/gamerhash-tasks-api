from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import store

router = APIRouter()


class TaskCreate(BaseModel):
    title: str


class TaskUpdate(BaseModel):
    title: str | None = None
    completed: bool | None = None


@router.get("/")
def list_tasks():
    return store.get_all()


@router.get("/search")
def search_tasks(q: str = ""):
    return store.search_by_title(q)


@router.get("/{task_id}")
def get_task(task_id: int):
    task = store.get_by_id(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/", status_code=201)
def create_task(payload: TaskCreate):
    return store.insert(payload.title)


@router.put("/{task_id}")
def update_task(task_id: int, payload: TaskUpdate):
    changes = payload.model_dump(exclude_unset=True)
    updated = store.update(task_id, changes)
    if updated is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int):
    deleted = store.remove(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")
