"""SQLAlchemy engine/session setup with pgvector registration on PostgreSQL."""
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
    engine = create_engine(url, **kwargs)

    if engine.dialect.name == "postgresql":

        @event.listens_for(engine, "connect")
        def _register_vector(dbapi_conn, _record):  # pragma: no cover - needs PostgreSQL
            try:
                from pgvector.psycopg import register_vector

                register_vector(dbapi_conn)
            except Exception:
                # Extension not created yet (first migration run). Safe to skip.
                dbapi_conn.rollback()

    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
