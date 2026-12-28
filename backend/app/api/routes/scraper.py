from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.run_service import RunCoordinator
from app.storage import create_run, latest_run, now, request_stop, update_run

router = APIRouter(tags=["scraper runs"])
run_coordinator = RunCoordinator()


class RunInput(BaseModel):
    max_pairs: int = Field(default=100, ge=1, le=2000)


@router.post("/api/runs", status_code=202)
async def start_run(payload: RunInput):
    run_id = create_run()
    try:
        run_coordinator.start(run_id, payload.max_pairs)
    except RuntimeError as exc:
        update_run(run_id, status="failed", message=str(exc), finished_at=now())
        raise HTTPException(409, str(exc)) from exc
    return {"id": run_id}


@router.get("/api/runs/latest")
def get_latest_run():
    return latest_run()


@router.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str):
    if not request_stop(run_id):
        raise HTTPException(404, "Run not found")
    return {"ok": True}
