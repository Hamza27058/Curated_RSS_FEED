#!/usr/bin/env python3
import json
import re
import requests
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys,os,io
import feedparser
import base64
from xml.etree.ElementTree import Element, SubElement, tostring

# Load configuration from config.py
project_root = str(Path(__file__).parent.parent.parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.config import settings
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
# Constants
SOURCE_FEED = settings.RSS_FEEDS.get("cisa", "https://www.cisa.gov/cybersecurity-advisories/all.xml")
CACHE_FILE = Path(__file__).parent / ".seen_entries_cisa.json"

# Keyword lists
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
    print(f"🌐 Fetching RSS feed from: {SOURCE_FEED}")
    return feedparser.parse(SOURCE_FEED)

def matches_keywords(entry):
    combined = (str(getattr(entry, 'title', '')) + " " + str(getattr(entry, 'description', ''))).lower()
    return (
        (any(p.lower() in combined for p in PRODUCT_KEYWORDS) and
         any(t.lower() in combined for t in THREAT_KEYWORDS)) or
        any(c.lower() in combined for c in OTHER_KEYWORDS)
    )

# Slack helpers
def post_to_slack(entry, ticket_key=None):
    if not settings.SLACK_BOT_TOKEN or not settings.SLACK_CHANNEL_ID:
        print("❌ Slack configuration incomplete. Skipping notification.")
        return None
    message = f"🛡️ **CISA Advisory**\nTitle: {getattr(entry, 'title', '')}\n{entry.link}"
    if ticket_key:
        message += f"\nJIRA Ticket: {settings.JIRA_URL}/browse/{ticket_key}"
    response = requests.post(
        settings.SLACK_CHAT_POST_MESSAGE,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}", "Content-Type": "application/json"},
        json={"channel": settings.SLACK_CHANNEL_ID, "text": message}
    )
    if response.json().get("ok"):
        print(f"✅ Posted to Slack: {entry.title[:50]}...")
        return response.json().get("ts")
    else:
        print(f"❌ Failed to post to Slack: {response.json().get('error', 'Unknown error')}")
        return None

def get_reactions(ts):
    resp = requests.get(
        settings.SLACK_REACTIONS_GET,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}"},
        params={"channel": settings.SLACK_CHANNEL_ID, "timestamp": ts}
    )
    return resp.json().get("message", {}).get("reactions", [])

def get_user_info(user_id):
    resp = requests.get(
        settings.SLACK_USERS_INFO,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}"},
        params={"user": user_id}
    )
    return resp.json().get("user", {})

def post_thread_reply(ts, text):
    response = requests.post(
        settings.SLACK_CHAT_POST_MESSAGE,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}", "Content-Type": "application/json"},
        json={"channel": settings.SLACK_CHANNEL_ID, "thread_ts": ts, "text": text}
    )
    if not response.json().get("ok"):
        print(f"❌ Failed to post thread reply: {response.json().get('error', 'Unknown error')}")

# JIRA helpers
def strip_html_tags(text):
    return re.sub(r'<[^>]+>', '', text or '')

def get_jira_account_id(email):
    headers = {
        "Authorization": f"Basic {base64.b64encode(f'{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}'.encode()).decode()}",
        "Accept": "application/json"
    }
    resp = requests.get(settings.JIRA_USER_SEARCH, headers=headers, params={"query": email})
    users = resp.json()
    if users and isinstance(users, list):
        return users[0].get("accountId")
    return None

