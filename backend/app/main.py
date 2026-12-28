"""Application assembly: configuration, middleware, API router and React assets."""
import hashlib
import hmac
import secrets
import time

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from app.api.routes import router
from app.config import env
from app.storage import close_client, init_db

app = FastAPI(title="ZAWEZO", version="0.2.0")
app.include_router(router)
SESSION_COOKIE = "zawezo_session"
SESSION_TTL_SECONDS = 12 * 60 * 60


class LoginCredentials(BaseModel):
    username: str
    password: str


def session_signature(expires: int) -> str:
    username = env("APP_USERNAME", "michaelventura")
    password = env("APP_PASSWORD")
    key = hashlib.sha256(f"zawezo-session:{username}:{password}".encode()).digest()
    return hmac.new(key, str(expires).encode(), hashlib.sha256).hexdigest()


def valid_session(value: str | None) -> bool:
    if not value or "." not in value:
        return False
    expires_text, supplied_signature = value.split(".", 1)
    try:
        expires = int(expires_text)
    except ValueError:
        return False
    if expires < int(time.time()):
        return False
    return secrets.compare_digest(supplied_signature, session_signature(expires))


@app.get("/api/auth/status")
def auth_status(request: Request):
    if not env("APP_PASSWORD"):
        return {"authenticated": True, "login_required": False}
    return {"authenticated": valid_session(request.cookies.get(SESSION_COOKIE)), "login_required": True}


@app.post("/api/auth/login")
def login(credentials: LoginCredentials, response: Response):
    expected_username = env("APP_USERNAME", "michaelventura")
    expected_password = env("APP_PASSWORD")
    username_ok = secrets.compare_digest(credentials.username, expected_username)
    password_ok = bool(expected_password) and secrets.compare_digest(credentials.password, expected_password)
    if not (username_ok and password_ok):
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    expires = int(time.time()) + SESSION_TTL_SECONDS
    response.set_cookie(
        SESSION_COOKIE,
        f"{expires}.{session_signature(expires)}",
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=env("APP_ENV", "local").lower() == "production",
        samesite="lax",
        path="/",
    )
    return {"authenticated": True}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return {"authenticated": False}


@app.on_event("startup")
def startup() -> None:
    if env("APP_ENV", "local").lower() == "production" and not env("APP_PASSWORD"):
        raise RuntimeError("APP_PASSWORD is required when APP_ENV=production")
    init_db()


@app.on_event("shutdown")
def shutdown() -> None:
    close_client()


@app.middleware("http")
async def single_user_password(request: Request, call_next):
    password = env("APP_PASSWORD")
    public_paths = {"/auth/google/callback", "/api/health", "/api/auth/login", "/api/auth/status", "/api/auth/logout"}
    if password and request.url.path not in public_paths:
        if not valid_session(request.cookies.get(SESSION_COOKIE)):
            return Response('{"detail":"Please sign in to ZAWEZO."}', 401, media_type="application/json")
    return await call_next(request)


