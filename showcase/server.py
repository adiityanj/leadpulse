import asyncio
import logging
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import UUID
from weakref import WeakValueDictionary

from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import (
    BaseModel,
    ConfigDict,
    NonNegativeInt,
    StrictBool,
    ValidationError,
    field_validator,
)

from .policy import SAMPLES, FAQ, Fixture
from .store import Store, is_busy

ROOT = Path(__file__).parent


class Timing(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    n: NonNegativeInt
    correct: NonNegativeInt
    p50_us: float
    p95_us: float


Counts = tuple[NonNegativeInt, NonNegativeInt]


class PanelSummary(BaseModel):
    mode: Literal["fixture-v1"]
    run: datetime
    held_baseline: Timing
    held_guarded: Timing
    operations: Counts
    duplicate: Counts
    timeout: Counts
    reject_write: Counts


class FixtureReport(BaseModel):
    summary: PanelSummary


def panel_summary():
    # The optional local benchmark must never prevent staff from opening the desk.
    try:
        data = (ROOT / "results.json").read_bytes()
        return FixtureReport.model_validate_json(data, strict=True).summary
    except (OSError, ValidationError):
        return None


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: UUID
    sample: str
    consent: StrictBool

    @field_validator("sample")
    @classmethod
    def known(cls, value):
        if value not in SAMPLES:
            raise ValueError
        return value

    @field_validator("consent")
    @classmethod
    def agreed(cls, value):
        if not value:
            raise ValueError
        return value


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["approve", "save", "reject"]
    route: Literal["Billing", "Support", "Specialist"]
    draft: str
    revision: int

    @field_validator("draft")
    @classmethod
    def synthetic(cls, value):
        if len(value) > 350 or re.search(
            r"@|https?:|[0-9]{5}|[a-zA-Z0-9_-]{28}|password|api.key|bearer", value, re.I
        ):
            raise ValueError
        return " ".join(value.split())


def create(path, staff, provider=None, worker=True):
    store = Store(path)
    provider = provider or Fixture()
    intake_locks = WeakValueDictionary()

    async def run():
        while True:
            try:
                await store.tick()
                app.state.healthy = True
            except Exception as exc:
                app.state.healthy = False
                logging.error("Local queue unavailable (%s)", type(exc).__name__)
                await asyncio.sleep(2)
            await asyncio.sleep(0.25)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(run()) if worker else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, openapi_url=None)
    app.state.store = store
    app.state.healthy = True
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def headers(request, call_next):
        if request.method == "POST" and (
            not request.headers.get("content-length", "").isdigit()
            or int(request.headers["content-length"]) > 4096
        ):
            return JSONResponse({}, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Check consent, sample and synthetic fields."}, 422)

    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(request, exc):
        if not is_busy(exc):
            raise exc
        return JSONResponse(
            {"detail": "Local database busy. Retry the same request."},
            status_code=503,
            headers={"Retry-After": "1"},
        )

    def tenant(authorization: str = Header("")):
        for token, org in staff.items():
            if token and secrets.compare_digest(
                authorization.encode(), ("Bearer " + token).encode()
            ):
                return org
        raise HTTPException(401, "Enter the current staff key")

    @app.get("/")
    def home():
        return FileResponse(ROOT / "web/index.html")

    app.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")

    @app.get("/desk")
    def desk(t=Depends(tenant)):
        return dict(
            rows=store.rows(t),
            samples=SAMPLES,
            faq=FAQ,
            mode=provider.name,
            healthy=app.state.healthy,
            report=panel_summary(),
        )

    @app.post("/requests")
    async def submit(data: Input, t=Depends(tenant)):
        i = str(data.id)
        # Coalesce in-flight replays in this process. Waiters retain the lock
        # until the last one exits. Never hold a SQLite transaction across await.
        lock = intake_locks.setdefault((t, i), asyncio.Lock())
        async with lock:
            with store.tx(write=False) as db:
                existing = store.get(db, t, i)
            decision = None if existing else await provider.suggest(SAMPLES[data.sample])
            return store.intake(t, i, data.sample, decision, provider.name)

    @app.post("/requests/{i}")
    async def review(i: UUID, data: Review, t=Depends(tenant)):
        return store.review(t, str(i), **data.model_dump())

    return app
