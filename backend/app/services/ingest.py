"""Create resumes and jobs: analyse, embed and persist."""
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import Job, Resume, ResumeChunk
from .embeddings import get_embedder
from .job_parser import embedding_text, enrich
from .resume_analyzer import analyze_resume, chunk_resume


class DuplicateJob(Exception):
    def __init__(self, job: Job):
        self.job = job


JOB_FIELDS = ["title", "company", "location", "remote", "employment_type", "seniority", "salary_min", "salary_max",
              "currency", "description", "required_skills", "preferred_skills", "min_years", "source", "url", "content_hash"]


def create_resume(db: Session, user_id: int, filename: str, text: str) -> Resume:
    emb = get_embedder()
    analysis = analyze_resume(text)
    db.execute(update(Resume).where(Resume.user_id == user_id).values(is_active=False))
    resume = Resume(
        user_id=user_id, filename=filename[:255], raw_text=text, analysis=analysis, skills=analysis["skills"],
        years_experience=analysis["years_experience"], embedding=emb.embed_one(text[:12000]),
        embedding_model=emb.name, is_active=True,
    )
    db.add(resume)
    db.flush()
    chunks = chunk_resume(text)
    if chunks:
        vecs = emb.embed([c["text"] for c in chunks])
        for i, (c, v) in enumerate(zip(chunks, vecs)):
            db.add(ResumeChunk(resume_id=resume.id, user_id=user_id, idx=i, section=c["section"], text=c["text"], embedding=v))
    db.commit()
    db.refresh(resume)
    return resume


def create_job(db: Session, owner_id: int | None, data: dict, *, skip_duplicates: bool = False) -> Job:
    d = enrich(data)
    existing = db.scalar(select(Job).where(Job.owner_id == owner_id if owner_id else Job.owner_id.is_(None), Job.content_hash == d["content_hash"]))
    if existing:
        if skip_duplicates:
            raise DuplicateJob(existing)
        raise DuplicateJob(existing)
    emb = get_embedder()
    job = Job(owner_id=owner_id, embedding=emb.embed_one(embedding_text(d)), embedding_model=emb.name,
              **{k: d[k] for k in JOB_FIELDS if k in d})
    db.add(job)
    db.commit()
    db.refresh(job)
    return job
