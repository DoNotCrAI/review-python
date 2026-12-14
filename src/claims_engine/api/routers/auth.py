from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.ratelimit import check_login_attempts
from ...core.security import create_access_token, verify_password
from ...models.tenant import Tenant
from ...models.user import User
from ...services import magic_link
from ..deps import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    tenant: str
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/token", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if not check_login_attempts(body.tenant, body.email):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many login attempts")
    user = db.scalars(
        select(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .where(Tenant.slug == body.tenant, User.email == body.email, User.is_active.is_(True))
    ).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")
    token = create_access_token(str(user.id), user.tenant_id, list(user.roles))
    return TokenResponse(access_token=token)


class MagicLinkRequest(BaseModel):
    email: EmailStr
    next: str = "/claims"


@router.post("/magic-link", status_code=status.HTTP_202_ACCEPTED)
def request_magic_link(body: MagicLinkRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    magic_link.request_link(db, body.email, body.next)
    return {"status": "sent"}


@router.get("/magic")
def redeem_magic_link(token: str, next: str = "/claims", db: Session = Depends(get_db)) -> RedirectResponse:
    try:
        access_token, _ = magic_link.redeem(db, token)
    except magic_link.MagicLinkError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    response = RedirectResponse(next, status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie("access_token", access_token, httponly=True, samesite="lax")
    return response
