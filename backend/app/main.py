import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .api import applications, assistant, auth, insights, jobs, resumes
from .config import settings
from .db import SessionLocal, engine
from .services.embeddings import get_embedder
from .services.llm import get_llm

settings.assert_safe()
log = logging.getLogger("careerpilot")

app = FastAPI(title="CareerPilot AI API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    return resp


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)


for r in (auth.router, resumes.router, jobs.router, applications.router, insights.router, assistant.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/api/health")
def health():
    db_ok, pgvector = False, False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
            if engine.dialect.name == "postgresql":
                pgvector = bool(db.execute(text("SELECT 1 FROM pg_extension WHERE extname='vector'")).first())
    except Exception:  # noqa: BLE001
        pass
    emb = get_embedder()
    return {
        "status": "ok" if db_ok else "degraded", "database": db_ok, "dialect": engine.dialect.name, "pgvector": pgvector,
        "embedding_model": emb.name, "llm": (get_llm().provider if get_llm() else None),
    }
