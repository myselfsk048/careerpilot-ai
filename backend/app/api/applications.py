from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Application, ApplicationEvent, Job, User
from ..schemas import ApplicationIn, ApplicationOut, ApplicationPatch, EventOut

router = APIRouter(prefix="/applications", tags=["tracker"])


def _own(db: Session, user: User, aid: int) -> Application:
    a = db.get(Application, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Application not found.")
    return a


@router.get("", response_model=list[ApplicationOut])
def list_apps(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.user_id == user.id).order_by(Application.updated_at.desc())).all()


@router.post("", response_model=ApplicationOut, status_code=201)
def create(body: ApplicationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    company, title = body.company, body.title
    if body.job_id is not None:
        job = db.get(Job, body.job_id)
        if not job or (job.owner_id is not None and job.owner_id != user.id):
            raise HTTPException(404, "Job not found.")
        existing = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_id == job.id))
        if existing:
            raise HTTPException(409, f"Already tracked (application {existing.id}).")
        company, title = job.company, job.title
    if not company or not title:
        raise HTTPException(422, "Provide a job_id, or both company and title.")
    app = Application(user_id=user.id, job_id=body.job_id, company=company, title=title, status=body.status, notes=body.notes,
                      next_action=body.next_action, next_action_at=body.next_action_at,
                      applied_at=datetime.now(timezone.utc) if body.status == "applied" else None)
    db.add(app)
    db.flush()
    db.add(ApplicationEvent(application_id=app.id, from_status=None, to_status=app.status, note="Added to tracker"))
    db.commit()
    db.refresh(app)
    return app


@router.patch("/{aid}", response_model=ApplicationOut)
def update(aid: int, body: ApplicationPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = _own(db, user, aid)
    data = body.model_dump(exclude_unset=True)
    note = data.pop("event_note", "")
    new_status = data.pop("status", None)
    for k, v in data.items():
        setattr(app, k, v)
    if new_status and new_status != app.status:
        db.add(ApplicationEvent(application_id=app.id, from_status=app.status, to_status=new_status, note=note))
        app.status = new_status
        if new_status == "applied" and not app.applied_at:
            app.applied_at = datetime.now(timezone.utc)
    app.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(app)
    return app


@router.get("/{aid}/events", response_model=list[EventOut])
def events(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own(db, user, aid).events


@router.delete("/{aid}", status_code=204)
def delete(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, user, aid))
    db.commit()
