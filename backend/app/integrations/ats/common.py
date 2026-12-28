import re
from typing import Any
from urllib.parse import urlsplit


def contact_email(description: str) -> str:
    match = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.sub(r"<[^>]+>", " ", description), re.I)
    return match.group(0)[:254] if match else ""


def safe_job(job: dict[str, Any] | None) -> dict[str, str] | None:
    if not job or not job.get("title"):
        return None
    for key in ("url", "apply_url"):
        parsed = urlsplit(str(job.get(key, "")))
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            job[key] = ""
    job["apply_url"] = job.get("apply_url") or job.get("url", "")
    return job if job["apply_url"] else None
