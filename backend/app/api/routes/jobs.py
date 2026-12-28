from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.storage import list_jobs, review_match

router = APIRouter(tags=["job results"])


class ReviewInput(BaseModel):
    status: str


@router.get("/api/jobs")
def get_jobs(profile_id: str = "", status: str = ""):
    return list_jobs(profile_id, status)


@router.patch("/api/jobs/{job_id}/review")
def set_review(job_id: str, payload: ReviewInput, profile_id: str):
    if payload.status not in {"new", "shortlisted", "dismissed", "emailed", "applied"}:
        raise HTTPException(400, "Unsupported review status.")
    if not review_match(job_id, profile_id, payload.status):
        raise HTTPException(404, "Job/profile match not found")
    return {"saved": True}
