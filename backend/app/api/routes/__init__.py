from fastapi import APIRouter

from app.api.routes import email, jobs, profiles, scraper

router = APIRouter()
router.include_router(profiles.router)
router.include_router(scraper.router)
router.include_router(jobs.router)
router.include_router(email.router)


@router.get("/api/health", tags=["system"])
def health():
    return {"ok": True}
