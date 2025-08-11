from pathlib import Path
from dotenv import load_dotenv
import os
import requests
load_dotenv(Path(__file__).parent.parent.parent / ".env")

class Settings:

 SLACK_BOT_TOKEN   = os.getenv("SLACK_BOT_TOKEN")
 SLACK_CHANNEL_ID  = os.getenv("SLACK_CHANNEL_ID")
 SLACK_API_BASE    = os.getenv("SLACK_API_BASE", "https://slack.com/api")

# --------- JIRA ----------
 JIRA_URL         = os.getenv("JIRA_URL")
 JIRA_EMAIL       = os.getenv("JIRA_EMAIL")
 JIRA_API_TOKEN   = os.getenv("JIRA_API_TOKEN")
 JIRA_EPIC_KEY    = os.getenv("JIRA_EPIC_KEY")
 JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY")
 JIRA_API_BASE    = os.getenv("JIRA_API_BASE", f"{JIRA_URL}/rest/api/3")

# --------- RSS ----------
 RSS_FEEDS = {
    "bleeping":   os.getenv("RSS_BLEEPING"),
    "cisa":       os.getenv("RSS_CISA"),
    "hackernews": os.getenv("RSS_HACKERNEWS"),
    "krebs":      os.getenv("RSS_KREBS"),
    "darkreading":os.getenv("RSS_DARKREADING"),
 }

# --------- Derived endpoints ----------
 SLACK_CONVERSATIONS_HISTORY = f"{SLACK_API_BASE}/conversations.history"
 SLACK_REACTIONS_GET         = f"{SLACK_API_BASE}/reactions.get"
 SLACK_USERS_INFO            = f"{SLACK_API_BASE}/users.info"
 SLACK_CHAT_POST_MESSAGE     = f"{SLACK_API_BASE}/chat.postMessage"
 SLACK_CONVERSATIONS_REPLIES = f"{SLACK_API_BASE}/conversations.replies"

 JIRA_USER_SEARCH     = f"{JIRA_API_BASE}/user/search" 
 JIRA_ISSUE_BASE      = f"{JIRA_API_BASE}/issue"
 JIRA_TRANSITION_BASE = f"{JIRA_API_BASE}/issue/{{}}/transitions"

 PRODUCT_KEYWORDS = ["microsoft", "google", "apple", "aws", "github"]
 THREAT_KEYWORDS = ["vulnerability", "breach", "malware", "ransomware", "exploit", "zero-day", "cve"]
 OTHER_KEYWORDS = ["data", "security", "attack", "flaw"]

settings = Settings()

# --- helper utilities ---
def _keywords(env, default):
    raw = os.getenv(env)
    return [k.strip().lower() for k in raw.split(",") if k.strip()] if raw else default

def slack_post(url, **json_data):
    return requests.post(
        url,
        headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}",
                 "Content-Type": "application/json"},
        json=json_data
    )

def jira_post(url, **json_data):
    auth = f"{settings.JIRA_EMAIL}:{settings.JIRA_API_TOKEN}"
    return requests.post(
        url,
        headers={
            "Authorization": f"Basic {auth}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        },
        json=json_data
    )