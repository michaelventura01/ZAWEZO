from typing import Any

from app.integrations.ats.common import contact_email


def normalize(item: dict[str, Any], company: str) -> dict[str, str]:
    description = item.get("content", "") or ""
    location = item.get("location") or {}
    link = item.get("absolute_url", "") or ""
    return {"source_id": str(item.get("id", link)), "title": item.get("title", ""), "company": company,
        "location": location.get("name", "") if isinstance(location, dict) else str(location),
        "url": link, "apply_url": link, "description": description,
        "posted_at": str(item.get("updated_at", "") or ""), "email": contact_email(description)}
