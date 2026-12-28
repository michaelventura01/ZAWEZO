"""Google OAuth and Gmail API transport. Only gmail.send is requested."""
import base64
import secrets
import time
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken

from app.config import env
from app.storage import delete_secret, load_secret, save_secret

OAUTH_STATES: dict[str, float] = {}
SCOPE = "https://www.googleapis.com/auth/gmail.send"
DEFAULT_REDIRECT = "http://localhost:8000/auth/google/callback"


def token_box() -> Fernet:
    key = env("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("Configure TOKEN_ENCRYPTION_KEY before connecting Gmail.")
    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY must be a Fernet key.") from exc


def authorization_url() -> str:
    client_id, client_secret = env("GOOGLE_CLIENT_ID"), env("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Configure GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET first.")
    state = secrets.token_urlsafe(32)
    OAUTH_STATES[state] = time.time() + 600
    query = {"client_id": client_id, "redirect_uri": env("GOOGLE_REDIRECT_URI", DEFAULT_REDIRECT),
        "response_type": "code", "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state}
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(query)


async def finish_authorization(code: str, state: str) -> None:
    expires = OAUTH_STATES.pop(state, 0)
    if not code or expires < time.time():
        raise ValueError("Google authorization state expired. Start the connection again.")
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": env("GOOGLE_CLIENT_ID"), "client_secret": env("GOOGLE_CLIENT_SECRET"),
            "redirect_uri": env("GOOGLE_REDIRECT_URI", DEFAULT_REDIRECT), "grant_type": "authorization_code"})
        response.raise_for_status()
        tokens = response.json()
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        raise ValueError("Google did not return offline access. Re-authorize with consent.")
    save_secret("google_refresh_token", token_box().encrypt(refresh_token.encode()).decode())


def is_connected() -> bool:
    return bool(load_secret("google_refresh_token"))


def disconnect() -> None:
    delete_secret("google_refresh_token")


async def send_message(recipient: str, subject: str, body: str) -> None:
    encrypted = load_secret("google_refresh_token")
    if not encrypted:
        raise RuntimeError("Connect Gmail first.")
    try:
        refresh_token = token_box().decrypt(encrypted.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Stored Gmail credential could not be decrypted.") from exc
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post("https://oauth2.googleapis.com/token", data={
            "client_id": env("GOOGLE_CLIENT_ID"), "client_secret": env("GOOGLE_CLIENT_SECRET"),
            "refresh_token": refresh_token, "grant_type": "refresh_token"})
        response.raise_for_status()
        access_token = response.json()["access_token"]
        message = EmailMessage()
        message["To"] = recipient.strip()
        message["Subject"] = subject.strip()
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
        sent = await client.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {access_token}"}, json={"raw": raw})
        sent.raise_for_status()
