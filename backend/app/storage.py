"""MongoDB repository. API and service layers use these document operations."""
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pymongo import ASCENDING, DESCENDING, MongoClient

from app.config import env, PROFILE_FILE

_client: MongoClient | None = None
_database = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def database():
    global _client, _database
    if _database is None:
        uri = env("MONGODB_URI")
        if not uri:
            raise RuntimeError("Set MONGODB_URI in the server environment.")
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000, maxPoolSize=30)
        _database = _client.get_default_database()
    return _database


def close_client() -> None:
    global _client, _database
    if _client is not None:
        _client.close()
    _client = None
    _database = None


def read_profiles() -> list[dict[str, Any]]:
    try:
        data = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    tools_by_id = {t["id"]: t.get("name", t["id"]) for t in data.get("tools", []) if isinstance(t, dict) and t.get("id")}
    if "data_version" not in data:
        return data.get("profiles", [])
    profiles = []
    for item in data.get("profiles", []):
        if not isinstance(item, dict) or not item.get("id"):
            continue
        label, summary = item.get("label", {}), item.get("summary", {})
        profiles.append({
            "id": item["id"],
            "label": label.get("en", item["id"]) if isinstance(label, dict) else str(label),
            "summary": summary.get("en", "") if isinstance(summary, dict) else str(summary),
            "status": item.get("status", ""),
            "focus_tags": item.get("focus_tags", []),
            "tools": [tools_by_id.get(tool_id, tool_id) for tool_id in item.get("tool_ids", [])],
        })
    return profiles


def init_db() -> None:
    db = database()
    db.command("ping")
    db.jobs.create_index([("source", ASCENDING), ("source_id", ASCENDING)], unique=True)
    db.matches.create_index([("job_id", ASCENDING), ("profile_id", ASCENDING)], unique=True)
    db.matches.create_index([("score", DESCENDING), ("updated_at", DESCENDING)])
    db.jobs.create_index([("fetched_at", DESCENDING)])
    defaults = {
        "boards": [],
        "enabled_profiles": [p["id"] for p in read_profiles() if p.get("status") == "established"],
        "minimum_score": 55,
    }
    for key, value in defaults.items():
        db.settings.update_one({"_id": key}, {"$setOnInsert": {"value": value}}, upsert=True)
    db.runs.update_many({"status": {"$in": ["queued", "fetching", "running", "stopping"]}},
        {"$set": {"status": "failed", "message": "App restarted during this run. Start a new manual run.", "finished_at": now()}})


def get_setting(key: str, default: Any = None) -> Any:
    doc = database().settings.find_one({"_id": key})
    return doc.get("value", default) if doc else default


def put_setting(key: str, value: Any) -> None:
    database().settings.update_one({"_id": key}, {"$set": {"value": value}}, upsert=True)


def create_run() -> str:
    run_id = uuid4().hex
    database().runs.insert_one({"_id": run_id, "status": "queued", "processed": 0, "total": 0,
        "found": 0, "message": "Run queued.", "started_at": now(), "finished_at": None})
    return run_id


def get_run(run_id: str) -> dict[str, Any] | None:
    doc = database().runs.find_one({"_id": run_id})
    if not doc:
        return None
    doc["id"] = doc.pop("_id")
    return doc


def latest_run() -> dict[str, Any] | None:
    doc = database().runs.find_one(sort=[("started_at", DESCENDING)])
    if not doc:
        return None
    doc["id"] = doc.pop("_id")
    return doc


def update_run(run_id: str, **fields: Any) -> None:
    if fields:
        database().runs.update_one({"_id": run_id}, {"$set": fields})


def request_stop(run_id: str) -> bool:
    result = database().runs.update_one({"_id": run_id, "status": {"$in": ["queued", "fetching", "running"]}},
        {"$set": {"status": "stopping"}})
    return result.matched_count > 0 or database().runs.find_one({"_id": run_id}) is not None


