import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROFILE_FILE = Path(os.getenv("PROFILE_FILE", PROJECT_ROOT.parent / "PROFILE_CV_POC" / "public" / "data" / "data_context.json"))


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()
