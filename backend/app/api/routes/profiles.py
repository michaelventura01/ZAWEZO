import re
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.storage import get_setting, put_setting, read_profiles

router = APIRouter(tags=["profiles and search setup"])

ATS_SLUG_SOURCES = {"greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "personio"}
PUBLIC_URL_SOURCES = {"workday", "teamtailor", "jobvite", "icims", "manual"}
PUBLIC_FEEDS = {"arbeitnow", "remoteok", "remotive", "jobicy", "himalayas", "weworkremotely", "getonboard"}
SUPPORTED_SOURCES = ATS_SLUG_SOURCES | PUBLIC_URL_SOURCES | PUBLIC_FEEDS


class SettingsInput(BaseModel):
    enabled_profiles: list[str]
    boards: list[dict[str, str]] = Field(default_factory=list)
    minimum_score: int = Field(default=55, ge=0, le=100)


@router.get("/api/profiles")
def profiles():
    enabled = set(get_setting("enabled_profiles", []))
    return {"profiles": [{**profile, "enabled": profile["id"] in enabled} for profile in read_profiles()]}


@router.get("/api/settings")
def settings():
    boards = get_setting("boards", [])
    current = [board for board in boards if board.get("provider") in SUPPORTED_SOURCES]
    if len(current) != len(boards):
        put_setting("boards", current)
    return {"enabled_profiles": get_setting("enabled_profiles", []), "boards": current,
        "minimum_score": get_setting("minimum_score", 55)}


@router.put("/api/settings")
def save_settings(payload: SettingsInput):
    valid_ids = {profile["id"] for profile in read_profiles()}
    if not payload.enabled_profiles or not set(payload.enabled_profiles) <= valid_ids:
        raise HTTPException(400, "Choose one or more valid CV profiles.")
    boards = []
    for board in payload.boards:
        provider = board.get("provider", "").lower().strip()
        company = board.get("company", "").strip()
        if provider not in SUPPORTED_SOURCES:
            raise HTTPException(400, "Unsupported job source.")
        if provider in ATS_SLUG_SOURCES:
            if not company:
                continue
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", company):
                raise HTTPException(400, "Board IDs can contain letters, numbers, dots, underscores, and hyphens.")
        if provider in PUBLIC_URL_SOURCES:
            parsed = urlsplit(company)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise HTTPException(400, "Enter a public HTTPS careers or job URL.")
            if parsed.hostname.lower() in {"localhost", "127.0.0.1", "::1"} or parsed.hostname.lower().endswith((".local", ".internal")):
                raise HTTPException(400, "Enter a public careers URL, not a local address.")
        if provider in PUBLIC_FEEDS:
            company = ""
        boards.append({"provider": provider, "company": company})
    put_setting("enabled_profiles", payload.enabled_profiles)
    put_setting("boards", boards)
    put_setting("minimum_score", payload.minimum_score)
    return {"saved": True, "board_count": len(boards)}
