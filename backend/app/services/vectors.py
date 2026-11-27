"""Vector similarity retrieval. Uses pgvector (cosine distance, HNSW index) on PostgreSQL and an
exact NumPy fallback on other dialects (used by the SQLite test suite)."""
import numpy as np
from sqlalchemy import Select
from sqlalchemy.orm import Session


def is_pg(db: Session) -> bool:
    return db.bind.dialect.name == "postgresql"


def nearest(db: Session, stmt: Select, model, vec: list[float], limit: int) -> list[tuple[object, float]]:
    """Run `stmt` (a select(model) with filters already applied) and return [(row, cosine_similarity)] best first."""
    col = model.embedding
    stmt = stmt.where(col.is_not(None))
    if is_pg(db):
        dist = col.cosine_distance(vec).label("dist")
        rows = db.execute(stmt.add_columns(dist).order_by(dist).limit(limit)).all()
        return [(r[0], 1.0 - float(r[1])) for r in rows]
    rows = db.scalars(stmt).all()
    if not rows:
        return []
    q = np.asarray(vec, dtype=np.float64)
    mat = np.asarray([r.embedding for r in rows], dtype=np.float64)
    sims = mat @ q / ((np.linalg.norm(mat, axis=1) * np.linalg.norm(q)) + 1e-12)
    order = np.argsort(-sims)[:limit]
    return [(rows[i], float(sims[i])) for i in order]
