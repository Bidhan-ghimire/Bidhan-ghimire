"""Generate GitHub-compatible SVGs and linked tables. No browser or external fonts."""
import json
from datetime import date, timedelta
from html import escape

INK, MUTED, TEAL = "#19363a", "#49646a", "#087766"
SCALE = ["#e6eeee", "#9adfc8", "#49b89a", "#13866f", "#075449"]
DAY = timedelta(days=1)


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def short(day):
    return f"{day:%b} {day.day}, {day.year}"


def period(start, end):
    if start.year != end.year:
        return f"{short(start)} – {short(end)}"
    if start.month != end.month:
        return f"{start:%b} {start.day} – {short(end)}"
    return f"{start:%b} {start.day}–{end.day}, {end.year}"


def svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">\n'
            f'<title>{escape(title)}</title>\n{body}\n</svg>\n')


def badge(label, value, detail, color, left):
    right = max(34, 9 * len(value) + 16)
    w = left + right
    return svg(w, 22, f"{label} · {value} · {detail}", f"""<clipPath id="outline"><rect width="{w}" height="22" rx="4"/></clipPath>
<g clip-path="url(#outline)">
  <rect width="{left}" height="22" fill="#334155"/>
  <rect x="{left}" width="{right}" height="22" fill="{color}"/>
</g>
<g fill="white" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">
  <text x="{left / 2:g}" y="15">{escape(label)}</text>
  <text x="{left + right / 2:g}" y="15" font-weight="bold">{escape(value)}</text>
</g>""")


def summarize(name, info, item, window, failed):
    days = item.get("days", {})
    start = date.fromisoformat(min(days, default=info["created"]))
    created = date.fromisoformat(info["created"])
    missing = (window[-1] - start).days + 1 > len(days)
    cells, totals = [], [0, 0]
    for day in window:
        pair = days.get(day.isoformat())
        if day < created:
            cells.append("early")
        elif pair is None:
            cells.append("missing")
        else:
            cells.append(pair[0])
            totals[0] += pair[0]
            totals[1] += pair[1]
    return dict(name=name, title=info["title"], start=start, item=item, cells=cells,
                total=[sum(row[i] for row in days.values()) for i in (0, 1)],
                recent=totals, incomplete="missing" in cells, gaps=missing,
                new=created > window[-1], stale=name in failed)


def amount(value, partial=False):
    return ("≥" if partial else "") + f"{value:,}"


def use_badge(accounts, as_of):
    value = f"{accounts:,}"
    right = max(34, 9 * len(value) + 16)
    width = 149 + right
    title = f"I used this research · Accounts reporting use on {as_of} UTC · {value}"
    return svg(width, 22, title, f"""<clipPath id="outline"><rect width="{width}" height="22" rx="4"/></clipPath>
<g clip-path="url(#outline)">
  <rect width="149" height="22" fill="#334155"/>
  <rect x="149" width="{right}" height="22" fill="#087766"/>
</g>
<g stroke="#fff" stroke-width="1.3" stroke-linejoin="round" fill="none">
  <path d="M7 10h3v7H7zM10 11l3-4V5c2 0 2.5 1.5 2 4h3.2q1.6 0 1.25 1.7l-1.15 5q-.3 1.3-1.7 1.3H10"/>
</g>
<g fill="white" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle">
  <text x="85" y="15">I used this research</text>
  <text x="{149 + right / 2:g}" y="15" font-weight="bold">{value}</text>
</g>""")


def cell_color(value):
    return SCALE[sum(value >= minimum for minimum in (1, 2, 5, 10))]


