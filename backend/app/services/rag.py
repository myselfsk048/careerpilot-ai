"""Retrieval-augmented career assistant.

Pipeline: embed the question → retrieve top chunks from (a) the user's resume, (b) job postings and (c) tracker notes →
build a numbered, delimited context → answer with an LLM that must cite sources. When no LLM is configured the assistant
runs in *offline* mode: an intent router produces answers from the same retrieval results and the product's analytics
(skill gaps, recommendations, resume feedback, pipeline status) – clearly labelled as such.
"""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Application, Job, Resume, ResumeChunk, User
from .embeddings import cosine, get_embedder
from .llm import LLMError, UNTRUSTED_NOTE, get_llm
from .recommend import active_resume, recommend
from .search import visible_jobs
from .skill_gap import gap_for_role
from .taxonomy import ROLES, match_role
from .vectors import nearest

SYSTEM = (
    "You are CareerPilot, a practical, honest career assistant. Answer the user's question using ONLY the numbered "
    "sources in <context>. Cite sources inline like [R1] (resume), [J2] (job) or [A1] (application note). If the "
    "sources do not contain the answer, say what is missing instead of guessing. Be concise (under 220 words) and "
    "actionable. Never invent employers, dates, numbers or skills. " + UNTRUSTED_NOTE
)


def _snippet(text: str, query_vec, emb, max_len: int = 320) -> str:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.split()) >= 4]
    if not sents:
        return text[:max_len]
    vecs = emb.embed(sents)
    best = max(range(len(sents)), key=lambda i: cosine(query_vec, vecs[i]))
    return sents[best][:max_len]


def retrieve(db: Session, user: User, question: str, k_resume: int = 3, k_jobs: int = 3, k_apps: int = 2) -> list[dict]:
    emb = get_embedder()
    qv = emb.embed_one(question)
    sources: list[dict] = []
    for ch, sim in nearest(db, select(ResumeChunk).where(ResumeChunk.user_id == user.id), ResumeChunk, qv, k_resume):
        if sim > 0.02:
            sources.append({"type": "resume", "id": ch.id, "title": f"Resume · {ch.section or 'section'}", "text": ch.text[:600], "score": round(sim, 3)})
    for job, sim in nearest(db, visible_jobs(user.id), Job, qv, k_jobs):
        if sim > 0.05:
            sources.append({"type": "job", "id": job.id, "title": f"{job.title} · {job.company}", "text": _snippet(job.description, qv, emb), "score": round(sim, 3)})
    apps = [a for a in db.scalars(select(Application).where(Application.user_id == user.id)).all() if a.notes.strip()]
    if apps:
        vecs = emb.embed([a.notes for a in apps])
        ranked = sorted(zip(apps, vecs), key=lambda x: -cosine(qv, x[1]))[:k_apps]
        for a, v in ranked:
            s = cosine(qv, v)
            if s > 0.05:
                sources.append({"type": "application", "id": a.id, "title": f"Notes · {a.company} ({a.status})", "text": a.notes[:400], "score": round(s, 3)})
    letters = {"resume": "R", "job": "J", "application": "A"}
    counters: dict[str, int] = {}
    for s in sources:
        counters[s["type"]] = counters.get(s["type"], 0) + 1
        s["ref"] = f"{letters[s['type']]}{counters[s['type']]}"
    return sources


def _offline_answer(db: Session, user: User, resume: Resume | None, question: str, sources: list[dict]) -> str:
    q = question.lower()
    if resume is None:
        return "Upload your resume first (Resume Lab) so I can ground my answers in your actual experience."
    a = resume.analysis or {}
    if re.search(r"\b(gap|missing|learn|upskill|improve my skills|what skills|skills do i need|become|transition)\b", q):
        role = match_role(question) or ROLES.get((a.get("likely_roles") or [{}])[0].get("role", ""))
        if role:
            g = gap_for_role(db, user.id, resume.skills or [], role)
            top = ", ".join(f"{m['skill']}" for m in g["missing"][:6]) or "none; you already cover the core profile"
            return (f"For **{role.name}**, you cover {round((g['coverage'] or 0) * 100)}% of the skills I track. "
                    f"Highest-priority gaps: {top}. Open Skill Gap for a sequenced plan (~{g['total_weeks']} weeks).")
    if re.search(r"\b(resume|cv|ats|improve|feedback|bullet)\b", q):
        s = a.get("suggestions", [])[:3]
        body = "\n".join(f"- {x['text']}" for x in s) or "- No major issues detected."
        return f"Your resume scores **{a.get('score', 0)}/100**. Top fixes:\n{body}"
    if re.search(r"\b(job|jobs|match|recommend|apply|best fit|opening|role)\b", q):
        recs = recommend(db, user, resume, limit=3)
        if not recs:
            return "I have no jobs to compare against yet. Add or import some in Job Search."
        return "Your best current matches:\n" + "\n".join(f"- **{r['job'].title}** at {r['job'].company}: {r['match']['score']}% ({r['match']['label']})" for r in recs)
    if re.search(r"\b(track|tracker|pipeline|status|follow[- ]?up|interview|applied|application)\b", q):
        apps = db.scalars(select(Application).where(Application.user_id == user.id)).all()
        if not apps:
            return "You have no tracked applications yet. Save a job to start your pipeline."
        by: dict[str, int] = {}
        for x in apps:
            by[x.status] = by.get(x.status, 0) + 1
        return "Pipeline: " + ", ".join(f"{v} {k}" for k, v in by.items()) + "."
    if sources:
        return "Here is what I found most relevant to your question (offline mode, no language model configured):\n" + \
            "\n".join(f"- [{s['ref']}] {s['text'][:200]}" for s in sources[:4])
    return "I couldn't find anything relevant in your resume, saved jobs or notes. Try asking about skill gaps, resume improvements, job matches or your application pipeline."


def answer(db: Session, user: User, question: str) -> dict:
    sources = retrieve(db, user, question)
    resume = active_resume(db, user.id)
    llm = get_llm()
    if llm and resume:
        ctx = "\n\n".join(f"[{s['ref']}] {s['title']}\n{s['text']}" for s in sources)
        a = resume.analysis or {}
        facts = (f"Skills detected: {', '.join(resume.skills or [])}. Years of experience (estimated): {resume.years_experience}. "
                 f"Resume score: {a.get('score')}/100.")
        try:
            text = llm.complete(SYSTEM, f"<context>\n{facts}\n\n{ctx}\n</context>\n\nQuestion: {question}", max_tokens=600)
            return {"answer": text, "sources": sources, "mode": "llm"}
        except LLMError:
            pass
    return {"answer": _offline_answer(db, user, resume, question, sources), "sources": sources, "mode": "offline"}
