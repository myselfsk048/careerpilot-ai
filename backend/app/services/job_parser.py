"""Turn a raw job description into structured fields (skills split required/preferred, years, seniority, salary)."""
import hashlib
import re

from .taxonomy import category_of, detect_seniority, extract_skills

PREFERRED_MARKER = re.compile(
    r"(?:^[ \t]*(?:nice[- ]to[- ]haves?|preferred(?:\s+qualifications|\s+skills)?|bonus(?:\s+points)?|good\s+to\s+have|a\s+plus|pluses|desirable|optional)\b"
    r"|(?<=[.!?;])\s+(?:nice[- ]to[- ]haves?|preferred\s+(?:qualifications|skills)|bonus(?:\s+points)?|good\s+to\s+have)\b)",
    re.I | re.M,
)
YEARS_RE = re.compile(r"(\d{1,2})\s*(?:\+|\-\s*\d{1,2})?\s*(?:\+\s*)?(?:years?|yrs?)\b", re.I)
SALARY_RE = re.compile(
    r"(?P<cur>[$€£₹])\s?(?P<lo>\d{2,3}\s?[kK]\b|\d{1,2}(?:,\d{2})+,\d{3}|\d{2,3}(?:[,.]\d{3})+|\d{4,6})\s*(?:-|–|—|to)\s*(?:[$€£₹]\s?)?(?P<hi>\d{2,3}\s?[kK]\b|\d{1,2}(?:,\d{2})+,\d{3}|\d{2,3}(?:[,.]\d{3})+|\d{4,6})"
)
CUR = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b-\u200f\u202a-\u202e\u2060\ufeff]")


def clean_text(t: str) -> str:
    t = CONTROL_RE.sub("", t or "").replace("\r\n", "\n")
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _num(s: str) -> int:
    s = s.replace(" ", "")
    if s[-1] in "kK":
        return int(float(s[:-1].replace(",", "")) * 1000)
    return int(s.replace(",", "").replace(".", ""))


def split_required_preferred(description: str) -> tuple[list[str], list[str]]:
    m = PREFERRED_MARKER.search(description)
    if m:
        req_text, pref_text = description[: m.start()], description[m.start():]
    else:
        req_text, pref_text = description, ""
    # soft skills ('communication', 'leadership') appear in nearly every posting and carry no signal for matching
    req = {k: v for k, v in extract_skills(req_text).items() if category_of(k) != "soft"}
    pref = {k: v for k, v in extract_skills(pref_text).items() if k not in req and category_of(k) != "soft"}
    by_count = lambda d: sorted(d, key=lambda k: (-d[k], k))  # noqa: E731
    return by_count(req), by_count(pref)


def parse_min_years(description: str) -> float | None:
    vals = [int(m.group(1)) for m in YEARS_RE.finditer(description) if 0 < int(m.group(1)) <= 25]
    return float(min(vals)) if vals else None


LPA_RE = re.compile(r"(?:₹|inr|rs\.?)?\s*(\d{1,2}(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d{1,2}(?:\.\d+)?)\s*(?:lpa|lakhs?(?:\s+per\s+annum)?)", re.I)


def parse_salary(text: str) -> tuple[int | None, int | None, str | None]:
    lp = LPA_RE.search(text)
    if lp:
        lo, hi = float(lp.group(1)) * 100_000, float(lp.group(2)) * 100_000
        return int(min(lo, hi)), int(max(lo, hi)), "INR"
    m = SALARY_RE.search(text)
    if not m:
        return None, None, None
    try:
        lo, hi = _num(m["lo"]), _num(m["hi"])
    except ValueError:
        return None, None, None
    if lo < 1000 and hi < 1000:  # "$80-120" with no 'k' – ambiguous, ignore
        return None, None, None
    if lo > hi:
        lo, hi = hi, lo
    return lo, hi, CUR[m["cur"]]


def content_hash(title: str, company: str, location: str, description: str) -> str:
    norm = "|".join(re.sub(r"\s+", " ", x.strip().lower()) for x in (title, company, location, description[:2000]))
    return hashlib.sha256(norm.encode()).hexdigest()


def enrich(data: dict) -> dict:
    """Fill derived fields on a dict of job attributes (title, company, description are required)."""
    d = dict(data)
    d["description"] = clean_text(d["description"])
    d["title"] = clean_text(d["title"])[:200]
    d["company"] = clean_text(d["company"])[:200]
    d["location"] = clean_text(d.get("location", ""))[:200]
    req, pref = split_required_preferred(d["description"] + "\n" + d["title"])
    if d.get("required_skills"):
        req = list(dict.fromkeys(d["required_skills"]))
    if d.get("preferred_skills"):
        pref = list(dict.fromkeys(d["preferred_skills"]))
    d["required_skills"], d["preferred_skills"] = req, [s for s in pref if s not in req]
    d["min_years"] = d.get("min_years") if d.get("min_years") is not None else parse_min_years(d["description"])
    if d.get("salary_min") is None and d.get("salary_max") is None:
        lo, hi, cur = parse_salary(d["description"])
        d["salary_min"], d["salary_max"] = lo, hi
        if cur:
            d["currency"] = cur
    if not d.get("seniority"):
        d["seniority"] = detect_seniority(d["title"], d["min_years"])
    low = (d["location"] + " " + d["title"] + " " + d["description"][:600]).lower()
    if d.get("remote") is None:
        d["remote"] = bool(re.search(r"\bremote\b|work from home|\bwfh\b|\bdistributed\b", low)) and "no remote" not in low
    d["content_hash"] = content_hash(d["title"], d["company"], d["location"], d["description"])
    return d


def embedding_text(job_like: dict) -> str:
    skills = " ".join(job_like.get("required_skills", []) + job_like.get("preferred_skills", []))
    return f"{job_like['title']}\n{job_like['title']}\n{skills}\n{job_like['description']}"
