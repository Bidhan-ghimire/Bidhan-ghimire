"""Count current thumbs-up reactions without storing participant identities."""
import json
from datetime import datetime, timezone

from metrics import HERE, OWNER, api, check_config

OWNER_ID = 61349582


def participants(comment_id, fetch):
    # Filter locally so the URL never interprets the plus in "+1" as a space.
    path = f"repos/{OWNER}/{OWNER}/issues/comments/{comment_id}/reactions"
    accounts = set()
    page = 1
    while True:
        rows = fetch(f"{path}?per_page=100&page={page}")
        if not isinstance(rows, list):
            raise ValueError("Expected a list of reactions")
        for row in rows:
            if row["content"] != "+1":
                continue
            user = row.get("user") or {}
            uid, login = user.get("id"), (user.get("login") or "").casefold()
            if (user.get("type") == "User" and type(uid) is int and uid > 0
                    and uid != OWNER_ID and login and login != OWNER.casefold()
                    and not login.endswith("[bot]")):
                accounts.add(uid)
        if len(rows) < 100:
            return accounts
        page += 1


def collect(projects, today, fetch=api):
    comments = [p["comment_id"] for p in projects.values()]
    if (len(set(comments)) != len(projects)
            or any(type(c) is not int or c <= 0 for c in comments)):
        raise ValueError("Each project needs a distinct issue comment")
    distinct, counts = set(), {}
    for name, info in projects.items():
        ids = participants(info["comment_id"], fetch)
        counts[name] = len(ids)
        distinct.update(ids)
    return {"date_utc": today.isoformat(), "distinct": len(distinct), "projects": counts}


if __name__ == "__main__":
    config = json.loads((HERE / "projects.json").read_text(encoding="utf-8"))
    check_config(config)
    print(json.dumps(collect(config, datetime.now(timezone.utc).date()), sort_keys=True))
