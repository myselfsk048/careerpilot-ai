"""Application tailoring: keyword alignment, evidence-based cover-letter draft, optional LLM polish.

The deterministic draft only reuses sentences that already exist in the user's resume, so it cannot invent
experience. If an LLM is configured it is instructed to keep to the same facts.
"""
import re

from ..models import Job, Resume
from .embeddings import cosine, get_embedder
from .llm import LLMError, UNTRUSTED_NOTE, get_llm
from .resume_analyzer import BULLET_RE, QUANT_RE


def _resume_sentences(resume: Resume) -> list[str]:
    out = []
    for line in resume.raw_text.split("\n"):
        m = BULLET_RE.match(line)
        s = (m.group(1) if m else line).strip()
        if len(s.split()) >= 6 and not re.search(r"@|linkedin|github\.com", s, re.I):
            out.append(s)
    return out


def best_evidence(resume: Resume, job: Job, k: int = 3) -> list[str]:
    sents = _resume_sentences(resume)
    if not sents:
        return []
    emb = get_embedder()
    jvec = job.embedding if job.embedding is not None else emb.embed_one(job.description)
    vecs = emb.embed(sents)
    want = set(job.required_skills or []) | set(job.preferred_skills or [])
    from .taxonomy import extract_skills

    scored = []
    for s, v in zip(sents, vecs):
        overlap = len(want & set(extract_skills(s)))
        scored.append((cosine(jvec, v) + 0.15 * overlap + (0.1 if QUANT_RE.search(s) else 0), s))
    scored.sort(key=lambda x: -x[0])
    return [s for _, s in scored[:k]]


def keyword_alignment(resume: Resume, job: Job) -> dict:
    have = set(resume.skills or [])
    req, pref = job.required_skills or [], job.preferred_skills or []
    return {
        "present": [s for s in req + pref if s in have],
        "add_if_true": [s for s in req if s not in have],
        "nice_to_add_if_true": [s for s in pref if s not in have],
        "advice": "Only add a keyword if you genuinely have the experience; then show it inside a bullet with a measurable result, not just in a skills list.",
    }


def draft_cover_letter(resume: Resume, job: Job, user_name: str) -> str:
    ev = best_evidence(resume, job)
    have = [s for s in (job.required_skills or []) if s in set(resume.skills or [])][:4]
    skills_txt = ", ".join(have) if have else "the skills described in the posting"
    lines = [
        "Dear Hiring Team,", "",
        f"I am excited to apply for the {job.title} role at {job.company}. My background in {skills_txt} lines up closely with what you are looking for.",
        "",
    ]
    if ev:
        lines.append("A few examples from my experience that are relevant to this role:")
        lines += [f"• {e.rstrip('.')}." for e in ev]
        lines.append("")
    lines += [
        f"I would welcome the chance to discuss how I can contribute to {job.company}. Thank you for your time and consideration.",
        "", "Sincerely,", user_name or "[Your name]",
    ]
    return "\n".join(lines)


def tailor(resume: Resume, job: Job, user_name: str) -> dict:
    letter = draft_cover_letter(resume, job, user_name)
    mode = "template"
    llm = get_llm()
    if llm:
        ev = best_evidence(resume, job, 5)
        try:
            polished = llm.complete(
                "You are a careful career coach. Rewrite the draft cover letter so it reads naturally and persuasively "
                "in under 250 words. Use ONLY facts present in the supplied evidence; never invent employers, metrics, "
                "or skills. " + UNTRUSTED_NOTE,
                f"<context>Job: {job.title} at {job.company}\nRequired skills: {', '.join(job.required_skills or [])}\n"
                f"Evidence from resume:\n- " + "\n- ".join(ev) + f"\n\nDraft:\n{letter}</context>",
                max_tokens=700,
            )
            if polished:
                letter, mode = polished, "llm"
        except LLMError:
            pass
    return {
        "keyword_alignment": keyword_alignment(resume, job),
        "evidence": best_evidence(resume, job, 3),
        "cover_letter": letter,
        "cover_letter_mode": mode,
    }