def upsert_job(source: str, item: dict[str, str]) -> tuple[str, bool]:
    job_id = uuid4().hex
    update = {**item, "source": source, "fetched_at": now(), "raw_json": json.dumps(item)}
    result = database().jobs.update_one({"source": source, "source_id": item["source_id"]},
        {"$set": update, "$setOnInsert": {"_id": job_id}}, upsert=True)
    if result.upserted_id:
        return str(result.upserted_id), True
    existing = database().jobs.find_one({"source": source, "source_id": item["source_id"]}, {"_id": 1})
    return str(existing["_id"]), False


def cleanup_expired_jobs() -> int:
    """Remove expired source listings and their profile matches."""
    db = database()
    expired = list(db.jobs.find({"expires_at": {"$gt": "", "$lte": now()}}, {"_id": 1}))
    ids = [str(job["_id"]) for job in expired]
    if not ids:
        return 0
    db.matches.delete_many({"job_id": {"$in": ids}})
    db.jobs.delete_many({"_id": {"$in": ids}})
    return len(ids)


def save_match(job_id: str, profile_id: str, score: int, reasons: list[str]) -> None:
    database().matches.update_one({"job_id": job_id, "profile_id": profile_id},
        {"$set": {"score": score, "reasons": reasons, "updated_at": now()},
         "$setOnInsert": {"_id": f"{job_id}:{profile_id}", "status": "new", "email_subject": "", "email_body": ""}}, upsert=True)


def increment_run(run_id: str, new_job: bool) -> None:
    database().runs.update_one({"_id": run_id}, {"$inc": {"processed": 1, "found": int(new_job)}})


def list_jobs(profile_id: str = "", status: str = "") -> list[dict[str, Any]]:
    cleanup_expired_jobs()
    query: dict[str, Any] = {}
    if profile_id:
        query["profile_id"] = profile_id
    if status:
        query["status"] = status
    matches = list(database().matches.find(query).sort([("score", DESCENDING), ("updated_at", DESCENDING)]).limit(2000))
    job_ids = [match["job_id"] for match in matches]
    jobs = {str(job["_id"]): job for job in database().jobs.find({"_id": {"$in": job_ids}})} if job_ids else {}
    output = []
    for match in matches:
        job = jobs.get(match["job_id"])
        if not job:
            continue
        output.append({**job, "id": str(job["_id"]), "_id": str(job["_id"]),
            "profile_id": match["profile_id"], "score": match["score"],
            "reasons": match.get("reasons", []), "review_status": match.get("status", "new"),
            "email_subject": match.get("email_subject", ""), "email_body": match.get("email_body", ""),
            "match_updated_at": match.get("updated_at", "")})
    return output


def get_job(job_id: str) -> dict[str, Any] | None:
    doc = database().jobs.find_one({"_id": job_id})
    if doc:
        doc["id"] = str(doc.pop("_id"))
    return doc


def review_match(job_id: str, profile_id: str, status: str) -> bool:
    result = database().matches.update_one({"job_id": job_id, "profile_id": profile_id},
        {"$set": {"status": status, "updated_at": now()}})
    return result.matched_count > 0


def save_draft(job_id: str, profile_id: str, subject: str, body: str) -> None:
    database().matches.update_one({"job_id": job_id, "profile_id": profile_id},
        {"$set": {"email_subject": subject, "email_body": body, "updated_at": now()}})


def save_secret(key: str, value: str) -> None:
    database().secrets.update_one({"_id": key}, {"$set": {"value": value}}, upsert=True)


def load_secret(key: str) -> str | None:
    doc = database().secrets.find_one({"_id": key})
    return doc.get("value") if doc else None


def delete_secret(key: str) -> None:
    database().secrets.delete_one({"_id": key})


def mark_emailed(job_id: str, profile_id: str) -> None:
    review_match(job_id, profile_id, "emailed")
