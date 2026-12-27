import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .brand_policy import seed_default_brand_configs
from .config import ROOT_DIR, get_settings
from .database import get_session_factory, init_db
from .logging_utils import get_logger, log_event
from .reminder_engine import process_due_reminders
from .routers import brands, conversations, dashboard, eval as eval_router, eval_runner, tms, voice

logger = get_logger("main")


async def _reminder_scheduler_loop(stop_event: asyncio.Event):
    while not stop_event.is_set():
        try:
            db = get_session_factory()()
            try:
                res = process_due_reminders(db)
                if res["sent"] or res["escalated"]:
                    log_event(logger, "INFO", "Reminder sweep completed", **res)
            finally:
                db.close()
        except Exception as exc:
            log_event(logger, "WARNING", "Reminder sweep error", error=str(exc))
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=30.0)
        except asyncio.TimeoutError:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = get_session_factory()()
    try:
        seed_default_brand_configs(db)
    finally:
        db.close()
    stop_event = asyncio.Event()
    task = asyncio.create_task(_reminder_scheduler_loop(stop_event))
    log_event(logger, "INFO", "Dellivery NDR Rescue API started")
    yield
    stop_event.set()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


settings = get_settings()
app = FastAPI(
    title="Dellivery NDR Rescue API",
    version="1.0.0",
    description="Multilingual AI NDR rescue engine with idempotent TMS write-back and operations console.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "dellivery-ndr-rescue",
        "eval_endpoints_enabled": settings.enable_eval_endpoints,
        "llm_provider": settings.llm_provider,
    }


app.include_router(eval_router.router)
app.include_router(dashboard.router)
app.include_router(conversations.router)
app.include_router(tms.router)
app.include_router(eval_runner.router)
app.include_router(brands.router)
app.include_router(voice.router)

# Serve production frontend build if present
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
