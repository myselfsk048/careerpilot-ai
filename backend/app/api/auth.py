from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import COOKIE, current_user
from ..models import User
from ..schemas import AuthOut, LoginIn, ProfileUpdate, RegisterIn, UserOut
from ..security import client_ip, create_token, hash_password, limiter, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
_DUMMY_HASH = hash_password("not-a-real-password")  # constant-time-ish login for unknown emails


def _set_cookie(resp: Response, token: str):
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=settings.cookie_secure,
                    max_age=settings.access_token_minutes * 60, path="/")


@router.post("/register", response_model=AuthOut, status_code=201)
def register(body: RegisterIn, request: Request, resp: Response, db: Session = Depends(get_db)):
    limiter.check(f"reg:{client_ip(request)}", 20, 3600)
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists.")
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name.strip(), preferences={})
    db.add(user)
    db.commit()
    token = create_token(user.id)
    _set_cookie(resp, token)
    return {"user": user, "access_token": token}


@router.post("/login", response_model=AuthOut)
def login(body: LoginIn, request: Request, resp: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    limiter.check(f"login:{client_ip(request)}:{email}", 10, 300)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(401, "Incorrect email or password.")
    token = create_token(user.id)
    _set_cookie(resp, token)
    return {"user": user, "access_token": token}


@router.post("/logout", status_code=204)
def logout(resp: Response):
    resp.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.preferences is not None:
        user.preferences = body.preferences.model_dump()
    db.commit()
    return user
