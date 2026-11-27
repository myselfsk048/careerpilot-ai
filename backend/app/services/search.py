"""Hybrid semantic job search: pgvector candidate retrieval + keyword re-ranking + structured filters."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Job
from .embeddings import get_embedder, tokenize
from .taxonomy import extract_skills, match_role
from .vectors import nearest

POOL = 300


def visible_jobs(user_id: int):
    return select(Job).where(or_(Job.owner_id.is_(None), Job.owner_id == user_id))


def expand_query(q: str) -> tuple[str, list[str]]:
    """Role-aware query expansion: 'backend developer' also searches for its core skills."""
    role = match_role(q)
    if not role:
        return q, []
    have = set(extract_skills(q))
    extra = [s for s in role.core[:5] if s not in have]
    return q + "\n" + " ".join(extra) + "\n" + role.name, extra


def _keyword_score(q_tokens: set[str], job: Job) -> float:
    if not q_tokens:
        return 0.0
    title = set(tokenize(job.title))
    comp = set(tokenize(job.company))
    skills = set(tokenize(" ".join((job.required_skills or []) + (job.preferred_skills or []))))
    body = set(tokenize(job.description[:1500]))
    s = 0.0
    for t in q_tokens:
        s += 3.0 * (t in title) + 2.0 * (t in skills) + 1.0 * (t in comp) + 0.5 * (t in body)
    return min(1.0, s / (4.5 * len(q_tokens)))


def search_jobs(db: Session, user_id: int, *, q: str = "", remote: bool | None = None, location: str = "",
                min_salary: int | None = None, seniority: str = "", skills: list[str] | None = None,
                limit: int = 20, offset: int = 0) -> dict:
    stmt = visible_jobs(user_id)
    if remote is not None:
        stmt = stmt.where(Job.remote.is_(remote))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location}%"))
    if min_salary:
        stmt = stmt.where(or_(Job.salary_max.is_(None), Job.salary_max >= min_salary))
    if seniority:
        stmt = stmt.where(Job.seniority == seniority)

    expanded: list[str] = []
    q = (q or "").strip()
    if q:
        text, expanded = expand_query(q)
        qvec = get_embedder().embed_one(text)
        hits = nearest(db, stmt, Job, qvec, POOL)
        q_tokens = set(tokenize(q))
        ranked = []
        for job, sim in hits:
            sim_n = max(0.0, min(1.0, (sim - 0.02) / 0.8))
            kw = _keyword_score(q_tokens, job)
            ranked.append((job, 0.65 * sim_n + 0.35 * kw, sim_n, kw))
        ranked.sort(key=lambda x: -x[1])
    else:
        rows = db.scalars(stmt.order_by(Job.created_at.desc(), Job.id.desc()).limit(POOL)).all()
        ranked = [(j, 0.0, 0.0, 0.0) for j in rows]

    if skills:
        want = set(skills)
        ranked = [r for r in ranked if want & set((r[0].required_skills or []) + (r[0].preferred_skills or []))]
    total = len(ranked)
    page = ranked[offset: offset + limit]
    return {
        "total": total,
        "expanded_with": expanded,
        "items": [{"job": j, "relevance": round(rel, 3), "semantic": round(sem, 3), "keyword": round(kw, 3)} for j, rel, sem, kw in page],
    }
