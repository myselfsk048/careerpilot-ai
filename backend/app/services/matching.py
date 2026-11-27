"""Explainable resume↔job matching.

score = 0.45·skills + 0.30·semantic + 0.15·experience + 0.10·preferences   (each component 0..1)

* skills      – weighted coverage; required=1.0, preferred=0.4. A skill in the same *family* (e.g. React↔Vue,
                PostgreSQL↔MySQL, AWS↔GCP) earns 50 % partial credit and is reported as "related".
* semantic    – cosine similarity of resume and job embeddings, rescaled so ~0.05→0 and ~0.70→1.
* experience  – years of experience versus the posting's minimum.
* preferences – remote / location / salary alignment with the user's saved preferences.
"""
from dataclasses import dataclass

from .embeddings import cosine
from .taxonomy import SENIORITY_ORDER, family_of

WEIGHTS = {"skills": 0.45, "semantic": 0.30, "experience": 0.15, "preferences": 0.10}
PREFERRED_WEIGHT = 0.4
RELATED_CREDIT = 0.5


@dataclass
class MatchInput:
    skills: list[str]
    years: float
    embedding: list[float] | None
    prefs: dict


def _skill_component(have: set[str], required: list[str], preferred: list[str]):
    fam_have: dict[str, str] = {}
    for s in have:
        f = family_of(s)
        if f:
            fam_have.setdefault(f, s)
    matched, related, miss_req, miss_pref = [], [], [], []
    got = total = 0.0
    for lst, w, miss in ((required, 1.0, miss_req), (preferred, PREFERRED_WEIGHT, miss_pref)):
        for s in lst:
            total += w
            if s in have:
                got += w
                matched.append({"skill": s, "kind": "exact", "required": w == 1.0})
            elif (f := family_of(s)) and f in fam_have:
                got += w * RELATED_CREDIT
                related.append({"skill": s, "kind": "related", "via": fam_have[f], "required": w == 1.0})
            else:
                miss.append(s)
    score = got / total if total else 0.5  # no recognisable skills in posting → neutral
    return score, matched, related, miss_req, miss_pref, bool(total)


def _experience_component(years: float, job) -> tuple[float, str]:
    need = job.min_years
    if need is None:
        idx = SENIORITY_ORDER.index(job.seniority) if job.seniority in SENIORITY_ORDER else 1
        need = [0, 2, 5, 7, 9][idx]
        basis = f"typical for {job.seniority} roles"
    else:
        basis = "stated in posting"
    if years >= need:
        over = years - need
        # being far above the requirement is mildly penalised (over-qualification)
        score = 1.0 if over <= 6 else 0.85
        return score, f"You have ~{years:g} yrs vs {need:g}+ ({basis})."
    gap = need - years
    return max(0.0, 1.0 - gap / max(3.0, need)), f"~{gap:g} yrs below the {need:g}+ ({basis}) expectation."


def _pref_component(prefs: dict, job) -> tuple[float, list[str]]:
    notes: list[str] = []
    parts: list[float] = []
    if prefs.get("remote_only"):
        parts.append(1.0 if job.remote else 0.2)
        notes.append("Remote: matches your preference." if job.remote else "Not remote; you prefer remote roles.")
    locs = [l.lower() for l in prefs.get("locations", []) if l]
    if locs:
        ok = job.remote or any(l in (job.location or "").lower() for l in locs)
        parts.append(1.0 if ok else 0.3)
        notes.append("Location fits your preferences." if ok else f"Location ({job.location or 'unspecified'}) is outside your preferred locations.")
    ms = prefs.get("min_salary")
    if ms and job.salary_max:
        ok = job.salary_max >= ms
        parts.append(1.0 if ok else 0.2)
        notes.append("Salary range reaches your minimum." if ok else "Posted salary is below your minimum.")
    return (sum(parts) / len(parts) if parts else 0.75), notes


def label(score: float) -> str:
    return "Strong match" if score >= 75 else "Good match" if score >= 58 else "Partial match" if score >= 40 else "Low match"


def score_job(inp: MatchInput, job) -> dict:
    have = set(inp.skills)
    sk, matched, related, miss_req, miss_pref, had_skills = _skill_component(have, job.required_skills or [], job.preferred_skills or [])
    sem = 0.0
    if inp.embedding is not None and job.embedding is not None:
        sem = max(0.0, min(1.0, (cosine(inp.embedding, job.embedding) - 0.05) / 0.65))
    exp, exp_note = _experience_component(inp.years, job)
    pref, pref_notes = _pref_component(inp.prefs or {}, job)
    comps = {"skills": sk, "semantic": sem, "experience": exp, "preferences": pref}
    total = round(100 * sum(WEIGHTS[k] * v for k, v in comps.items()))
    notes = [exp_note, *pref_notes]
    if not had_skills:
        notes.append("This posting lists no recognisable skills, so the skills score is neutral.")
    return {
        "score": total,
        "label": label(total),
        "components": {k: {"score": round(v, 3), "weight": WEIGHTS[k]} for k, v in comps.items()},
        "matched_skills": matched,
        "related_skills": related,
        "missing_required": miss_req,
        "missing_preferred": miss_pref,
        "notes": notes,
    }