def calendar(rows, window):
    width, h = 760, 153 + len(rows) * 29
    total = [sum(r["recent"][i] for r in rows) for i in range(2)]
    partial = any(r["incomplete"] for r in rows)
    span = period(window[0], window[-1])
    summary = f"{amount(total[0], partial)} clones and {amount(total[1], partial)} views · {span} UTC"
    buf = [f'<rect x=".5" y=".5" width="759" height="{h-1}" rx="13" fill="#fbfdfc" stroke="#d3e2df"/>',
           '<g font-family="Segoe UI,DejaVu Sans,Arial,sans-serif">']

    def text(x, y, s, size=14, color=INK, weight=400, anchor="start"):
        buf.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def line(y):
        buf.append(f'<path d="M22 {y}H738" stroke="#d8e6e3"/>')

    def tile(x, y, color):
        buf.append(f'<rect x="{x}" y="{y}" width="19" height="19" rx="4" fill="{color}"/>')

    # Leaves mark the beginning of the agricultural research calendar.
    buf.append('<g transform="translate(20,14)"><circle cx="21" cy="21" r="21" fill="#d8f2e7"/>'
               '<path d="M21 33V22Q20 11 34 10Q34 24 21 22M21 27Q20 15 8 16Q9 28 21 27" '
               'stroke="#087766" fill="#087766" stroke-width="2" stroke-linejoin="round"/>'
               '<path d="M21 22L29 15M21 27L13 21" stroke="#d8f2e7" stroke-width="1.4"/></g>')
    for x, metric, value in [(77, "CLONES", total[0]), (223, "VIEWS", total[1])]:
        label = amount(value, partial)
        text(x, 32, label, 25 if len(label) < 9 else 18, TEAL if x == 77 else INK, 700)
        text(x, 51, metric, 11, MUTED, 600)
    text(738, 31, span, 17, INK, 600, "end")
    text(738, 51, "14 complete days · UTC", 12, MUTED, 400, "end")
    line(69)
    text(22, 92, "PROJECT", 11, MUTED, 600)
    xs = [239 + i * 24 + (6 if i >= 7 else 0) for i in range(14)]
    for x, d in zip(xs, window):
        text(x + 9.5, 92, d.day, 12, MUTED, 500, "middle")
    for x, title in [(658, "CLONES"), (737, "VIEWS")]:
        text(x, 92, title, 11, MUTED, 600, "end")
    for i, row in enumerate(rows):
        y = 114 + 29 * i
        text(22, y + 5, row["title"], 14 if len(row["title"]) <= 22 else 13, INK, 500)
        for x, c in zip(xs, row["cells"]):
            if c == "early":
                buf.append(f'<path d="M{x+6} {y}h7" stroke="#b6c9c7" stroke-width="1.8"/>')
            elif c == "missing":
                text(x + 9.5, y + 5, "?", 14, "#945215", 600, "middle")
            else:
                tile(x, y - 9.5, cell_color(c))
        if row["new"]:
            text(737, y + 5, "New project", 13, MUTED, 500, "end")
        else:
            for x, n in zip([658, 737], row["recent"]):
                text(x, y + 5, amount(n, row["incomplete"]), 15, TEAL if x == 658 else INK, 600, "end")
    line(h - 45)
    text(22, h - 18, "Clones per day", 12, MUTED, 600)
    for i, label in enumerate(["0", "1", "2–4", "5–9", "10+"]):
        x = 134 + i * 66
        tile(x, h - 32, SCALE[i])
        text(x + 24, h - 18, label, 12, MUTED)
    note = "–  Before creation" + ("      ?  Missing data" if partial else "")
    text(738, h - 18, note, 12, MUTED, 400, "end")
    buf.append("</g>")
    return svg(width, h, summary, "\n".join(buf))


def project_files(folder, row, window, owner):
    item, start, name = row["item"], row["start"], row["name"]
    days, latest = item.get("days", {}), window[-1]
    detail = f"Through {latest} UTC"
    if row["gaps"]:
        detail += " · incomplete history"
    for i, (key, label, color) in enumerate([("clones", "Clones", TEAL), ("views", "Views", "#23679b")]):
        value = amount(row["total"][i], row["gaps"]) if days else "—"
        title = f"{label} since {short(start)}" if days else f"{label} · first day pending"
        save(folder / f"{key}.svg", badge(title, value, detail, color, 166))
    reported = item.get("reported", "pending")
    for key, label in [("cloners", "Unique cloners"), ("visitors", "Unique visitors")]:
        value = f"{item[key]:,}" if key in item else "—"
        save(folder / f"{key}.svg", badge(label + " · 14d", value,
             f"GitHub report ending {reported} UTC", "#64519c", 139))
    csv = ["date_utc,clones,views", *(f"{k},{c},{v}" for k, (c, v) in sorted(days.items()))]
    save(folder / "daily.csv", "\n".join(csv) + "\n")
    title = f'[{row["title"]}](https://github.com/{owner}/{name})'
    lines = [f"# {title}", "", "[All projects](../README.md) · [Download daily counts](daily.csv)", ""]
    if "response_url" in row:
        lines += [f'[![I used this research](used.svg)]({row["response_url"]})', "",
                  "Add a public 👍 reaction to the linked project comment if you used this research. "
                  "The badge counts distinct accounts and updates daily.", ""]
    if row["stale"]:
        lines += ["**Refresh delayed.** The last successful report is shown below.", ""]
    if days:
        lines += [f"From {short(start)} through {short(latest)} UTC, GitHub recorded "
                  f"**{amount(row['total'][0], row['gaps'])} clones** and "
                  f"**{amount(row['total'][1], row['gaps'])} views**.", ""]
    else:
        lines += ["Waiting for the first complete day of traffic.", ""]
    if item:
        lines += [f"GitHub’s 14-day report ending {reported} UTC shows "
                  f"**{item['cloners']:,} unique cloners** and **{item['visitors']:,} unique visitors**.", "",
                  f"**{item['stars']:,} stars** · **{item['forks']:,} forks**", ""]
    lines += ["## Recent activity", "", "| Day (UTC) | Clones | Views |", "| --- | ---: | ---: |"]
    for day, cell in reversed(list(zip(window, row["cells"]))):
        if cell != "early":
            c, v = days.get(day.isoformat(), ("—", "—"))
            lines.append(f"| {day} | {c} | {v} |")
    lines += ["", "A dash marks an unreported day. The ≥ sign marks a lower bound. "
              "Clones can include automation and repeat activity. "
              "GitHub counts views across the whole repository.", ""]
    save(folder / "README.md", "\n".join(lines))


