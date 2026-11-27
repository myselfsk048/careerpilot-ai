"""Market and personal career insights computed from the database (no model calls)."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import STATUSES, Application, ApplicationEvent, Resume
from .search import visible_jobs
from .taxonomy import category_of


def _aware(dt: datetime | None) -> datetime | None:
    if dt and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def market_insights(db: Session, user_id: int, have_skills: list[str]) -> dict:
    jobs = db.scalars(visible_jobs(user_id)).all()
    n = len(jobs)
    if n == 0:
        return {"jobs": 0, "top_skills": [], "salary_by_seniority": [], "remote_share": None, "by_category": [], "highlights": []}
    demand: Counter = Counter()
    for j in jobs:
        for s in set((j.required_skills or []) + (j.preferred_skills or [])):
            demand[s] += 1
    have = set(have_skills)
    top = [{"skill": s, "jobs": c, "share": round(c / n, 3), "have": s in have, "category": category_of(s)}
           for s, c in demand.most_common(15)]
    sal: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for j in jobs:
        if j.salary_min and j.salary_max and j.currency == "USD":
            sal[j.seniority].append((j.salary_min, j.salary_max))
    order = ["junior", "mid", "senior", "lead", "staff"]
    sal_rows = [{"seniority": s, "count": len(sal[s]), "median_min": int(median(a for a, _ in sal[s])),
                 "median_max": int(median(b for _, b in sal[s]))} for s in order if sal.get(s)]
    cats: Counter = Counter()
    for s, c in demand.items():
        cats[category_of(s)] += c
    remote = sum(1 for j in jobs if j.remote) / n
    highlights = []
    gaps = [t for t in top[:10] if not t["have"]]
    if have_skills and gaps:
        highlights.append(f"{len(gaps)} of the 10 most in-demand skills are missing from your resume: {', '.join(t['skill'] for t in gaps[:4])}.")
    elif have_skills:
        highlights.append("You cover all 10 of the most in-demand skills in your job pool.")
    if top:
        highlights.append(f"'{top[0]['skill']}' appears in {round(top[0]['share'] * 100)}% of jobs in your pool.")
    highlights.append(f"{round(remote * 100)}% of the jobs in your pool are remote-friendly.")
    return {
        "jobs": n, "top_skills": top, "salary_by_seniority": sal_rows, "remote_share": round(remote, 3),
        "by_category": [{"category": c, "mentions": m} for c, m in cats.most_common()], "highlights": highlights,
    }


def personal_insights(db: Session, user_id: int) -> dict:
    apps = db.scalars(select(Application).where(Application.user_id == user_id)).all()
    counts = Counter(a.status for a in apps)
    funnel = [{"status": s, "count": counts.get(s, 0)} for s in STATUSES]
    events = db.scalars(select(ApplicationEvent).join(Application).where(Application.user_id == user_id)
                        .order_by(ApplicationEvent.application_id, ApplicationEvent.created_at)).all()
    reached: dict[int, set[str]] = defaultdict(set)
    for e in events:
        reached[e.application_id].add(e.to_status)
    applied = [a for a in apps if "applied" in reached[a.id] or a.status != "saved"]
    n_applied = len(applied)

    def reach(stage: str) -> int:
        return sum(1 for a in applied if stage in reached[a.id] or a.status == stage)

    interviews, offers = reach("interview"), reach("offer")
    now = datetime.now(timezone.utc)
    stale = []
    for a in apps:
        if a.status in ("applied", "screening", "interview"):
            ref = _aware(a.updated_at)
            if ref and (now - ref).days >= 10:
                stale.append({"id": a.id, "company": a.company, "title": a.title, "status": a.status, "days": (now - ref).days})
    upcoming = sorted(
        [{"id": a.id, "company": a.company, "title": a.title, "next_action": a.next_action, "when": _aware(a.next_action_at).isoformat()}
         for a in apps if a.next_action_at and a.status not in ("rejected", "withdrawn", "offer")],
        key=lambda x: x["when"])[:5]
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id, Resume.is_active.is_(True)))
    notes = []
    if n_applied >= 5:
        notes.append(f"Interview rate: {round(100 * interviews / n_applied)}% of {n_applied} applications reached interview stage.")
    if stale:
        notes.append(f"{len(stale)} active application(s) have had no update for 10+ days; consider following up.")
    if counts.get("saved", 0) >= 5 and n_applied < 3:
        notes.append("You have several saved jobs but few submitted applications. Pick your top three and apply this week.")
    return {
        "total": len(apps), "funnel": funnel, "applied": n_applied,
        "interview_rate": round(interviews / n_applied, 3) if n_applied else None,
        "offer_rate": round(offers / n_applied, 3) if n_applied else None,
        "stale": sorted(stale, key=lambda s: -s["days"])[:5], "upcoming": upcoming, "notes": notes,
        "resume_score": (resume.analysis or {}).get("score") if resume else None,
    }
