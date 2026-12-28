"""Manual, bounded run coordinator and progress state transitions."""
import asyncio

from app.integrations.ats.client import fetch_board
from app.integrations.ai_client import AIProviderError
from app.config import env
from app.services.matching_service import score_job
from app.storage import (get_run, get_setting, increment_run, now, read_profiles,
    cleanup_expired_jobs, save_match, update_run, upsert_job)


class RunCoordinator:
    def __init__(self) -> None:
        self.task: asyncio.Task | None = None

    def start(self, run_id: str, max_pairs: int) -> None:
        if self.task and not self.task.done():
            raise RuntimeError("A search run is already active.")
        self.task = asyncio.create_task(self.execute(run_id, max_pairs))

    async def execute(self, run_id: str, max_pairs: int) -> None:
        cleanup_expired_jobs()
        if env("AI_PROVIDER", "openai").lower() != "ollama" and not env("OPENAI_API_KEY"):
            update_run(run_id, status="failed", message="Set OPENAI_API_KEY before starting an AI-checked search.", finished_at=now())
            return
        enabled = set(get_setting("enabled_profiles", []))
        profiles = [p for p in read_profiles() if p["id"] in enabled]
        boards = get_setting("boards", [])
        if not boards:
            update_run(run_id, status="failed", message="Enable at least one accessible public job source in Search setup.", finished_at=now())
            return
        update_run(run_id, status="fetching", message=f"Fetching {len(boards)} enabled public job source(s) live.")
        listings: list[tuple[str, dict[str, str], str | None]] = []
        source_errors: list[str] = []
        for board in boards:
            targets = profiles if board["provider"] in {"himalayas", "getonboard"} else [None]
            for target in targets:
                try:
                    jobs = await fetch_board(board, target)
                    for job in jobs:
                        source = job.pop("_source", board["provider"])
                        listings.append((source, job, target["id"] if target else None))
                except Exception as exc:
                    suffix = f" for {target['label']}" if target else (" / " + board["company"] if board.get("company") else "")
                    source_errors.append(f"{board['provider']}{suffix}: {str(exc)[:100]}")
        current = get_run(run_id)
        if not current or current["status"] == "stopping":
            update_run(run_id, status="stopped", message="Stopped by user.", finished_at=now())
            return
        grouped_pairs: dict[tuple[str, str], list[tuple[str, dict[str, str], dict[str, str]]]] = {}
        for provider, job, target_id in listings:
            for profile in profiles:
                if target_id is None or target_id == profile["id"]:
                    grouped_pairs.setdefault((provider, profile["id"]), []).append((provider, job, profile))
        pairs = [grouped_pairs[key][index] for index in range(max((len(group) for group in grouped_pairs.values()), default=0))
            for key in grouped_pairs if index < len(grouped_pairs[key])][:max_pairs]
        update_run(run_id, status="running", total=len(pairs), message="AI is checking fresh listings against enabled profiles.")
        new_jobs = 0
        successful_pairs = 0
        ai_errors: list[str] = []
        for provider, job, profile in pairs:
            current = get_run(run_id)
            if not current or current["status"] == "stopping":
                update_run(run_id, status="stopped", message="Stopped by user.", finished_at=now())
                return
            created = False
            try:
                score, reasons = await score_job(job, profile)
                job_id, created = upsert_job(provider, job)
                save_match(job_id, profile["id"], score, reasons)
                new_jobs += int(created)
                successful_pairs += 1
            except AIProviderError as exc:
                increment_run(run_id, False)
                if exc.status_code == 429:
                    guidance = "Check Ollama’s local model availability." if exc.provider == "Ollama" else "Check the OpenAI API project’s Usage, Limits, and Billing."
                    update_run(run_id, status="failed", message=f"AI scoring stopped after the first rate/quota response. {exc}. {guidance} No further scoring requests were sent.", finished_at=now())
                    return
                error = str(exc)[:220]
                if error not in ai_errors and len(ai_errors) < 3:
                    ai_errors.append(error)
            except Exception as exc:
                error = str(exc)[:150]
                if error not in ai_errors and len(ai_errors) < 3:
                    ai_errors.append(error)
            increment_run(run_id, created)
            await asyncio.sleep(0.1)
        issues = source_errors + ai_errors
        suffix = " Issues: " + "; ".join(issues) if issues else ""
        final_status = "failed" if (pairs and not successful_pairs) or (not pairs and source_errors) else "completed"
        update_run(run_id, status=final_status, message=f"Checked {len(pairs)} job/profile pairs; {new_jobs} new listings.{suffix}", finished_at=now())
