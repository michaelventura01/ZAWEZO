from typing import Any

from app.integrations.ats.common import contact_email


def normalize(item: dict[str, Any], company: str) -> dict[str, str]:
    description = item.get("descriptionPlain", "") or item.get("description", "") or ""
    categories = item.get("categories") or {}
    link = item.get("hostedUrl", "") or item.get("applyUrl", "") or ""
    return {"source_id": str(item.get("id", link)), "title": item.get("text", ""), "company": company,
        "location": categories.get("location", "") if isinstance(categories, dict) else "",
        "url": item.get("hostedUrl", link), "apply_url": item.get("applyUrl", link),
        "description": description, "posted_at": str(item.get("createdAt", "") or ""),
        "email": contact_email(description)}
