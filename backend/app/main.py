from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.config import settings
from app.database import Base, engine
from app.routers import (
    analytics_router,
    assessments_router,
    assistant_router,
    auth_router,
    dashboard_router,
    materials_router,
    onboarding_router,
    research_router,
    revisions_router,
    topics_router,
)


def init_db():
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "learning_sessions" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("learning_sessions")}
        if "revision_method" not in cols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE learning_sessions ADD COLUMN revision_method VARCHAR(40) NOT NULL DEFAULT 'active_recall'")
                )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="MEMORA AI — Intelligent Knowledge Decay Prediction & Adaptive Learning API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(onboarding_router.router)
app.include_router(materials_router.router)
app.include_router(topics_router.router)
app.include_router(assessments_router.router)
app.include_router(analytics_router.router)
app.include_router(revisions_router.router)
app.include_router(assistant_router.router)
app.include_router(dashboard_router.router)
app.include_router(research_router.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "llm_configured": settings.has_llm_key,
    }