def publish(out, projects, data, today, owner, failed, usage=None):
    window = [today - i * DAY for i in range(14, 0, -1)]
    rows = [summarize(name, info, data.get(name, {}), window, failed)
            for name, info in projects.items()]
    rows.sort(key=lambda r: (r["new"], -r["recent"][0], -r["recent"][1], r["title"]))
    save(out / "overview.svg", calendar(rows, window))
    save(out / "history.json", json.dumps({"format": 1, "projects": data}, sort_keys=True,
                                          separators=(",", ":")) + "\n")
    lines = ["# Research activity", ""]
    issue = f"https://github.com/{owner}/{owner}/issues/1"
    if usage is not None:
        as_of = usage["date_utc"]
        save(out / "reported-use.json", json.dumps(usage, sort_keys=True, indent=2) + "\n")
        save(out / "used.svg", use_badge(usage["distinct"], as_of))
        lines += [f"[![I used this research](used.svg)]({issue})", "",
                  f"**Reported use as of {as_of} UTC** · Each account counts once across all projects "
                  "and once for each project it used. Select a number in the **Reported use** column "
                  "and add a public 👍 to that project’s comment. Remove it anytime.", ""]
    lines += ["![Daily GitHub clones and repository views](overview.svg)", "",
              "## Project traffic", "", f"**{period(window[0], window[-1])} UTC** · Select a project for its daily counts and CSV.", ""]
    columns = ["Project", "Clones", "Views", "Unique cloners", "Unique visitors", "Stars", "Forks"]
    if usage is not None:
        columns.insert(1, "Reported use")
    lines += ["| " + " | ".join(columns) + " |", "| --- |" + " ---: |" * (len(columns) - 1)]
    for row in rows:
        name, item = row["name"], row["item"]
        values = ["—" if row["new"] else amount(n, row["incomplete"]) for n in row["recent"]]
        if usage is not None:
            row["response_url"] = f"{issue}#issuecomment-{projects[name]['comment_id']}"
            n = usage["projects"][name]
            save(out / name / "used.svg", use_badge(n, as_of))
            values.insert(0, f'[{n:,}]({row["response_url"]})')
        project_files(out / name, row, window, owner)
        values += [str(item.get(k, "—")) for k in ("cloners", "visitors", "stars", "forks")]
        suffix = " (delayed)" if row["stale"] else ""
        lines.append(f"| [{row['title']}]({name}/README.md){suffix} | " + " | ".join(values) + " |")
    lines += ["", "## How to read the counts", ""]
    if usage is not None:
        lines += ["- Reported use counts current 👍 reactions, regardless of the traffic window. "
                  "The daily count excludes the repository owner and identifiable bots. "
                  "It reflects voluntary reports and cannot verify research outcomes or identities."]
    lines += [
              "- Each square shows a day of full clones. Automation and repeat clones can contribute. Views include pages throughout the repository.",
              "- The calendar shows completed UTC days. Each project’s running badges start with its first tracked day. A ≥ sign indicates missing data.",
              "- GitHub estimates unique cloners and visitors per repository over its rolling 14-day window. That window can include today. The same person may appear in several projects, so there is no combined unique count.",
              "- Stars and forks are current totals. New projects enter the calendar after their first complete UTC day.", "",
              "[GitHub traffic documentation](https://docs.github.com/en/rest/metrics/traffic) · "
              f"[Back to my profile](https://github.com/{owner})", ""]
    save(out / "README.md", "\n".join(lines))
