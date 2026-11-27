import io
import json
from datetime import date

import httpx
import pytest

from app.services import llm as llm_mod
from app.services.embeddings import LocalHashEmbedder, OpenAIEmbedder, cosine
from app.services.extraction import ExtractionError, extract_text
from app.services.job_parser import enrich, parse_min_years, parse_salary, split_required_preferred
from app.services.matching import MatchInput, score_job
from app.services.resume_analyzer import analyze_resume, chunk_resume, detect_sections, estimate_years
from app.services.skill_gap import build_plan
from app.services.taxonomy import detect_seniority, extract_skills, match_role

from .data import RESUME_BACKEND


# ---------- taxonomy ----------
@pytest.mark.parametrize("text,expected", [
    ("We use Python, Go, and R.", {"python", "go", "r"}),
    ("Node.js/Express with React.js and TypeScript", {"node.js", "express", "react", "typescript"}),
    ("k8s, CI/CD, PostgreSQL and pgvector", {"kubernetes", "ci/cd", "postgresql", "pgvector"}),
    ("C++ and C# plus Java but not JavaScript", {"c++", "c#", "java"}),
    ("Experience with LLMs, RAG and semantic search", {"llm", "rag", "vector search"}),
])
def test_extract_expected(text, expected):
    assert expected <= set(extract_skills(text))


@pytest.mark.parametrize("text", [
    "I will go to the store tomorrow", "Rate R is 5 on this scale", "Excellent express delivery by a shell company",
    "sparkling water", "The team works in Rails-free environment",
])
def test_extract_no_false_positives(text):
    found = set(extract_skills(text))
    assert not (found & {"go", "r", "express", "bash", "spark", "ruby on rails"}), found


def test_java_not_javascript():
    assert "java" not in extract_skills("Strong JavaScript skills")
    assert "javascript" in extract_skills("Strong JavaScript skills")


def test_role_and_seniority():
    assert match_role("looking for a backend developer").name == "Backend Engineer"
    assert match_role("pastry chef") is None
    assert detect_seniority("Senior Engineer") == "senior"
    assert detect_seniority("", 9.5) == "senior"  # tenure alone never implies staff
    assert detect_seniority("Junior Dev") == "junior"


# ---------- resume analyzer ----------
def test_years_union_overlap():
    y = estimate_years("Jan 2019 - Mar 2020; Feb 2019 – Dec 2020; 03/2022 to present", date(2026, 1, 1))
    assert 5.5 < y < 6.5  # (Jan19-Dec20 = 2y) + (Mar22-Jan26 ≈ 3.8y)


def test_years_ignores_nonsense():
    assert estimate_years("1850 - 1990 and 2030 - 2020") == 0.0


def test_analyze_backend_resume():
    a = analyze_resume(RESUME_BACKEND, today=date(2026, 6, 1))
    assert {"python", "fastapi", "postgresql", "docker", "kubernetes"} <= set(a["skills"])
    assert 8 <= a["years_experience"] <= 10
    assert a["seniority"] == "senior"
    assert {"experience", "education", "skills", "summary"} <= set(a["sections_found"])
    assert 60 <= a["score"] <= 100
    assert a["likely_roles"][0]["role"] in ("Backend Engineer", "DevOps / Platform Engineer", "Data Engineer")
    assert a["stats"]["quantified_bullets"] >= 5


def test_weak_resume_gets_actionable_feedback():
    weak = "John Smith\nI am a hard worker.\nExperience\nResponsible for helping with various tasks at a company.\nWorked on many projects and duties included stuff."
    a = analyze_resume(weak)
    assert a["score"] < 40
    texts = " ".join(s["text"] for s in a["suggestions"])
    assert "email" in texts.lower()
    assert a["suggestions"][0]["priority"] == "high"


def test_sections_and_chunks():
    secs = detect_sections(RESUME_BACKEND)
    assert "Senior Software Engineer" in secs["experience"]
    chunks = chunk_resume(RESUME_BACKEND)
    assert len(chunks) >= 4 and all(len(c["text"].split()) <= 140 for c in chunks)


# ---------- job parser ----------
@pytest.mark.parametrize("text,expected", [
    ("$120k - $150k", (120000, 150000, "USD")),
    ("Salary: $95,000 to $120,000", (95000, 120000, "USD")),
    ("€60.000–€80.000", (60000, 80000, "EUR")),
    ("£45k-£55k", (45000, 55000, "GBP")),
    ("₹18,00,000 - 25,00,000", (1800000, 2500000, "INR")),
    ("18-25 LPA", (1800000, 2500000, "INR")),
    ("$80-120", (None, None, None)),
    ("no pay info", (None, None, None)),
])
def test_salary(text, expected):
    assert parse_salary(text) == expected


def test_years_and_preferred_split():
    assert parse_min_years("Requires 5+ years and 3 years of Python") == 3.0
    req, pref = split_required_preferred("Python and SQL required.\nNice to have:\nKafka, dbt, Python")
    assert req == ["python", "sql"] and pref == ["dbt", "kafka"]


def test_soft_skills_excluded_and_hash_stable():
    d = enrich({"title": "Data Engineer", "company": "X", "description": "Strong communication and leadership. Python, SQL, Airflow."})
    assert "communication" not in d["required_skills"]
    d2 = enrich({"title": "data engineer ", "company": "x", "description": "Strong communication and leadership. Python, SQL, Airflow."})
    assert d["content_hash"] == d2["content_hash"]


# ---------- embeddings ----------
def test_embedder_properties():
    e = LocalHashEmbedder(384)
    v = e.embed_one("Python backend engineer")
    assert len(v) == 384 and abs(sum(x * x for x in v) - 1) < 1e-3
    assert v == e.embed_one("Python backend engineer")  # deterministic


