from typing import Any

from app.integrations.ats.common import contact_email


def normalize(item: dict[str, Any], company: str) -> dict[str, str]:
    description = item.get("descriptionPlain", "") or item.get("descriptionHtml", "") or ""
    link = item.get("jobUrl", "") or item.get("applyUrl", "") or ""
    return {"source_id": str(item.get("id", link)), "title": item.get("title", ""), "company": company,
        "location": ", ".join(str(x) for x in [item.get("location", ""), item.get("workplaceType", "")] if x),
        "url": item.get("jobUrl", link), "apply_url": item.get("applyUrl", link),
        "description": description, "posted_at": str(item.get("publishedAt", "") or ""),
        "email": contact_email(description)}
