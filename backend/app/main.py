"""ALaw FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import init_db
from .routers import cases, documents, mevzuat, package, passages, prepare, rehearsal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.generated_dir).mkdir(parents=True, exist_ok=True)
    await init_db()
    if settings.demo_mode:
        from .services.demo_service import seed_demo_case

        await seed_demo_case()
        logger.info("DEMO_MODE active: prebuilt demo package will be served, no LLM calls")
    yield


app = FastAPI(
    title="ALaw API",
    description="AI destekli hukuki dosya hazırlık ve prova asistanı — hazırlık aracıdır, hukuki tavsiye değildir.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cases.router)
app.include_router(documents.router)
app.include_router(passages.router)
app.include_router(prepare.router)
app.include_router(package.router)
app.include_router(rehearsal.router)
app.include_router(mevzuat.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "demo_mode": get_settings().demo_mode}