def test_embedder_semantic_ordering():
    e = LocalHashEmbedder(384)
    q = e.embed_one("Developer building Python APIs with Django, Postgres and k8s")
    close = e.embed_one("Backend Engineer. FastAPI, PostgreSQL, Kubernetes, Docker, REST APIs")
    far = e.embed_one("Pediatric nurse providing patient care and administering medication")
    assert cosine(q, close) > 0.3 > cosine(q, far)
    assert cosine(e.embed_one("k8s"), e.embed_one("Kubernetes")) > 0.5  # alias normalisation


def test_openai_embedder_with_mock_transport():
    def handler(request: httpx.Request):
        body = json.loads(request.content)
        assert body["dimensions"] == 8 and request.headers["authorization"].startswith("Bearer ")
        data = [{"index": i, "embedding": [float(i + 1)] * 8} for i, _ in enumerate(body["input"])]
        return httpx.Response(200, json={"data": data[::-1]})  # out-of-order on purpose

    e = OpenAIEmbedder(8, client=httpx.Client(transport=httpx.MockTransport(handler)))
    out = e.embed(["a", "b"])
    assert len(out) == 2 and abs(sum(x * x for x in out[0]) - 1) < 1e-3


# ---------- matching ----------
class J:
    def __init__(self, **kw):
        self.__dict__.update(dict(required_skills=[], preferred_skills=[], min_years=None, seniority="mid", remote=False,
                                  location="", salary_max=None, embedding=None), **kw)


def test_matching_components():
    inp = MatchInput(skills=["python", "react", "postgresql"], years=4, embedding=None, prefs={})
    full = score_job(inp, J(required_skills=["python", "postgresql"], min_years=3))
    assert full["components"]["skills"]["score"] == 1.0 and not full["missing_required"]
    related = score_job(inp, J(required_skills=["vue", "mysql"], min_years=3))
    assert related["components"]["skills"]["score"] == 0.5
    assert {r["skill"] for r in related["related_skills"]} == {"vue", "mysql"}
    none = score_job(inp, J(required_skills=["kubernetes", "terraform"], min_years=3))
    assert none["components"]["skills"]["score"] == 0.0 and none["missing_required"] == ["kubernetes", "terraform"]
    assert full["score"] > related["score"] > none["score"]


def test_experience_and_preferences():
    inp = MatchInput(skills=["python"], years=1, embedding=None, prefs={"remote_only": True, "min_salary": 100000})
    r = score_job(inp, J(required_skills=["python"], min_years=5, remote=False, salary_max=80000))
    assert r["components"]["experience"]["score"] < 0.6
    assert r["components"]["preferences"]["score"] <= 0.2
    assert any("below your minimum" in n for n in r["notes"])


# ---------- skill gap plan ----------
def test_plan_orders_prerequisites_first():
    missing = [{"skill": "kubernetes", "priority": 1.0}, {"skill": "docker", "priority": 0.5}]
    plan = build_plan(missing, have={"python", "linux"})
    order = [p["skill"] for p in plan]
    assert order.index("docker") < order.index("kubernetes")
    assert plan[1]["starts_week"] == plan[0]["est_weeks"] + 1


# ---------- extraction ----------
def test_extract_txt_and_errors():
    assert "Python" in extract_text("cv.txt", RESUME_BACKEND.encode())
    for name, data in [("cv.txt", b""), ("cv.pdf", b"not a pdf at all" * 20), ("cv.docx", b"nope" * 50), ("cv.exe", b"x" * 500), ("cv.txt", b"short")]:
        with pytest.raises(ExtractionError):
            extract_text(name, data)


def test_extract_pdf_and_docx():
    from docx import Document
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in RESUME_BACKEND.split("\n")[:30]:
        c.drawString(40, y, line[:100])
        y -= 14
    c.save()
    assert "FastAPI" in extract_text("cv.pdf", buf.getvalue())

    d = Document()
    for line in RESUME_BACKEND.split("\n"):
        d.add_paragraph(line)
    out = io.BytesIO()
    d.save(out)
    assert "PostgreSQL" in extract_text("cv.docx", out.getvalue())


# ---------- LLM client ----------
def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_anthropic_request_and_parse(monkeypatch):
    monkeypatch.setattr(llm_mod.settings, "anthropic_api_key", "test-key")
    seen = {}

    def handler(request: httpx.Request):
        seen["url"], seen["headers"], seen["body"] = str(request.url), request.headers, json.loads(request.content)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Hello "}, {"type": "text", "text": "world"}]})

    c = llm_mod.LLMClient("anthropic", "some-model", _client(handler))
    assert c.complete("sys", "hi") == "Hello world"
    assert seen["url"].endswith("/v1/messages") and seen["headers"]["x-api-key"] == "test-key"
    assert seen["body"]["system"] == "sys" and seen["body"]["messages"][0]["content"] == "hi"


def test_openai_compatible_and_errors(monkeypatch):
    monkeypatch.setattr(llm_mod.settings, "openai_api_key", "k")
    ok = llm_mod.LLMClient("openai", "m", _client(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": " yo "}}]})))
    assert ok.complete("s", "u") == "yo"
    for resp in (httpx.Response(500, text="boom"), httpx.Response(200, json={"unexpected": 1})):
        bad = llm_mod.LLMClient("openai", "m", _client(lambda r, resp=resp: resp))
        with pytest.raises(llm_mod.LLMError):
            bad.complete("s", "u")


def test_get_llm_none_by_default(monkeypatch):
    assert llm_mod.get_llm() is None
