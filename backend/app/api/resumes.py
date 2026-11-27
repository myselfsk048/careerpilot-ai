from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..models import Resume, User
from ..schemas import ResumeOut, ResumeSummary, ResumeTextIn
from ..services.extraction import ExtractionError, extract_text, normalize_text
from ..services.ingest import create_resume

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _summary(r: Resume) -> dict:
    return {"id": r.id, "filename": r.filename, "years_experience": r.years_experience, "skills": r.skills,
            "is_active": r.is_active, "created_at": r.created_at, "score": (r.analysis or {}).get("score")}


def _out(r: Resume) -> dict:
    return {**_summary(r), "analysis": r.analysis, "embedding_model": r.embedding_model}


@router.post("", response_model=ResumeOut, status_code=201)
async def upload(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    try:
        text = extract_text(file.filename or "resume", data)
    except ExtractionError as exc:
        raise HTTPException(422, str(exc))
    return _out(create_resume(db, user.id, file.filename or "resume", text))


@router.post("/text", response_model=ResumeOut, status_code=201)
def from_text(body: ResumeTextIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    text = normalize_text(body.text)
    if len(text) < 80:
        raise HTTPException(422, "Resume text is too short.")
    return _out(create_resume(db, user.id, body.name, text))


@router.get("", response_model=list[ResumeSummary])
def list_resumes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(Resume.id.desc())).all()
    return [_summary(r) for r in rows]


@router.get("/active", response_model=ResumeOut)
def active(user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.scalar(select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True)).order_by(Resume.id.desc()))
    if not r:
        raise HTTPException(404, "No resume uploaded yet.")
    return _out(r)


def _own(db: Session, user: User, rid: int) -> Resume:
    r = db.get(Resume, rid)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Resume not found.")
    return r


@router.get("/{rid}", response_model=ResumeOut)
def get_resume(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _out(_own(db, user, rid))


@router.post("/{rid}/activate", response_model=ResumeOut)
def activate(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _own(db, user, rid)
    for other in db.scalars(select(Resume).where(Resume.user_id == user.id)):
        other.is_active = other.id == r.id
    db.commit()
    return _out(r)


@router.delete("/{rid}", status_code=204)
def delete(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _own(db, user, rid)
    was_active = r.is_active
    db.delete(r)
    db.commit()
    if was_active:
        nxt = db.scalar(select(Resume).where(Resume.user_id == user.id).order_by(Resume.id.desc()))
        if nxt:
            nxt.is_active = True
            db.commit()
