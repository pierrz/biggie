"""
Invented events, shaped like the ones of the GitHub events feed.

The underscores in the names are deliberate: GitHub allows none in an account name, so these are nobody's.
"""

from typing import Dict

OWNER = "invented_owner"
REPO_NAME = f"{OWNER}/invented_repo"


def raw_event(
    event_id: str,
    event_type: str = "PullRequestEvent",
    actor_id=999000000101,
    with_org: bool = False,
) -> Dict:
    """
    One event, with its keys in the order the feed sends them
    (the Spark schema of the load job is applied to the columns by position).
    """
    event = {
        "id": event_id,
        "type": event_type,
        "actor": {
            "id": actor_id,
            "login": OWNER,
            "display_login": OWNER,
            "gravatar_id": "",
            "url": f"https://api.github.com/users/{OWNER}",
            "avatar_url": "https://avatars.githubusercontent.com/u/999000000101?",
        },
        "repo": {
            "id": 999000000202,
            "name": REPO_NAME,
            "url": f"https://api.github.com/repos/{REPO_NAME}",
        },
        "payload": {"action": "opened", "number": 1},
        "public": True,
        "created_at": "2026-01-02T03:04:05Z",
    }
    if with_org:  # only events of an organisation have this key
        event["org"] = {"id": 999000000303, "login": "invented_org"}
    return event
