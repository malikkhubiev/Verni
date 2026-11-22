from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .paths import STATIC_DIR
from .publish import publish_status, start_auto_publish
from .service import service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    service.migrate()
    start_auto_publish()
    yield


app = FastAPI(title="Редактор курса «Верни себе себя»", lifespan=lifespan)


class DayPatch(BaseModel):
    title: str | None = None
    goal: str | None = None


class DaysReorder(BaseModel):
    order: list[int] = Field(min_length=1)


class BlockCreate(BaseModel):
    title: str = Field(min_length=1)
    goal: str = ""
    body_md: str = ""
    summary_md: str = ""


class BlockPatch(BaseModel):
    title: str | None = None
    goal: str | None = None
    body_md: str | None = None
    summary_md: str | None = None


class PracticePatch(BaseModel):
    title: str | None = None
    goal: str | None = None
    body_md: str | None = None
    summary_md: str | None = None


class CompletionPatch(BaseModel):
    body_md: str | None = None


class PracticeStepCreate(BaseModel):
    """H4-шаг внутри практики (не отдельный раздел дня)."""

    title: str = Field(min_length=1)
    body_md: str = ""


class PracticeStepPatch(BaseModel):
    title: str | None = None
    body_md: str | None = None


class PhilosophyPatch(BaseModel):
    body_md: str = ""


@app.get("/api/course")
def get_course() -> dict[str, Any]:
    return service.get_course()


@app.get("/api/philosophy")
def get_philosophy() -> dict[str, str]:
    return service.get_philosophy()


@app.put("/api/philosophy/{key}")
def put_philosophy(key: str, body: PhilosophyPatch) -> dict[str, Any]:
    try:
        philosophy = service.update_philosophy(key, body.body_md)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "philosophy": philosophy}


@app.post("/api/migrate")
def migrate() -> dict[str, Any]:
    return service.migrate()


@app.get("/api/publish/status")
def get_publish_status() -> dict[str, Any]:
    return publish_status()


@app.put("/api/days/reorder")
def reorder_days(body: DaysReorder) -> dict[str, Any]:
    try:
        course = service.reorder_days(body.order)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "course": course}


@app.patch("/api/days/{day_num}")
def patch_day(day_num: int, body: DayPatch) -> dict[str, Any]:
    try:
        day = service.update_day(day_num, title=body.title, goal=body.goal)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "day": day, "course": service.get_course()}


@app.post("/api/days/{day_num}/blocks")
def create_block(day_num: int, body: BlockCreate) -> dict[str, Any]:
    try:
        block = service.add_block(
            day_num,
            title=body.title,
            goal=body.goal,
            body_md=body.body_md,
            summary_md=body.summary_md,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "block": block, "course": service.get_course()}


@app.patch("/api/days/{day_num}/blocks/{block_num}")
def patch_block(day_num: int, block_num: int, body: BlockPatch) -> dict[str, Any]:
    try:
        block = service.update_block(
            day_num,
            block_num,
            title=body.title,
            goal=body.goal,
            body_md=body.body_md,
            summary_md=body.summary_md,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "block": block, "course": service.get_course()}


@app.delete("/api/days/{day_num}/blocks/{block_num}")
def remove_block(day_num: int, block_num: int) -> dict[str, Any]:
    try:
        service.delete_block(day_num, block_num)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "course": service.get_course()}


@app.patch("/api/days/{day_num}/practice")
def patch_practice(day_num: int, body: PracticePatch) -> dict[str, Any]:
    try:
        practice = service.update_practice(
            day_num,
            title=body.title,
            goal=body.goal,
            body_md=body.body_md,
            summary_md=body.summary_md,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "practice": practice, "course": service.get_course()}


@app.patch("/api/days/{day_num}/completion")
def patch_completion(day_num: int, body: CompletionPatch) -> dict[str, Any]:
    try:
        completion = service.update_completion(day_num, body_md=body.body_md)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "completion": completion, "course": service.get_course()}


@app.post("/api/days/{day_num}/practice/steps")
def create_practice_step(day_num: int, body: PracticeStepCreate) -> dict[str, Any]:
    try:
        item = service.add_practice_step(
            day_num, title=body.title, body_md=body.body_md
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "item": item, "course": service.get_course()}


@app.patch("/api/days/{day_num}/practice/steps/{item_num}")
def patch_practice_step(
    day_num: int, item_num: int, body: PracticeStepPatch
) -> dict[str, Any]:
    try:
        item = service.update_practice_step(
            day_num, item_num, title=body.title, body_md=body.body_md
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "item": item, "course": service.get_course()}


@app.delete("/api/days/{day_num}/practice/steps/{item_num}")
def remove_practice_step(day_num: int, item_num: int) -> dict[str, Any]:
    try:
        service.delete_practice_step(day_num, item_num)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True, "course": service.get_course()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "index.html",
        headers={"Cache-Control": "no-store"},
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
