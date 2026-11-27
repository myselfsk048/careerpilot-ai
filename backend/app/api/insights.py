from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import User
from ..services.insights import market_insights, personal_insights
from ..services.recommend import active_resume
from ..services.skill_gap import gap_for_role, list_roles
from ..services.taxonomy import ROLES, skills as skill_table

router = APIRouter(tags=["insights"])


@router.get("/insights")
def insights(user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = active_resume(db, user.id)
    return {"market": market_insights(db, user.id, r.skills if r else []), "personal": personal_insights(db, user.id)}


@router.get("/skills/roles")
def roles():
    return [{"name": r.name, "core": list(r.core), "nice": list(r.nice)} for r in ROLES.values()]


@router.get("/skills/taxonomy")
def taxonomy():
    return [{"name": s.name, "category": s.category} for s in skill_table().values()]


@router.get("/skills/gap")
def role_gap(role: str = Query(..., max_length=80), user: User = Depends(current_user), db: Session = Depends(get_db)):
    prof = ROLES.get(role)
    if not prof:
        raise HTTPException(404, f"Unknown role. Choose one of: {', '.join(list_roles())}")
    r = active_resume(db, user.id)
    if not r:
        raise HTTPException(409, "Upload a resume first to analyse your skill gap.")
    return gap_for_role(db, user.id, r.skills or [], prof)
