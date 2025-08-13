from fastapi import APIRouter, HTTPException
from pathlib import Path
import subprocess
import os
import sys
from dotenv import load_dotenv

env_file = load_dotenv(Path(__file__).parent.parent.parent / ".env")

router = APIRouter(tags=["feeds"])

SERVICES_DIR = Path(__file__).parent.parent.parent / "services" / "curated_rss_services"

FEEDS = {
    "bleeping":   "filter_rss_bleeping.py",
    "cisa":       "filter_rss_cisa.py",
    "hackernews": "filter_rss_hackernews.py",
    "krebs":      "filter_rss_krebs.py",
    "darkreading":"filter_rss_darkreading.py",
    "check_acknowledgments":"check_acknowledgments.py",
}

def _run(script_name: str) -> str:
    path = SERVICES_DIR / script_name
    if not path.exists():
        raise HTTPException(404, f"Script not found: {script_name}")

    result = subprocess.run(
        [sys.executable, str(path)],
        cwd=SERVICES_DIR,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        encoding="utf-8",          # <-- force UTF-8 decode
        errors="strict"            # optional: fail fast on decode error
    )
    if result.returncode != 0:
        raise HTTPException(500, result.stderr or "Unknown error")
    return result.stdout


@router.get("/")
def list_feeds():
    return {"feeds": list(FEEDS.keys())}


@router.post("/{name}")
def run_single(name: str):
    if name not in FEEDS:
        raise HTTPException(404, "Unknown feed")
    return {"feed": name, "output": _run(FEEDS[name])}


@router.post("/_all")
def run_all():
    results = {}
    for name, script in FEEDS.items():
        results[name] = _run(script)
    return {"all": results}