def assign_jira_ticket(ticket_key, slack_email, slack_username):
    account_id = get_jira_account_id(slack_email) if slack_email else None
    if not account_id:
        print(f"❌ Could not find JIRA accountId for {slack_email or slack_username}")
        return
    headers = {
        "Authorization": f"Basic {base64.b64encode(f'{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}'.encode()).decode()}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    data = {"accountId": account_id}
    resp = requests.put(f"{settings.JIRA_ISSUE_BASE}/{ticket_key}/assignee", headers=headers, json=data)
    if resp.status_code == 204:
        print(f"✅ Assigned JIRA ticket {ticket_key} to accountId {account_id}")
    else:
        print(f"❌ Failed to assign JIRA ticket: {resp.text}")

def set_triage_started_field(ticket_key):
    field_id = "customfield_10684"
    now_iso = datetime.now(timezone.utc).isoformat()
    headers = {
        "Authorization": f"Basic {base64.b64encode(f'{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}'.encode()).decode()}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    data = {"fields": {field_id: now_iso}}
    resp = requests.put(f"{settings.JIRA_ISSUE_BASE}/{ticket_key}", headers=headers, json=data)
    print(f"[DEBUG] Set triage started field: {resp.status_code} {resp.text}")

def transition_jira_ticket_in_progress(ticket_key):
    url = settings.JIRA_TRANSITION_BASE.format(ticket_key)
    headers = {
        "Authorization": f"Basic {base64.b64encode(f'{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}'.encode()).decode()}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    resp = requests.get(url, headers=headers)
    transitions = resp.json().get("transitions", [])
    in_progress_id = None
    for t in transitions:
        if t["name"].lower() == "in progress":
            in_progress_id = t["id"]
            break
    if not in_progress_id:
        print("❌ Could not find 'In Progress' transition for this ticket.")
        return
    data = {"transition": {"id": in_progress_id}}
    resp = requests.post(url, headers=headers, json=data)
    if resp.status_code == 204:
        print(f"✅ Transitioned JIRA ticket {ticket_key} to 'In Progress'")
    else:
        print(f"❌ Failed to transition JIRA ticket: {resp.text}")

def monitor_for_thumbs_up(ts, ticket_key):
    print("👍 Polling for thumbs up reactions on alert message (timeout: 1 minute)...")
    acknowledged = False
    start_time = time.time()
    timeout = 60  # 1 minute
    while not acknowledged and (time.time() - start_time) < timeout:
        reactions = get_reactions(ts)
        for reaction in reactions:
            if reaction["name"] in ("thumbsup", "+1", "thumbs_up"):
                users = reaction.get("users", [])
                if users:
                    first_user = users[0]
                    user_info = get_user_info(first_user)
                    slack_username = user_info.get("name", "unknown user")
                    slack_email = user_info.get("profile", {}).get("email", None)
                    print(f"👍 Thumbs up detected from {slack_username} ({slack_email})! Posting acknowledgment...")
                    post_thread_reply(ts, f"Under review and acknowledged by <@{first_user}> ✅")
                    assign_jira_ticket(ticket_key, slack_email, slack_username)
                    set_triage_started_field(ticket_key)
                    transition_jira_ticket_in_progress(ticket_key)
                    acknowledged = True
                    return {"acknowledged_by": first_user, "acknowledged_at": datetime.now(timezone.utc).isoformat()}
        time.sleep(5)
    if not acknowledged:
        print("⏰ Timeout reached - no thumbs up detected within 1 minute")
    return {"acknowledged_by": None, "checked_at": datetime.now(timezone.utc).isoformat()}

# JIRA ticket creation
def create_jira_ticket(entry):
    if not all([settings.JIRA_URL, settings.JIRA_EMAIL, settings.JIRA_API_TOKEN, settings.JIRA_EPIC_KEY, settings.JIRA_PROJECT_KEY]):
        print("❌ JIRA configuration incomplete. Skipping ticket creation.")
        return None
    title = entry.title.strip()[:255]
    clean_description = strip_html_tags(getattr(entry, 'description', ''))
    if len(clean_description) > 500:
        clean_description = clean_description[:497] + "..."
    description = {
        "version": 1,
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": clean_description}]},
            {"type": "paragraph", "content": [{"type": "text", "text": f"Source: CISA Advisories RSS Feed"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": f"Link: {entry.link}"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": f"Published: {getattr(entry, 'published', '')}"}]},
            {"type": "paragraph", "content": [
                {"type": "text", "text": f"Created: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}"}]
            }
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
    headers = {
        "Authorization": f"Basic {base64.b64encode(f'{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}'.encode()).decode()}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    try:
        response = requests.post(settings.JIRA_ISSUE_BASE, headers=headers, json=payload)
        if response.status_code == 201:
            issue_key = response.json().get("key")
            print(f"✅ Created JIRA ticket: {issue_key}")
            return issue_key
        else:
            print(f"❌ Failed to create JIRA ticket: {response.status_code} {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error creating JIRA ticket: {str(e)}")
        return None

# Main logic
def main():
    clear_old_cache()
    cache = load_cache()
    feed = fetch_rss_feed()

    # Setup XML output
    output_dir = Path(__file__).parent / "feeds"
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / "cisa-products.xml"
    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = "Filtered - CISA Advisories"
    SubElement(channel, "link").text = SOURCE_FEED
    SubElement(channel, "description").text = "Filtered CISA advisories for relevant security threats"

    matched = new = 0
    for entry in feed.entries:
        if "/ics" in entry.link:
            continue
        if not matches_keywords(entry):
            continue
        matched += 1
        print(f"✅ Found matching entry: {entry.title[:50]}...")
        if entry.link in cache:
            print(f"📋 Entry already seen - skipping notification")
            continue
        new += 1
        print(f"🆕 New entry - will create ticket and send notification")
        ticket_key = create_jira_ticket(entry)
        ts = post_to_slack(entry, ticket_key)
        if ts and ticket_key:
            cache[entry.link] = monitor_for_thumbs_up(ts, ticket_key)
        else:
            cache[entry.link] = {"checked_at": datetime.now(timezone.utc).isoformat()}

        item = SubElement(channel, "item")
        SubElement(item, "title").text = str(getattr(entry, 'title', ''))
        SubElement(item, "link").text = str(getattr(entry, 'link', ''))
        SubElement(item, "description").text = str(getattr(entry, 'description', ''))
        SubElement(item, "pubDate").text = str(getattr(entry, 'published', ''))

    save_cache(cache)
    with open(output_path, "wb") as f:
        f.write(tostring(rss, encoding="utf-8"))
    print(f"📊 Summary: {matched} matched entries | {new} new entries processed")

if __name__ == "__main__":
    missing_vars = []
    required_vars = {
        'JIRA_URL': settings.JIRA_URL,
        'JIRA_EMAIL': settings.JIRA_EMAIL,
        'JIRA_API_TOKEN': settings.JIRA_API_TOKEN,
        'SLACK_BOT_TOKEN': settings.SLACK_BOT_TOKEN,
        'SLACK_CHANNEL_ID': settings.SLACK_CHANNEL_ID
    }
    for var_name, var_value in required_vars.items():
        if not var_value:
            missing_vars.append(var_name)
    if missing_vars:
        print("❌ Missing environment variables:")
        for var in missing_vars:
            print(f"  - {var}")
        sys.exit(1)
    main()
