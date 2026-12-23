"""Offline tests for the scheduled job, including the verified first snapshot."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree

import metrics
from render import publish, summarize

TODAY = date(2026, 12, 22)
CONFIG = json.loads((metrics.HERE / "projects.json").read_text(encoding="utf-8"))
BASE = json.loads((metrics.HERE / "baseline.json").read_text(encoding="utf-8"))
BREED = "BrAPI-breeding-data-assistant"


def report(key, rows):
    return {"count": sum(n for _, n in rows), "uniques": int(any(n for _, n in rows)),
            key: [{"timestamp": f"2026-12-{day:02d}T00:00:00Z", "count": n} for day, n in rows]}


def fetch(endpoint):
    if "/traffic/" in endpoint:
        key = endpoint.split("/")[-1].split("?")[0]
        return report(key, [(20, 1), (21, 3), (22, 20)])
    name = endpoint.split("/")[-1]
    return dict(full_name=f"{metrics.OWNER}/{name}", id=CONFIG[name]["id"],
                created_at=CONFIG[name]["created"], visibility="public", private=False,
                stargazers_count=2, forks_count=3)


class TrafficTests(unittest.TestCase):
    def test_repeated_reports_replace_rows_and_preserve_older_days(self):
        old = BASE["projects"][BREED]
        updated = metrics.update_project(BREED, CONFIG[BREED], old, TODAY, fetch)
        self.assertEqual(12, sum(x[0] for x in updated["days"].values()))
        self.assertEqual(4, sum(x[1] for x in updated["days"].values()))
        self.assertNotIn("2026-12-22", updated["days"])
        self.assertEqual(updated["cloners"], 1)
        self.assertEqual(updated, metrics.update_project(BREED, CONFIG[BREED], updated, TODAY, fetch))
        self.assertEqual(old["days"]["2026-12-21"], [1, 0])

    def test_reject_invalid_inputs(self):
        for rows in [[(21, -1)], [(21, 1), (21, 2)], [(23, 1)], [(21, True)], [(4, 0)]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                metrics.read_report(report("clones", rows), "clones", TODAY)
        for change in ({"count": 99}, {"uniques": 9}):
            with self.assertRaises(ValueError):
                metrics.read_report({**report("views", [(21, 1)]), **change}, "views", TODAY)

    def test_empty_traffic_excludes_days_before_creation(self):
        name = "chickenact-video-benchmark"
        item = metrics.update_project(name, CONFIG[name], {}, TODAY, fetch)
        self.assertFalse(item["days"])
        days, unique = metrics.read_report(report("clones", []), "clones", TODAY)
        self.assertEqual(sum(days.values()) + unique, 0)
        self.assertNotIn(TODAY, days)

    def test_no_request_for_private_or_replaced_repositories(self):
        for change in ({"private": True}, {"id": 1}, {"visibility": "private"}):
            def reject(path):
                self.assertNotIn("/traffic/", path)
                return {**fetch(path), **change}
            with self.assertRaises(ValueError):
                metrics.update_project(BREED, CONFIG[BREED], {}, TODAY, reject)

    def test_failure_keeps_history_and_total_failure_stops_publication(self):
        def partial(path):
            if BREED in path:
                raise OSError("unavailable")
            return fetch(path)
        projects, delayed = metrics.refresh(CONFIG, BASE["projects"], TODAY, partial)
        self.assertEqual([BREED], delayed)
        self.assertEqual(BASE["projects"][BREED], projects[BREED])
        with self.assertRaises(SystemExit):
            metrics.refresh({BREED: CONFIG[BREED]}, projects, TODAY, partial)

    def test_incomplete_history_is_not_treated_as_zero(self):
        item = BASE["projects"][BREED].copy()
        item["days"] = dict(item["days"])
        del item["days"]["2026-12-12"]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            publish(out, {BREED: CONFIG[BREED]}, {BREED: item}, TODAY, metrics.OWNER, [])
            self.assertIn("≥10", (out / BREED / "clones.svg").read_text(encoding="utf-8"))
            self.assertIn("≥10", (out / "overview.svg").read_text(encoding="utf-8"))

    def test_old_activity_survives_heatmap_rollover_and_drives_rank(self):
        other = "poultry-video-ssl"
        projects = {name: CONFIG[name] for name in (BREED, other)}
        days = {str(TODAY - timedelta(days=i)): [0, 0] for i in range(14)}
        days["2026-12-07"] = [55, 6]  # Before the heatmap.
        days["2026-12-08"] = [1, 2]  # Leaves the heatmap tomorrow.
        data = {BREED: dict(BASE["projects"][BREED], days=days), other: BASE["projects"][other].copy()}
        data[other]["days"] = {str(date(2026, 12, d)): [2, 1] for d in range(17, 22)}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for today in (TODAY, TODAY + timedelta(days=1)):
                if today > TODAY:
                    for item in data.values():
                        item["days"][str(TODAY)] = [0, 0]
                publish(out, projects, data, today, metrics.OWNER, [])
                svg = ElementTree.parse(out / "overview.svg").getroot()
                self.assertIn("66 clones and 13 views", svg.get("aria-label"))
                labels = [e.text for e in svg.iter() if e.tag.endswith("}text")]
                self.assertIn("Since Dec 7, 2026", labels)
                self.assertIn("Daily clones · last 14 days", labels)
                self.assertIn("Running totals", labels)
                i = labels.index(projects[BREED]["title"])
                self.assertEqual(["56", "8", projects[other]["title"]], labels[i+1:i+4])
                # Only the one-clone cell rolls off the left of the calendar.
                window = [today - timedelta(days=i) for i in range(14, 0, -1)]
                row = summarize(BREED, projects[BREED], data[BREED], window, [])
                self.assertEqual([int(today == TODAY)] + [0] * 13, row["cells"])
                doc = (out / "README.md").read_text(encoding="utf-8")
                self.assertIn("| Dec 7, 2026 | 56 | 8 |", doc)
                self.assertIn("| Dec 17, 2026 | 10 | 5 |", doc)
                self.assertIn("Unique cloners and visitors over 14 days", doc)

    def test_gap_older_than_heatmap_still_marks_all_totals_as_lower_bounds(self):
        item = BASE["projects"][BREED].copy()
        item["days"] = {**item["days"], "2026-12-06": [2, 3]}  # Missing Dec 7.
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            publish(out, {BREED: CONFIG[BREED]}, {BREED: item}, TODAY, metrics.OWNER, [])
            svg = (out / "overview.svg").read_text(encoding="utf-8")
            self.assertIn("≥12 clones and ≥3 views", svg)
            self.assertIn(">≥12</text>", svg)
            self.assertIn("| Dec 6, 2026 | ≥12 | ≥3 |", (out / "README.md").read_text(encoding="utf-8"))

    def test_original_snapshot_and_all_svg_files(self):
        metrics.check_config(CONFIG)
        data = metrics.saved_projects(BASE, TODAY)
        initial = {k:CONFIG[k] for k in data}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            publish(out, initial, data, TODAY, metrics.OWNER, [])
            self.assertEqual(BASE, json.loads((out / "history.json").read_text(encoding="utf-8")))
            self.assertIn("234 clones and 33 views", (out / "overview.svg").read_text(encoding="utf-8"))
            self.assertIn("Clones since Dec 8, 2026 · 10", (out / BREED / "clones.svg").read_text(encoding="utf-8"))
            self.assertEqual(1 + 4 * len(initial), len(list(out.rglob("*.svg"))))
            for path in out.rglob("*.svg"):
                self.assertTrue(ElementTree.parse(path).getroot().get("aria-label"))


if __name__ == "__main__":
    unittest.main()
