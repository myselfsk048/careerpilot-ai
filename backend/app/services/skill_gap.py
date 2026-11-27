"""Skill-gap analysis against a specific job or a target role, with an ordered learning plan."""
from collections import Counter

from sqlalchemy.orm import Session

from ..models import Job
from .embeddings import get_embedder
from .search import visible_jobs
from .taxonomy import DIFFICULTY_WEEKS, PREREQS, ROLES, RoleProfile, category_of, family_of
from .vectors import nearest

PROJECT_IDEAS = {
    "language": "Build and publish a small CLI or service in {s}, with tests.",
    "frontend": "Rebuild one page of a side project using {s}; deploy it and link it on your resume.",
    "backend": "Add a feature to an existing project using {s} with automated tests.",
    "database": "Model a real dataset in {s} and write 5 non-trivial queries with an explain-plan review.",
    "cloud": "Deploy a small app to {s} using the free tier and document the architecture.",
    "devops": "Containerise or automate a project with {s} and add it to a CI pipeline.",
    "data": "Build a small end-to-end pipeline/analysis with {s} on a public dataset.",
    "ai": "Ship a small end-to-end project using {s} (data → model/prompt → evaluation → demo).",
    "testing": "Add a {s} suite to one of your repos and wire it into CI.",
    "security": "Complete a hands-on {s} lab and write up what you found and how to fix it.",
    "practice": "Apply {s} on a real project and write a short retrospective.",
    "mobile": "Build and run a small app with {s} on a device or emulator.",
    "tools": "Use {s} in a real workflow for two weeks and document your setup.",
    "soft": "Find an opportunity to practise {s} (lead a small project, mentor, or present) and capture the outcome.",
}


def _have_with_families(have: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for s in have:
        if (f := family_of(s)):
            out.setdefault(f, s)
    return out


def build_plan(missing: list[dict], have: set[str]) -> list[dict]:
    """Order missing skills so prerequisites come first; assign phases and rough effort."""
    names = [m["skill"] for m in missing]
    prio = {m["skill"]: m["priority"] for m in missing}
    ordered: list[str] = []

    def visit(s: str, seen: set[str]):
        if s in ordered or s in seen:
            return
        seen.add(s)
        for p in PREREQS.get(s, []):
            if p in names and p not in have:
                visit(p, seen)
        ordered.append(s)

    for s in sorted(names, key=lambda x: -prio[x]):
        visit(s, set())
    plan, week = [], 0
    for i, s in enumerate(ordered):
        cat = category_of(s)
        weeks = DIFFICULTY_WEEKS.get(cat, 3)
        pre = [p for p in PREREQS.get(s, []) if p not in have and p != "cloud-any"]
        plan.append({
            "skill": s, "category": cat, "order": i + 1, "est_weeks": weeks, "starts_week": week + 1,
            "phase": "Foundations" if i < max(1, len(ordered) // 3) else "Core" if i < max(2, 2 * len(ordered) // 3) else "Differentiators",
            "prerequisites": pre,
            "practice_project": PROJECT_IDEAS.get(cat, PROJECT_IDEAS["tools"]).format(s=s),
        })
        week += weeks
    return plan


def gap_for_job(have_skills: list[str], job: Job) -> dict:
    have = set(have_skills)
    fam = _have_with_families(have)
    missing, strengths = [], []
    for lst, base in ((job.required_skills or [], 1.0), (job.preferred_skills or [], 0.4)):
        for s in lst:
            if category_of(s) == "soft":
                continue
            if s in have:
                strengths.append(s)
                continue
            f = family_of(s)
            adjacent = fam.get(f) if f else None
            missing.append({
                "skill": s, "required": base == 1.0, "priority": base * (0.6 if adjacent else 1.0),
                "adjacent_strength": adjacent, "category": category_of(s),
            })
    missing.sort(key=lambda m: -m["priority"])
    total = len(job.required_skills or []) + len(job.preferred_skills or [])
    cov = (len(strengths) / total) if total else None
    return {
        "target": {"type": "job", "id": job.id, "title": job.title, "company": job.company},
        "coverage": round(cov, 3) if cov is not None else None,
        "strengths": strengths, "missing": missing, "plan": build_plan(missing, have),
        "total_weeks": sum(p["est_weeks"] for p in build_plan(missing, have)),
    }


def gap_for_role(db: Session, user_id: int, have_skills: list[str], role: RoleProfile) -> dict:
    """Combine the role's skill profile with live demand from semantically similar jobs in the database."""
    have = set(have_skills)
    emb = get_embedder()
    qvec = emb.embed_one(f"{role.name}\n{role.name}\n" + " ".join(role.core + role.nice))
    hits = [(j, s) for j, s in nearest(db, visible_jobs(user_id), Job, qvec, 60) if s >= 0.25][:40]
    demand: Counter = Counter()
    for j, _ in hits:
        for s in set((j.required_skills or []) + (j.preferred_skills or [])):
            demand[s] += 1
    n = len(hits)
    cand = {s for s in (set(role.core) | set(role.nice) | {s for s, c in demand.items() if n and c / n >= 0.25}) if category_of(s) != "soft"}
    fam = _have_with_families(have)
    missing, strengths = [], []
    for s in cand:
        if s in have:
            strengths.append(s)
            continue
        share = demand[s] / n if n else 0.0
        prior = 1.0 if s in role.core else 0.5 if s in role.nice else 0.25
        pr = 0.55 * prior + 0.45 * share
        adjacent = fam.get(family_of(s)) if family_of(s) else None
        missing.append({
            "skill": s, "required": s in role.core, "priority": round(pr * (0.7 if adjacent else 1.0), 3),
            "market_share": round(share, 3) if n else None, "adjacent_strength": adjacent, "category": category_of(s),
        })
    missing.sort(key=lambda m: (-m["priority"], m["skill"]))
    missing = missing[:12]
    plan = build_plan(missing, have)
    cov = len(strengths) / len(cand) if cand else None
    return {
        "target": {"type": "role", "title": role.name, "jobs_analyzed": n},
        "coverage": round(cov, 3) if cov is not None else None,
        "strengths": sorted(strengths), "missing": missing, "plan": plan,
        "total_weeks": sum(p["est_weeks"] for p in plan),
        "data_note": (f"Demand computed from {n} similar jobs in your database." if n else
                      "No similar jobs in your database yet, so this uses the standard skill profile for the role only."),
    }


def list_roles() -> list[str]:
    return list(ROLES)
