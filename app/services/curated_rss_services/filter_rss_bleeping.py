#!/usr/bin/env python3
import json
import os
import feedparser
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys,os,io

# Load configuration from config.py
project_root = str(Path(__file__).parent.parent.parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.config import settings
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
# Constants
SOURCE_FEED = "https://www.bleepingcomputer.com/feed/"
CACHE_FILE = Path(__file__).parent / ".seen_entries_bleeping.json"

# Keywords (customize these as needed)
PRODUCT_KEYWORDS = ["microsoft", "google", "apple", "aws", "github"]
THREAT_KEYWORDS = ["vulnerability", "breach", "malware", "ransomware", "exploit", "zero-day", "cve"]
OTHER_KEYWORDS = ["data", "security", "attack", "flaw"]

# Cache helpers
def load_cache():
    return json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}

def save_cache(data):
    CACHE_FILE.write_text(json.dumps(data, indent=2))

def clear_old_cache():
    if not CACHE_FILE.exists():
        return
    cache = load_cache()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    fresh = {
        k: v for k, v in cache.items()
        if datetime.fromisoformat(v.get("checked_at", v.get("acknowledged_at"))).replace(tzinfo=timezone.utc) > cutoff
    }
    save_cache(fresh)
    print(f"🧹 Cleared old cache, kept {len(fresh)} recent entries")

# RSS helpers
def fetch_rss_feed():
    return feedparser.parse(SOURCE_FEED)

def matches_keywords(entry):
    combined = (entry.title + " " + entry.description).lower()
    return (
        any(kw.lower() in combined for kw in PRODUCT_KEYWORDS) and
        any(kw.lower() in combined for kw in THREAT_KEYWORDS) or
        any(kw.lower() in combined for kw in OTHER_KEYWORDS)
    )

# Slack helpers
def post_to_slack(entry, ticket_key=None):
    message = f"🚨 **{entry.title}**\n{entry.link}"
    if ticket_key:
        message += f"\nJIRA Ticket: {ticket_key}"
    response = requests.post(
        settings.SLACK_CHAT_POST_MESSAGE,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}", "Content-Type": "application/json"},
        json={"channel": settings.SLACK_CHANNEL_ID, "text": message}
    )
    return response.json()

# JIRA helpers
def create_jira_ticket(entry):
    title = entry.title[:255]
    description = {
        "version": 1,
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": entry.description}]}
        ]
    }
    payload = {
        "fields": {
            "project": {"key": settings.JIRA_PROJECT_KEY},
            "summary": title,
            "description": description,
            "issuetype": {"name": "Sub-task"},
            "parent": {"key": settings.JIRA_EPIC_KEY},
            "priority": {"name": "Medium"}
        }
    }
    response = requests.post(
        settings.JIRA_ISSUE_BASE,
        headers={"Authorization": f"Basic {settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}", "Content-Type": "application/json"},
        json=payload
    )
    if response.status_code == 201:
        return response.json().get("key")
    else:
        print(f"❌ Failed to create JIRA ticket: {response.text}")
        return None

# Main logic
def main():
    clear_old_cache()
    cache = load_cache()
    feed = fetch_rss_feed()

    for entry in feed.entries:
        if entry.link in cache:
            continue
        if matches_keywords(entry):
            print(f"✅ Found matching entry: {entry.title}")
            ticket_key = create_jira_ticket(entry)
            post_to_slack(entry, ticket_key)
            cache[entry.link] = {"checked_at": datetime.now(timezone.utc).isoformat()}
        else:
            print(f"🔍 No match for entry: {entry.title}")

    save_cache(cache)

if __name__ == "__main__":
    main()