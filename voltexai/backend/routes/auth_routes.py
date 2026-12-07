"""
VoltexAI - Auth routes
POST /api/auth/register     - create account (tokens, or "check your email" when
                              verification is required)
POST /api/auth/login        - email + password -> access + refresh tokens
POST /api/auth/verify       - confirm email from the emailed link -> tokens
POST /api/auth/resend-verification - send a fresh verification link
POST /api/auth/refresh      - swap refresh token for new access token
POST /api/auth/logout       - client-side token discard (stateless JWT)
GET  /api/auth/me           - current user profile + subscription
POST /api/auth/forgot       - email a reset token
POST /api/auth/reset        - submit reset token + new password
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from jose import JWTError

from ..config import settings
from ..database import get_db
from ..models import User
from ..services.auth_service import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, create_reset_token,
    create_verification_token, decode_token,
)
from ..services.subscription_service import get_or_create_free
from ..services import email_service
from ..middleware.rate_limit import throttle
from ..middleware.auth_middleware import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ---------- schemas ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = None
    country: str | None = None
    phone: str | None = None
    referral_code: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class SignupOut(BaseModel):
    """Register response: tokens, or verification_required with no tokens."""
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    verification_required: bool = False
    email: str | None = None
    message: str | None = None


class EmailIn(BaseModel):
    email: EmailStr


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class MeOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str | None
    country: str | None
    phone: str | None
    plan: str
    plan_status: str
    role: str
    is_verified: bool
    created_at: datetime


def _user_to_me(user: User) -> MeOut:
    sub = user.subscription
    return MeOut(
        id=user.id, email=user.email, full_name=user.full_name,
        country=user.country, phone=user.phone,
        plan=(sub.plan.value if sub else "free"),
        plan_status=(sub.status.value if sub else "active"),
        role=user.role.value,
        is_verified=user.is_verified, created_at=user.created_at,
    )


def _issue_tokens(user: User) -> TokenPair:
    plan = user.subscription.plan.value if user.subscription else "free"
    return TokenPair(
        access_token=create_access_token(user.id, user.email, plan),
        refresh_token=create_refresh_token(user.id),
    )


# ---------- routes ----------
def _send_verification(user: User) -> bool:
    try:
        return bool(email_service.send_verification_email(
            user.email, user.full_name, create_verification_token(user.id)))
    except Exception:
        return False


def _unverified_response(email: str) -> JSONResponse:
    return JSONResponse(status_code=403, content={
        "detail": "Please confirm your email first. We've sent a new link to "
                  f"{email}; check your inbox and spam folder.",
        "code": "email_not_verified", "email": email})


@router.post("/register", response_model=SignupOut, status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    throttle(request, "register", limit=8, window_s=300)
    if db.query(User).filter(User.email == data.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        country=data.country,
        phone=data.phone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    get_or_create_free(db, user)
    db.refresh(user)
    # affiliate: attribute a pending referral when a code was supplied,
    # and reward the referrer with Voltex Coin (best-effort, deduped per friend)
    if data.referral_code:
        try:
            from ..services import referral_service, voltex_coin_service
            ref = referral_service.attribute(db, data.referral_code, referred_user_id=user.id)
            if ref:
                voltex_coin_service.award_referral(db, ref)
        except Exception:
            pass
    # Voltex Coin welcome grant (best-effort, idempotent)
    try:
        from ..services import voltex_coin_service
        voltex_coin_service.award(db, user.id, "signup_bonus", once=True)
    except Exception:
        pass
    sent = _send_verification(user)
    if settings.verification_required:
        # no session until the email is confirmed; the welcome email follows verification
        return SignupOut(
            verification_required=True, email=user.email,
            message=(f"We've sent a confirmation link to {user.email}. Open it to "
                     "activate your account." if sent else
                     "Your account is created, but the confirmation email couldn't be "
                     "sent. Use 'Resend link' in a minute."))
    try:
        email_service.send_welcome_email(user.email, user.full_name)
    except Exception:
        pass
    return SignupOut(**_issue_tokens(user).model_dump())


class VerifyIn(BaseModel):
    token: str


@router.post("/verify")
def verify_email(data: VerifyIn, db: Session = Depends(get_db)):
    """Confirm the email and sign the user straight in (returns tokens)."""
    try:
        payload = decode_token(data.token, expected_type="verify")
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(400, "Invalid or expired verification token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    first_time = not user.is_verified
    user.is_verified = True
    db.commit()
    db.refresh(user)
    if first_time:
        try:
            email_service.send_welcome_email(user.email, user.full_name)
        except Exception:
            pass
    if not user.is_active:
        return {"message": "Email verified", "is_verified": True}
    return {"message": "Email verified", "is_verified": True,
            **_issue_tokens(user).model_dump()}


@router.post("/resend-verification", status_code=202)
def resend_verification(data: EmailIn, request: Request, db: Session = Depends(get_db)):
    throttle(request, "resend-verify", limit=4, window_s=600)
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if user and not user.is_verified:
        _send_verification(user)
    # same answer either way, so this can't be used to find registered emails
    return {"message": "If that account needs confirming, a new link is on its way."}


@router.post("/login", response_model=TokenPair)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    throttle(request, "login", limit=10, window_s=60)
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(403, "Account disabled")
    if settings.verification_required and not user.is_verified:
        _send_verification(user)
        return _unverified_response(user.email)
    user.last_login_at = datetime.utcnow()
    db.commit()
    db.refresh(user)
    return _issue_tokens(user)


@router.post("/refresh", response_model=TokenPair)
def refresh(data: RefreshIn, db: Session = Depends(get_db)):
    try:
        payload = decode_token(data.refresh_token, expected_type="refresh")
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid refresh token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(401, "User not found or inactive")
    return _issue_tokens(user)


@router.post("/logout", status_code=204)
def logout(_: User = Depends(get_current_user)):
    # Stateless JWT - the client discards tokens. For revocation in production,
    # maintain a denylist keyed by jti in Redis.
    return


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return _user_to_me(user)


@router.post("/forgot", status_code=202)
def forgot_password(data: ForgotIn, request: Request, db: Session = Depends(get_db)):
    throttle(request, "forgot", limit=5, window_s=300)
    user = db.query(User).filter(User.email == data.email.lower()).first()
    # Always 202 to avoid email enumeration
    if user:
        token = create_reset_token(user.id)
        email_service.send_password_reset_email(user.email, token)
    return {"message": "If that email exists, a reset link has been sent"}


@router.post("/reset", status_code=200)
def reset_password(data: ResetIn, db: Session = Depends(get_db)):
    try:
        payload = decode_token(data.token, expected_type="reset")
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(400, "Invalid or expired reset token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"message": "Password updated"}
