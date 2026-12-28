import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.integrations import gmail_client
from app.services.email_service import draft_for_job, send_application_email

router = APIRouter(tags=["email"])


class DraftInput(BaseModel):
    profile_id: str
    recipient: str = ""


class SendInput(BaseModel):
    profile_id: str
    recipient: str
    subject: str
    body: str


@router.post("/api/jobs/{job_id}/draft")
async def create_email_draft(job_id: str, payload: DraftInput):
    try:
        return await draft_for_job(job_id, payload.profile_id, payload.recipient)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Email draft failed: {str(exc)[:180]}") from exc


@router.get("/api/mail/status")
def mail_status():
    return {"connected": gmail_client.is_connected()}


@router.get("/auth/google")
def google_auth():
    try:
        return RedirectResponse(gmail_client.authorization_url())
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/auth/google/callback")
async def google_callback(code: str = "", state: str = "", error: str = ""):
    if error:
        raise HTTPException(400, "Google authorization was cancelled.")
    try:
        await gmail_client.finish_authorization(code, state)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return RedirectResponse("/#mail-connected", status_code=303)


@router.post("/api/jobs/{job_id}/send")
async def send_email(job_id: str, payload: SendInput):
    if (not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", payload.recipient.strip())
            or not payload.subject.strip() or not payload.body.strip()):
        raise HTTPException(400, "Valid recipient, subject, and message are required.")
    try:
        await send_application_email(job_id, payload.profile_id, payload.recipient, payload.subject, payload.body)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Gmail send failed: {str(exc)[:180]}") from exc
    return {"sent": True}


@router.delete("/api/mail")
def disconnect_mail():
    gmail_client.disconnect()
    return {"connected": False}
