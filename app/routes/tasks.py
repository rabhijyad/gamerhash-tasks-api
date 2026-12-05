from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, field_validator, model_validator

from app import store
from app.dependencies import require_api_key, write_rate_limiter

router = APIRouter()

_write_dependencies = [Depends(require_api_key), Depends(write_rate_limiter)]


def _validate_non_empty_title(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("title must be a non-empty string")
    return stripped


class TaskCreate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def title_must_be_non_empty(cls, value: str) -> str:
        return _validate_non_empty_title(value)


class TaskUpdate(BaseModel):
    title: str | None = None
    completed: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_be_non_empty_when_provided(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_non_empty_title(value)

    @model_validator(mode="after")
    def validate_update_fields(self) -> "TaskUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided for update")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title must be a non-empty string")
        if "completed" in self.model_fields_set and self.completed is None:
            raise ValueError("completed must not be null")
        return self


@router.get("/")
def list_tasks(
    response: Response,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    response.headers["X-Total-Count"] = str(store.count_all())
    return store.get_all(limit=limit, offset=offset)


@router.get("/search")
def search_tasks(q: str = ""):
    return store.search_by_title(q)


@router.get("/{task_id}")
def get_task(task_id: int):
    task = store.get_by_id(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/", status_code=201, dependencies=_write_dependencies)
def create_task(payload: TaskCreate):
    return store.insert(payload.title)


@router.put("/{task_id}", dependencies=_write_dependencies)
def update_task(task_id: int, payload: TaskUpdate):
    changes = payload.model_dump(exclude_unset=True)
    updated = store.update(task_id, changes)
    if updated is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated


@router.delete("/{task_id}", status_code=204, dependencies=_write_dependencies)
def delete_task(task_id: int):
    deleted = store.remove(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")
