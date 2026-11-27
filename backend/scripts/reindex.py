"""Re-embed all stored resumes, resume chunks and jobs with the currently configured embedding provider.

Run this after changing EMBEDDING_PROVIDER / OPENAI_EMBEDDING_MODEL / EMBEDDING_DIM (the dimension also requires a
new migration because the pgvector column width is fixed).

    python -m scripts.reindex
"""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Job, Resume, ResumeChunk
from app.services.embeddings import get_embedder
from app.services.job_parser import embedding_text


def main() -> None:
    emb = get_embedder()
    with SessionLocal() as db:
        jobs = db.scalars(select(Job)).all()
        for i in range(0, len(jobs), 64):
            batch = jobs[i:i + 64]
            vecs = emb.embed([embedding_text({"title": j.title, "description": j.description, "required_skills": j.required_skills or [], "preferred_skills": j.preferred_skills or []}) for j in batch])
            for j, v in zip(batch, vecs):
                j.embedding, j.embedding_model = v, emb.name
        resumes = db.scalars(select(Resume)).all()
        for r in resumes:
            r.embedding, r.embedding_model = emb.embed_one(r.raw_text[:12000]), emb.name
        chunks = db.scalars(select(ResumeChunk)).all()
        for i in range(0, len(chunks), 64):
            batch = chunks[i:i + 64]
            for c, v in zip(batch, emb.embed([c.text for c in batch])):
                c.embedding = v
        db.commit()
        print(f"Re-embedded {len(jobs)} jobs, {len(resumes)} resumes, {len(chunks)} resume chunks with {emb.name}.")


if __name__ == "__main__":
    main()
