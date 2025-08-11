# app/services/curated_rss_services/runner.py
from pathlib import Path
import subprocess
import os
import sys
from dotenv import load_dotenv
env_file = Path(__file__).parent.parent.parent.parent / '.env'
load_dotenv(env_file)

SERVICES_DIR = Path(__file__).parent

FEEDS = {
    "bleeping":   "filter_rss_bleeping.py",
    "cisa":       "filter_rss_cisa.py",
    "hackernews": "filter_rss_hackernews.py",
    "krebs":      "filter_rss_krebs.py",
    "darkreading":"filter_rss_darkreading.py",
    "check_acknowledgments":"check_acknowledgments.py",
}

def run_feed(name: str):
    if name not in FEEDS:
        raise ValueError(f"Unknown feed: {name}")
    script = SERVICES_DIR / FEEDS[name]
    subprocess.run([sys.executable, str(script)], cwd=SERVICES_DIR, env=os.environ.copy())

def run_cli():
    items = list(FEEDS.items())           # [(key, filename), …]
    print("Choose a feed to run:")
    for idx, (key, _) in enumerate(items, start=1):
        print(f"  {idx}) {key}")
    print(f"  {len(items)+1}) all")

    try:
        choice = int(input("Enter number: ").strip())
    except ValueError:
        print("Please enter a valid number.")
        return

    if 1 <= choice <= len(items):
        run_feed(items[choice-1][0])
    elif choice == len(items)+1:
        for key, _ in items:
            print(f"\n>>> Running {key} …")
            run_feed(key)
    else:
        print("Number out of range.")