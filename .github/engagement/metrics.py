"""Read GitHub's rolling traffic reports and retain one row per completed UTC day."""
import argparse
import json
import os
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from render import publish

HERE = Path(__file__).resolve().parent
OWNER = "Bidhan-ghimire"
DAY = timedelta(days=1)


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a non-negative integer")
    return value


def read_usage(path, projects):
    """Accept aggregate counts only. Never copy a raw API response into the data branch."""
    report = json.loads(path.read_text(encoding="utf-8"))
    counts = {name: count(report["projects"][name]) for name in projects}
    if set(report["projects"]) != set(projects):
        raise ValueError("Research use and traffic cover different projects")
    distinct = count(report["distinct"])
    if not max(counts.values()) <= distinct <= sum(counts.values()):
        raise ValueError("Inconsistent number of distinct participants")
    return {"date_utc": date.fromisoformat(report["date_utc"]).isoformat(),
            "distinct": distinct, "projects": counts}


def api(endpoint):
    # Run only on the profile default branch. No project code is checked out.
    proc = subprocess.run(["gh", "api", endpoint], capture_output=True,
                          timeout=35, check=True)
    return json.loads(proc.stdout)


def check_config(projects):
    if not projects:
        raise ValueError("No repositories selected")
    for name, info in projects.items():
        if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}", name)
                or not re.fullmatch(r"[a-zA-Z0-9 +.&()-]{1,26}", info["title"])):
            raise ValueError("Check the repository name and short display title")
        date.fromisoformat(info["created"])
        count(info["id"])


def saved_projects(state, today):
    if state["format"] != 1:
        raise ValueError("Unexpected traffic history format")
    for item in state["projects"].values():
        for key, values in item["days"].items():
            if date.fromisoformat(key) >= today or len(values) != 2:
                raise ValueError("Invalid saved date or row")
            for value in values:
                count(value)
        for field in ("cloners", "visitors", "stars", "forks"):
            count(item[field])
        date.fromisoformat(item["reported"])
    return state["projects"]


def read_report(report, key, today):
    total, uniques = count(report["count"]), count(report["uniques"])
    rows = {}
    for row in report[key]:
        day = datetime.strptime(row["timestamp"], "%Y-%m-%dT00:00:00Z").date()
        if day in rows or day > today or day < today - 14 * DAY:
            raise ValueError("Unexpected or duplicate report date")
        rows[day] = count(row["count"])
    if sum(rows.values()) != total or uniques > total:
        raise ValueError("Traffic totals do not match")
    if not rows:
        # Zero events in a rolling 14-day window cover at least 13 whole days.
        rows = {today - i * DAY: 0 for i in range(1, 14)}
    if max(rows) < today - DAY:
        raise ValueError("Stale report")
    return rows, uniques


def update_project(name, info, previous, today, fetch=api):
    path = f"repos/{OWNER}/{name}"
    repo = fetch(path)
    if (repo["visibility"] != "public" or repo["private"] is not False
            or repo["full_name"] != f"{OWNER}/{name}" or repo["id"] != info["id"]
            or repo["created_at"][:10] != info["created"]):
        raise ValueError("The configured public repository has changed")
    clones, cloners = read_report(fetch(path + "/traffic/clones?per=day"), "clones", today)
    views, visitors = read_report(fetch(path + "/traffic/views?per=day"), "views", today)
    if clones.keys() != views.keys():
        raise ValueError("The two GitHub traffic windows disagree")
    days = dict(previous.get("days", {}))
    # Replace overlaps so repeated runs and retrospective corrections are safe.
    for day in sorted(clones):
        if day < today and day.isoformat() >= info["created"]:
            days[day.isoformat()] = [clones[day], views[day]]
    return dict(days=dict(sorted(days.items())), cloners=cloners, visitors=visitors,
                reported=max(clones).isoformat(), stars=count(repo["stargazers_count"]),
                forks=count(repo["forks_count"]))


def refresh(projects, previous, today, fetch=api):
    results, failed = {}, []
    for name, info in projects.items():
        try:
            results[name] = update_project(name, info, previous.get(name, {}), today, fetch)
        except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
            # Never print a token, response body, or private repository metadata.
            print(f"::warning::Check traffic access or reports for {name} ({type(error).__name__}).")
            failed.append(name)
            if name in previous:
                results[name] = previous[name]
    if len(failed) == len(projects):
        raise SystemExit("No traffic reports were verified. Keeping the previous publication.")
    return results, failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, default=HERE / "baseline.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--refresh", action="store_true", help="Uses gh and GH_TOKEN")
    parser.add_argument("--reports", type=Path, help="Aggregate counts from reuse.py")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Offline preview date in UTC")
    args = parser.parse_args()
    today = datetime.now(timezone.utc).date()
    if args.refresh and (args.as_of or not os.environ.get("GH_TOKEN")):
        parser.error("Live refresh requires GH_TOKEN and the current UTC date")
    projects = json.loads((HERE / "projects.json").read_text(encoding="utf-8"))
    check_config(projects)
    if args.refresh and not args.reports:
        parser.error("Live refresh requires the profile reaction counts in --reports")
    usage = read_usage(args.reports, projects) if args.reports else None
    previous = saved_projects(json.loads(args.previous.read_text(encoding="utf-8")),
                              args.as_of or today)
    if args.refresh:
        data, failed = refresh(projects, previous, today)
    else:
        data, failed = {n: previous[n] for n in projects if n in previous}, []
    if not args.refresh and not args.as_of:
        today = max(date.fromisoformat(d) for p in data.values() for d in p["days"]) + DAY
    publish(args.out, projects, data, today, OWNER, failed, usage=usage)
    if args.refresh and os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print(f"failures={len(failed)}", file=out)


if __name__ == "__main__":
    main()
