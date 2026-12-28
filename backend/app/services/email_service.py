"""Coordinates draft generation and Gmail delivery."""
from app.services.email_draft_service import generate_draft
from app.storage import get_job, mark_emailed, read_profiles, save_draft
from app.integrations.gmail_client import send_message


async def draft_for_job(job_id: str, profile_id: str, recipient: str = "") -> dict[str, str]:
    job = get_job(job_id)
    profile = next((p for p in read_profiles() if p["id"] == profile_id), None)
    if not job:
        raise LookupError("Job not found")
    if not profile:
        raise LookupError("Profile not found")
    draft = await generate_draft(job, profile)
    save_draft(job_id, profile_id, draft["subject"], draft["body"])
    return {**draft, "recipient": recipient.strip() or job["email"], "apply_url": job["apply_url"]}


async def send_application_email(job_id: str, profile_id: str, recipient: str, subject: str, body: str) -> None:
    await send_message(recipient, subject, body)
    mark_emailed(job_id, profile_id)
