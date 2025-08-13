import json
import re
import requests
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys,os,io
project_root = str(Path(__file__).parent.parent.parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.config import Settings as cfg
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
MAPPING_FILE = Path(__file__).parent / ".message_ticket_mappings.json"

# ----------------------------------------------------------
# Cache helpers
# ----------------------------------------------------------
def load_mappings():
    return json.loads(MAPPING_FILE.read_text()) if MAPPING_FILE.exists() else {}

def save_mappings(data):
    MAPPING_FILE.write_text(json.dumps(data, indent=2))

def clear_old():
    if not MAPPING_FILE.exists():
        return
    mappings = load_mappings()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    fresh = {
        k: v for k, v in mappings.items()
        if datetime.fromisoformat(v.get("checked_at", v.get("acknowledged_at"))).replace(tzinfo=timezone.utc) > cutoff
    }
    save_mappings(fresh)
    print(f"🧹 Cleared old, kept {len(fresh)} recent")

# ----------------------------------------------------------
# Slack helpers
# ----------------------------------------------------------
def slack_get(url, **params):
    return requests.get(
        url,
        headers={"Authorization": f"Bearer {cfg.SLACK_BOT_TOKEN}"},
        params=params
    ).json()

def slack_post(url, **json_data):
    return requests.post(
        url,
        headers={"Authorization": f"Bearer {cfg.SLACK_BOT_TOKEN}",
                 "Content-Type": "application/json"},
        json=json_data
    ).json()

def get_recent_messages():
    return slack_get(cfg.SLACK_CONVERSATIONS_HISTORY,
                     channel=cfg.SLACK_CHANNEL_ID, limit=100).get("messages", [])

def get_reactions(ts):
    return slack_get(cfg.SLACK_REACTIONS_GET,
                     channel=cfg.SLACK_CHANNEL_ID, timestamp=ts).get("message", {}).get("reactions", [])

def get_user_info(uid):
    return slack_get(cfg.SLACK_USERS_INFO, user=uid).get("user", {})

def get_thread_replies(ts):
    return slack_get(cfg.SLACK_CONVERSATIONS_REPLIES,
                     channel=cfg.SLACK_CHANNEL_ID, ts=ts).get("messages", [])

def post_thread_reply(ts, text):
    slack_post(cfg.SLACK_CHAT_POST_MESSAGE,
               channel=cfg.SLACK_CHANNEL_ID, thread_ts=ts, text=text)

# ----------------------------------------------------------
# JIRA helpers
# ----------------------------------------------------------
def jira_headers():
    return {
        "Authorization": f"Basic {cfg.JIRA_EMAIL}:{cfg.JIRA_API_TOKEN}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

def assign_ticket(ticket_key, email):
    aid = requests.get(cfg.JIRA_USER_SEARCH,
                       headers=jira_headers(),
                       params={"query": email}).json()
    if not aid:
        return False
    resp = requests.put(f"{cfg.JIRA_ISSUE_BASE}/{ticket_key}/assignee",
                        headers=jira_headers(), json={"accountId": aid[0]["accountId"]})
    return resp.status_code == 204

def transition_in_progress(ticket_key):
    url = cfg.JIRA_TRANSITION_BASE.format(ticket_key)
    trans = requests.get(url, headers=jira_headers()).json().get("transitions", [])
    tid = next((t["id"] for t in trans if t["name"].lower() == "in progress"), None)
    if not tid:
        return False
    resp = requests.post(url, headers=jira_headers(), json={"transition": {"id": tid}})
    return resp.status_code == 204

# ----------------------------------------------------------
# Main loop
# ----------------------------------------------------------
def check_acknowledgments():
    clear_old()
    mappings = load_mappings()
    messages = get_recent_messages()

    jira_msgs = skipped = checked = new_ack = 0
    for msg in messages:
        ts = msg.get("ts")
        text = msg.get("text", "")
        ticket = re.search(r"\b([A-Z]+-\d+)\b", text)
        if not ticket or "jira" not in text.lower():
            continue
        ticket_key = ticket.group(1)
        jira_msgs += 1

        if mappings.get(ts, {}).get("processed"):
            skipped += 1
            continue

        # skip if already acknowledged in thread
        for reply in get_thread_replies(ts):
            if "under review and acknowledged" in reply.get("text", "").lower():
                mappings[ts] = {"processed": True, "acknowledged_by": "bot"}
                skipped += 1
                break
        else:
            checked += 1
            for reaction in get_reactions(ts):
                if reaction["name"] in ("thumbsup", "+1", "thumbs_up"):
                    uid = reaction["users"][0]
                    email = get_user_info(uid).get("profile", {}).get("email")
                    assign_ticket(ticket_key, email)
                    transition_in_progress(ticket_key)
                    post_thread_reply(ts, f"Under review and acknowledged by <@{uid}> ✅")
                    mappings[ts] = {"processed": True, "acknowledged_by": uid}
                    new_ack += 1
                    break
            else:
                mappings.setdefault(ts, {"processed": False, "checked_at": datetime.now(timezone.utc).isoformat()})

    save_mappings(mappings)
    print(
        f"📊 {jira_msgs} ticket messages |"
        f" {skipped} skipped |"
        f" {checked} checked |"
        f" {new_ack} new 👍"
    )

if __name__ == "__main__":
    missing_vars = []
    required_vars = {
        'JIRA_URL': cfg.JIRA_URL,
        'JIRA_EMAIL': cfg.JIRA_EMAIL,
        'JIRA_API_TOKEN': cfg.JIRA_API_TOKEN,
        'SLACK_BOT_TOKEN': cfg.SLACK_BOT_TOKEN,
        'SLACK_CHANNEL_ID': cfg.SLACK_CHANNEL_ID
    }
    
    for var_name, var_value in required_vars.items():
        if not var_value:
            missing_vars.append(var_name)
    
    if missing_vars:
        print("❌ Missing environment variables:")
        for var in missing_vars:
            print(f"  - {var}")
        exit(1)
        
    check_acknowledgments()