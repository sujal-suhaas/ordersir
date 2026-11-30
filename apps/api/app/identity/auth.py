import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import delete, insert, select, update

from app.db import auth_sessions, users
from app.errors import ApiError

router = APIRouter(prefix="/api/v1/auth")
hasher = PasswordHasher()
ACCESS_SECONDS = 900
REFRESH_TTL = timedelta(days=7)
COOKIE = "ordersir_refresh"
COOKIE_PATH = "/api/v1/auth"
Role = Literal["owner", "manager", "waiter", "kitchen"]
NonEmpty = Annotated[str, StringConstraints(min_length=1, max_length=256)]
bearer = HTTPBearer(auto_error=False)


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Principal(Payload):
    id: UUID
    restaurant_id: UUID
    name: str
    role: Role


class AuthSession(Payload):
    principal: Principal
    access_token: str
    expires_in: int = ACCESS_SECONDS
    token_type: Literal["Bearer"] = "Bearer"


class DemoLogin(Payload):
    role: Literal["waiter", "kitchen", "admin"]


class PasswordLogin(Payload):
    identifier: NonEmpty
    password: NonEmpty


class PinLogin(Payload):
    identifier: NonEmpty
    pin: NonEmpty


def hash_secret(secret: str) -> str:
    return hasher.hash(secret)


def hash_refresh(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def unauthorized():
    return ApiError(401, "unauthorized", "Sign in to continue.")


def permitted_user(user, request: Request):
    return user is not None and user.is_active and (request.app.state.demo or not user.is_demo)


def serialize_session(request, response, user, session_id, refresh, expires_at):
    now = datetime.now(UTC)
    principal = Principal(
        id=user.id, restaurant_id=user.restaurant_id, name=user.name, role=user.role
    )
    access = jwt.encode(
        {
            "sub": str(user.id),
            "sid": str(session_id),
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_SECONDS),
            "iss": "ordersir",
            "aud": "ordersir-api",
        },
        request.app.state.secret,
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE,
        refresh,
        max_age=max(0, int((expires_at - now).total_seconds())),
        path=COOKIE_PATH,
        httponly=True,
        secure=request.app.state.production or request.url.scheme == "https",
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return AuthSession(principal=principal, access_token=access)


def new_session(conn, request, response, user):
    now = datetime.now(UTC)
    conn.execute(delete(auth_sessions).where(auth_sessions.c.expires_at <= now))
    sid, refresh, expires = uuid4(), secrets.token_urlsafe(48), now + REFRESH_TTL
    conn.execute(
        insert(auth_sessions).values(
            id=sid, user_id=user.id, refresh_hash=hash_refresh(refresh), expires_at=expires
        )
    )
    return serialize_session(request, response, user, sid, refresh, expires)


@router.post("/demo-login", response_model=AuthSession)
def demo_login(body: DemoLogin, request: Request, response: Response):
    role = "owner" if body.role == "admin" else body.role
    if not request.app.state.demo:
        raise ApiError(403, "demo_disabled", "Demo sign-in is disabled.")
    with request.app.state.engine.begin() as conn:
        user = conn.execute(
            select(users).where(users.c.identifier == role, users.c.is_demo)
        ).first()
        if not permitted_user(user, request):
            raise ApiError(403, "demo_unavailable", "This demo account is unavailable.")
        return new_session(conn, request, response, user)


@router.post("/login", response_model=AuthSession)
def login(body: PasswordLogin | PinLogin, request: Request, response: Response):
    now = datetime.now(UTC)
    with request.app.state.engine.begin() as conn:
        user = conn.execute(
            select(users)
            .where(users.c.identifier == body.identifier.strip().casefold())
            .with_for_update()
        ).first()
        if not permitted_user(user, request):
            raise unauthorized()
        if user.locked_until and user.locked_until > now:
            raise ApiError(429, "login_limited", "Too many attempts. Try again later.")
        is_pin = isinstance(body, PinLogin)
        correct_method = is_pin == (user.role in {"waiter", "kitchen"})
        value = body.pin if is_pin else body.password
        try:
            valid = correct_method and hasher.verify(user.credential_hash, value)
        except VerificationError:
            valid = False
        if valid:
            conn.execute(
                update(users)
                .where(users.c.id == user.id)
                .values(failed_attempts=0, locked_until=None)
            )
            return new_session(conn, request, response, user)
        failures = user.failed_attempts + 1 if not user.locked_until else 1
        locked_until = now + timedelta(minutes=5) if failures >= 5 else None
        conn.execute(
            update(users)
            .where(users.c.id == user.id)
            .values(failed_attempts=failures, locked_until=locked_until)
        )
    if locked_until:
        raise ApiError(429, "login_limited", "Too many attempts. Try again later.")
    raise unauthorized()


def lookup_session(conn, condition, lock=False):
    query = (
        select(users, auth_sessions.c.id.label("sid"), auth_sessions.c.expires_at)
        .join(auth_sessions, auth_sessions.c.user_id == users.c.id)
        .where(condition, auth_sessions.c.expires_at > datetime.now(UTC))
    )
    if lock:
        query = query.with_for_update(of=auth_sessions)
    return conn.execute(query).first()


@router.post("/refresh", response_model=AuthSession)
def refresh(request: Request, response: Response):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise unauthorized()
    with request.app.state.engine.begin() as conn:
        user = lookup_session(conn, auth_sessions.c.refresh_hash == hash_refresh(raw), lock=True)
        if not permitted_user(user, request):
            raise unauthorized()
        rotated = secrets.token_urlsafe(48)
        conn.execute(
            update(auth_sessions)
            .where(auth_sessions.c.id == user.sid)
            .values(refresh_hash=hash_refresh(rotated))
        )
        return serialize_session(request, response, user, user.sid, rotated, user.expires_at)


@router.post("/logout", status_code=204)
def logout(request: Request):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise unauthorized()
    with request.app.state.engine.begin() as conn:
        result = conn.execute(
            delete(auth_sessions).where(auth_sessions.c.refresh_hash == hash_refresh(raw))
        )
        if not result.rowcount:
            raise unauthorized()
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=request.app.state.production or request.url.scheme == "https",
        samesite="strict",
    )
    return response


def current_principal(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> Principal:
    if credentials is None:
        raise unauthorized()
    return principal_from_token(request, credentials.credentials)


def principal_from_token(request, token: str) -> Principal:
    try:
        claims = jwt.decode(
            token,
            request.app.state.secret,
            algorithms=["HS256"],
            issuer="ordersir",
            audience="ordersir-api",
            options={"require": ["sub", "sid", "iat", "exp"]},
        )
        sid, uid = UUID(claims["sid"]), UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized()
    with request.app.state.engine.connect() as conn:
        user = lookup_session(conn, (auth_sessions.c.id == sid) & (users.c.id == uid))
    if not permitted_user(user, request):
        raise unauthorized()
    return Principal(id=user.id, restaurant_id=user.restaurant_id, name=user.name, role=user.role)
