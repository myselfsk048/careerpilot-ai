import csv
import io
import json

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Job, User
from ..schemas import JobIn, JobOut
from ..services.ingest import DuplicateJob, create_job
from ..services.matching import score_job
from ..services.recommend import active_resume, match_input, recommend
from ..services.search import search_jobs
from ..services.skill_gap import gap_for_job
from ..services.tailor import tailor

router = APIRouter(tags=["jobs"])
MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_IMPORT_ROWS = 500


def _visible_job(db: Session, user: User, jid: int) -> Job:
    job = db.get(Job, jid)
    if not job or (job.owner_id is not None and job.owner_id != user.id):
        raise HTTPException(404, "Job not found.")
    return job


def _need_resume(db: Session, user: User):
    r = active_resume(db, user.id)
    if not r:
        raise HTTPException(409, "Upload a resume first to see match scores.")
    return r


@router.post("/jobs", response_model=JobOut, status_code=201)
def add_job(body: JobIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        return create_job(db, user.id, body.model_dump())
    except DuplicateJob as dup:
        raise HTTPException(409, f"This job already exists (id {dup.job.id}).")


def _rows_from_upload(filename: str, data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    if filename.lower().endswith(".json"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            raise HTTPException(422, "Invalid JSON file.")
        rows = obj if isinstance(obj, list) else obj.get("jobs") if isinstance(obj, dict) else None
        if not isinstance(rows, list):
            raise HTTPException(422, "JSON must be a list of jobs or an object with a 'jobs' list.")
        return rows
    if filename.lower().endswith(".csv"):
        return list(csv.DictReader(io.StringIO(text)))
    raise HTTPException(422, "Upload a .csv or .json file.")


@router.post("/jobs/import")
async def import_jobs(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = await file.read(MAX_IMPORT_BYTES + 1)
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(413, "Import file is larger than 2 MB.")
    rows = _rows_from_upload(file.filename or "", data)[: MAX_IMPORT_ROWS + 1]
    if len(rows) > MAX_IMPORT_ROWS:
        raise HTTPException(422, f"Too many rows (max {MAX_IMPORT_ROWS}).")
    created, dups, errors = 0, 0, []
    for i, row in enumerate(rows, start=1):
        try:
            clean = {k: (v.strip() if isinstance(v, str) else v) for k, v in dict(row).items() if k in JobIn.model_fields}
            for k in ("salary_min", "salary_max"):
                clean[k] = int(float(clean[k])) if clean.get(k) not in (None, "") else None
            if isinstance(clean.get("remote"), str):
                clean["remote"] = clean["remote"].lower() in ("1", "true", "yes", "y") if clean["remote"] else None
            for k in [k for k, v in clean.items() if v == "" and k != "description"]:
                clean.pop(k)
            payload = JobIn(**clean).model_dump()
            create_job(db, user.id, payload)
            created += 1
        except DuplicateJob:
            dups += 1
        except Exception as exc:  # noqa: BLE001 - report per-row problem without aborting the import
            db.rollback()
            errors.append({"row": i, "error": str(exc).splitlines()[0][:160]})
    return {"created": created, "duplicates": dups, "errors": errors[:25]}


@router.get("/jobs")
def list_jobs(q: str = Query("", max_length=300), remote: bool | None = None, location: str = Query("", max_length=100),
              min_salary: int | None = Query(None, ge=0), seniority: str = Query("", max_length=20),
              skills: str = Query("", max_length=300), limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0),
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    res = search_jobs(db, user.id, q=q, remote=remote, location=location, min_salary=min_salary, seniority=seniority,
                      skills=[s.strip().lower() for s in skills.split(",") if s.strip()], limit=limit, offset=offset)
    resume = active_resume(db, user.id)
    inp = match_input(user, resume) if resume else None
    items = []
    for it in res["items"]:
        row = {"job": JobOut.model_validate(it["job"]), "relevance": it["relevance"], "match": None}
        if inp:
            m = score_job(inp, it["job"])
            row["match"] = {"score": m["score"], "label": m["label"]}
        items.append(row)
    return {"total": res["total"], "expanded_with": res["expanded_with"], "items": items, "has_resume": bool(resume)}


@router.get("/recommendations")
def recommendations(limit: int = Query(10, ge=1, le=30), user: User = Depends(current_user), db: Session = Depends(get_db)):
    resume = _need_resume(db, user)
    recs = recommend(db, user, resume, limit=limit)
    return [{"job": JobOut.model_validate(r["job"]), "match": r["match"]} for r in recs]


@router.get("/jobs/{jid}", response_model=JobOut)
def get_job(jid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _visible_job(db, user, jid)


@router.delete("/jobs/{jid}", status_code=204)
def delete_job(jid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = _visible_job(db, user, jid)
    if job.owner_id != user.id:
        raise HTTPException(403, "Shared sample jobs cannot be deleted.")
    db.delete(job)
    db.commit()


@router.get("/jobs/{jid}/match")
def job_match(jid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = _visible_job(db, user, jid)
    resume = _need_resume(db, user)
    return {"match": score_job(match_input(user, resume), job), "gap": gap_for_job(resume.skills or [], job)}


@router.post("/jobs/{jid}/tailor")
def job_tailor(jid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = _visible_job(db, user, jid)
    resume = _need_resume(db, user)
    return tailor(resume, job, user.full_name)
