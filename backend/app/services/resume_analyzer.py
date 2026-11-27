"""Rule-based resume analysis: sections, contact, skills, experience duration, ATS-style quality score."""
import re
from datetime import date

from .taxonomy import ROLES, detect_seniority, extract_skills, seniority_from_title, skills as skill_table

SECTION_ALIASES = {
    "summary": ["summary", "profile", "about", "about me", "objective", "professional summary", "career summary"],
    "experience": ["experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "career history", "relevant experience"],
    "education": ["education", "academic background", "academics", "education and training"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "key skills", "skills summary"],
    "projects": ["projects", "personal projects", "selected projects", "side projects", "open source"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training"],
}
_HEADING_LOOKUP = {a: k for k, v in SECTION_ALIASES.items() for a in v}

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
RANGE_RE = re.compile(
    rf"(?:(?P<m1>{_MON})\s+|(?P<n1>\d{{1,2}})/)?(?P<y1>(?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*"
    rf"(?:(?:(?P<m2>{_MON})\s+|(?P<n2>\d{{1,2}})/)?(?P<y2>(?:19|20)\d{{2}})|(?P<now>present|current|now|ongoing|today))",
    re.I,
)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,}\d)(?!\d)")
BULLET_RE = re.compile(r"^\s*(?:[-•*▪●◦‣·]|\d+[.)])\s+(.*\S)")
QUANT_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|x\b|k\b|m\b|ms\b|\+)|[$€£₹]\s?\d|\b\d{2,}\b")
ACTION_VERBS = set("""built developed designed implemented led managed created improved reduced increased optimized optimised
launched delivered architected automated migrated shipped scaled deployed analyzed analysed engineered owned drove
established streamlined integrated mentored refactored resolved trained researched established authored spearheaded
collaborated coordinated initiated modernized produced generated achieved saved accelerated cut boosted maintained
contributed wrote tested monitored secured configured defined presented negotiated founded""".split())
WEAK_PHRASES = ["responsible for", "duties included", "worked on", "helped with", "assisted in", "involved in", "tasked with"]


def detect_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.split("\n"):
        key = None
        stripped = line.strip().strip(":").strip()
        if 2 < len(stripped) <= 40 and not BULLET_RE.match(line):
            key = _HEADING_LOOKUP.get(stripped.lower())
        if key:
            current = key
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip() or k != "header"}


def _month_index(y: int, m: int) -> int:
    return y * 12 + (m - 1)


def estimate_years(text: str, today: date | None = None) -> float:
    """Union of date ranges found in the text, in years (overlaps counted once)."""
    today = today or date.today()
    spans: list[tuple[int, int]] = []
    for m in RANGE_RE.finditer(text):
        y1 = int(m["y1"])
        mo1 = MONTHS.get((m["m1"] or "jan")[:3].lower(), 1) if m["m1"] else (int(m["n1"]) if m["n1"] and 1 <= int(m["n1"]) <= 12 else 1)
        if m["now"]:
            y2, mo2 = today.year, today.month
        else:
            y2 = int(m["y2"])
            mo2 = MONTHS.get(m["m2"][:3].lower(), 12) if m["m2"] else (int(m["n2"]) if m["n2"] and 1 <= int(m["n2"]) <= 12 else 12)
        s, e = _month_index(y1, mo1), _month_index(y2, mo2)
        if e < s or y1 < 1970 or y2 > today.year + 1 or e - s > 12 * 45:
            continue
        spans.append((s, e + 1))
    if not spans:
        return 0.0
    spans.sort()
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return round(sum(e - s for s, e in merged) / 12, 1)


def infer_roles(skill_names: list[str], top: int = 3) -> list[dict]:
    have = set(skill_names)
    scored = []
    for r in ROLES.values():
        core_hit = len(have & set(r.core)) / len(r.core)
        nice_hit = len(have & set(r.nice)) / len(r.nice)
        scored.append({"role": r.name, "fit": round(0.75 * core_hit + 0.25 * nice_hit, 2)})
    scored.sort(key=lambda x: -x["fit"])
    return [s for s in scored[:top] if s["fit"] > 0]


