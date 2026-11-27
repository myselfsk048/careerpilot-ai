from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import ChatMessage, User
from ..schemas import AskIn
from ..security import limiter
from ..services.rag import answer

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask")
def ask(body: AskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limiter.check(f"ask:{user.id}", 40, 600)
    res = answer(db, user, body.question)
    db.add(ChatMessage(user_id=user.id, role="user", content=body.question))
    db.add(ChatMessage(user_id=user.id, role="assistant", content=res["answer"], sources=res["sources"], mode=res["mode"]))
    db.commit()
    return res


@router.get("/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id).order_by(ChatMessage.id.desc()).limit(60)).all()
    return [{"id": m.id, "role": m.role, "content": m.content, "sources": m.sources, "mode": m.mode,
             "created_at": m.created_at} for m in reversed(rows)]


@router.delete("/history", status_code=204)
def clear(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    db.commit()
