"""Personalised job recommendations: ANN candidate retrieval on the resume embedding, then full explainable scoring."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Application, Job, Resume, User
from .matching import MatchInput, score_job
from .search import visible_jobs
from .vectors import nearest

CANDIDATES = 120


def match_input(user: User, resume: Resume) -> MatchInput:
    return MatchInput(skills=resume.skills or [], years=resume.years_experience or 0.0,
                      embedding=list(resume.embedding) if resume.embedding is not None else None, prefs=user.preferences or {})


def active_resume(db: Session, user_id: int) -> Resume | None:
    return db.scalar(select(Resume).where(Resume.user_id == user_id, Resume.is_active.is_(True)).order_by(Resume.id.desc()))


def recommend(db: Session, user: User, resume: Resume, limit: int = 10, exclude_tracked: bool = True) -> list[dict]:
    stmt = visible_jobs(user.id)
    if exclude_tracked:
        tracked = select(Application.job_id).where(Application.user_id == user.id, Application.job_id.is_not(None))
        stmt = stmt.where(Job.id.not_in(tracked))
    hits = nearest(db, stmt, Job, list(resume.embedding), CANDIDATES) if resume.embedding is not None else []
    inp = match_input(user, resume)
    out = [{"job": j, "match": score_job(inp, j)} for j, _ in hits]
    out.sort(key=lambda x: -x["match"]["score"])
    return out[:limit]