def analyze_resume(text: str, today: date | None = None) -> dict:
    sections = detect_sections(text)
    lines = [l for l in text.split("\n")]
    bullets = [m.group(1) for l in lines if (m := BULLET_RE.match(l))]
    # fall back to experience/projects lines when the resume doesn't use bullet glyphs
    if len(bullets) < 3:
        body = (sections.get("experience", "") + "\n" + sections.get("projects", "")).split("\n")
        bullets = [l.strip() for l in body if len(l.split()) >= 6]
    quantified = [b for b in bullets if QUANT_RE.search(b)]
    action = [b for b in bullets if b.split()[0].lower().strip(",.:;") in ACTION_VERBS]
    weak = []
    for b in bullets:
        low = b.lower()
        for p in WEAK_PHRASES:
            if p in low:
                weak.append({"line": b[:160], "phrase": p})
                break

    found = extract_skills(text)
    skill_list = sorted(found, key=lambda k: (-found[k], k))
    exp_text = sections.get("experience") or "\n".join(v for k, v in sections.items() if k not in ("education", "header", "certifications"))
    years = estimate_years(exp_text or text, today)
    email = EMAIL_RE.search(text)
    phone = PHONE_RE.search(text)
    words = len(text.split())

    header_blob = sections.get("header", "") + "\n" + text[:400]
    contact = {
        "email": bool(email), "phone": bool(phone),
        "linkedin": "linkedin.com" in text.lower(),
        "github": "github.com" in text.lower(),
    }

    # --- scoring (100 pts) ---
    comp: dict[str, dict] = {}
    contact_pts = 6 * contact["email"] + 2 * contact["phone"] + 2 * (contact["linkedin"] or contact["github"])
    comp["contact"] = {"score": contact_pts, "max": 10}
    present = [s for s in ("summary", "experience", "education", "skills", "projects") if s in sections]
    sec_pts = 5 * ("experience" in present) + 5 * ("education" in present) + 5 * ("skills" in present) \
        + 5 * ("summary" in present or "projects" in present) + 5 * (len(present) >= 4)
    comp["structure"] = {"score": sec_pts, "max": 25}
    comp["skills"] = {"score": min(20, round(len(skill_list) * 1.6)), "max": 20}
    q_ratio = len(quantified) / len(bullets) if bullets else 0
    comp["impact"] = {"score": round(min(1.0, q_ratio / 0.4) * 20), "max": 20}
    a_ratio = len(action) / len(bullets) if bullets else 0
    comp["action_language"] = {"score": round(min(1.0, a_ratio / 0.6) * 15) - min(5, len(weak)), "max": 15}
    comp["action_language"]["score"] = max(0, comp["action_language"]["score"])
    if 300 <= words <= 900:
        len_pts = 10
    elif 150 <= words < 300 or 900 < words <= 1300:
        len_pts = 6
    else:
        len_pts = 2
    comp["length"] = {"score": len_pts, "max": 10}
    total = sum(c["score"] for c in comp.values())

    suggestions: list[dict] = []

    def add(priority: str, text_: str):
        suggestions.append({"priority": priority, "text": text_})

    if not contact["email"]:
        add("high", "Add a professional email address at the top of your resume.")
    if "experience" not in sections:
        add("high", "Add a clearly labelled 'Experience' section so recruiters and ATS parsers can find your work history.")
    if "skills" not in sections:
        add("medium", "Add a dedicated 'Skills' section listing your core tools and technologies.")
    if "education" not in sections:
        add("medium", "Add an 'Education' section (or certifications) even if brief.")
    if bullets and q_ratio < 0.3:
        add("high", f"Only {len(quantified)} of {len(bullets)} bullets include measurable results. Add numbers (%, time saved, users, revenue, latency) to your strongest bullets.")
    if bullets and a_ratio < 0.5:
        add("medium", "Start more bullets with strong action verbs (built, reduced, led, shipped) instead of describing duties.")
    for w in weak[:3]:
        add("medium", f"Replace the passive phrase \"{w['phrase']}\" in: \"{w['line'][:90]}\" with the concrete outcome you delivered.")
    if len(skill_list) < 6:
        add("medium", "Few recognisable technical skills were detected. Spell out tools in full (e.g. 'PostgreSQL', 'Kubernetes') so they can be matched.")
    if words < 250:
        add("medium", "The resume looks short. Expand your most relevant experience with 3-5 impact-focused bullets per role.")
    if words > 1100:
        add("low", "The resume is long. Aim for 1-2 pages and trim older or less relevant detail.")
    if not (contact["linkedin"] or contact["github"]):
        add("low", "Add a LinkedIn or GitHub link to give reviewers more evidence of your work.")
    if "summary" not in sections:
        add("low", "Consider a 2-3 line summary at the top stating your target role and strongest skills.")
    order = {"high": 0, "medium": 1, "low": 2}
    suggestions.sort(key=lambda s: order[s["priority"]])

    cats: dict[str, list[str]] = {}
    tbl = skill_table()
    for s in skill_list:
        cats.setdefault(tbl[s].category, []).append(s)

    return {
        "score": min(100, total),
        "components": comp,
        "sections_found": [k for k in sections if k != "header"],
        "contact": contact,
        "stats": {
            "words": words, "bullets": len(bullets), "quantified_bullets": len(quantified),
            "action_verb_bullets": len(action), "skills_detected": len(skill_list),
        },
        "years_experience": years,
        "seniority": _resume_seniority(sections, years),
        "skills": skill_list,
        "skills_by_category": cats,
        "likely_roles": infer_roles(skill_list),
        "weak_phrases": weak[:8],
        "suggestions": suggestions,
    }


def _resume_seniority(sections: dict[str, str], years: float) -> str:
    """Most recent role title (first experience lines) wins; otherwise tenure."""
    for line in sections.get("experience", "").split("\n")[:3]:
        if (t := seniority_from_title(line)):
            return t
    return detect_seniority("", years or None)


def chunk_resume(text: str, max_words: int = 90) -> list[dict]:
    """Split a resume into section-aware chunks for retrieval."""
    chunks: list[dict] = []
    for section, body in detect_sections(text).items():
        words_in_chunk, cur = 0, []
        for para in re.split(r"\n\s*\n|\n(?=\s*[-•*▪●])", body):
            para = para.strip()
            if not para:
                continue
            n = len(para.split())
            if cur and words_in_chunk + n > max_words:
                chunks.append({"section": section, "text": "\n".join(cur)})
                cur, words_in_chunk = [], 0
            cur.append(para)
            words_in_chunk += n
        if cur:
            chunks.append({"section": section, "text": "\n".join(cur)})
    return [c for c in chunks if len(c["text"].split()) >= 3]
