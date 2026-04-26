"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db, engine
from .config import settings
from .utils.exceptions import register_exception_handlers
from .routers import ingest, index, records, export, governance

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow frontend dev server and production origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # lightweight: no auth, open for demo/small team
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

# Include routers
app.include_router(ingest.router)
app.include_router(index.router)
app.include_router(records.router)
app.include_router(export.router)
app.include_router(governance.router)


@app.on_event("startup")
def startup():
    init_db()


@app.get("/api/health")
def health():
    """Basic liveness check."""
    return {"status": "ok", "version": settings.app_version}


@app.get("/api/health/ready")
def health_ready():
    """Readiness check including database connectivity."""
    db_ok = False
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ready" if db_ok else "not_ready",
        "database": "ok" if db_ok else "error",
        "version": settings.app_version,
    }


@app.get("/")
def root():
    return {"message": settings.app_name, "docs": "/docs"}
