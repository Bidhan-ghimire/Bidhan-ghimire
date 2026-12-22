"""Verify that public reactions become anonymous aggregate counts."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

import metrics
import reuse
from render import publish

TODAY = date(2026, 12, 22)
PROJECTS = json.loads((metrics.HERE / "projects.json").read_text(encoding="utf-8"))
SMALL = {"first": {"comment_id": 48}, "second": {"comment_id": 72}}


def reaction(uid, login="reader", kind="User", content="+1"):
    return {"content": content, "user": {"id": uid, "type": kind, "login": login}}


class ReuseTests(unittest.TestCase):
    def test_current_reactions_only_and_one_vote_per_account(self):
        rows = [reaction(1), reaction(1, "new-name"), reaction(2, kind="Bot"),
                reaction(3, "helper[bot]"), reaction(4, content="heart"),
                reaction(reuse.OWNER_ID, "renamed"), reaction(5, metrics.OWNER.upper()),
                reaction(None), reaction(6, kind="Organization"),
                {"content": "+1", "user": None}]
        self.assertEqual({1}, reuse.participants(48, lambda _: rows))
        self.assertEqual(set(), reuse.participants(48, lambda _: []))

    def test_pagination_and_deduplication_across_projects(self):
        def fetch(url):
            if "/48/" in url:
                if url.endswith("page=1"):
                    return [reaction(i) for i in range(1, 101)]
                self.assertTrue(url.endswith("page=2"))
                return [reaction(100), reaction(101)]
            return [reaction(100), reaction(101), reaction(102)]

        actual = reuse.collect(SMALL, TODAY, fetch)
        self.assertEqual({"date_utc": TODAY.isoformat(), "distinct": 102,
                          "projects": {"first": 101, "second": 3}}, actual)

    def test_missing_comment_or_bad_response_never_becomes_zero(self):
        for bad_response in [None, {"message": "Not Found"}, [{"unexpected": True}]]:
            with self.assertRaises((ValueError, KeyError)):
                reuse.collect(SMALL, TODAY, lambda _: bad_response)
        with self.assertRaises(ValueError):
            reuse.collect({"a": {"comment_id": 3}, "b": {"comment_id": 3}}, TODAY, lambda _: [])

    def test_invalid_or_partial_aggregates_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "snapshot.json"
            snapshot = reuse.collect(SMALL, TODAY, lambda _: [reaction(10)])
            for change in [{"distinct": 0}, {"distinct": 3}, {"projects": {"first": 1}},
                           {"projects": {"first": True, "second": 1}}]:
                path.write_text(json.dumps({**snapshot, **change}), encoding="utf-8")
                with self.assertRaises((ValueError, KeyError)):
                    metrics.read_usage(path, SMALL)

    def test_badges_match_their_own_comments_without_exposing_accounts(self):
        first = next(iter(PROJECTS))
        comment = PROJECTS[first]["comment_id"]
        usage = reuse.collect(PROJECTS, TODAY, lambda path: [reaction(12345678, "test-reader")]
                              if f"/{comment}/" in path else [])
        data = json.loads((metrics.HERE / "baseline.json").read_text(encoding="utf-8"))["projects"]
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)
            publish(out, PROJECTS, data, TODAY, metrics.OWNER, [], usage)
            self.assertEqual(usage, metrics.read_usage(out / "reported-use.json", PROJECTS))
            self.assertEqual(len(PROJECTS) + 1, len(list(out.rglob("used.svg"))))
            self.assertIn("Accounts reporting use", ElementTree.parse(out / "used.svg").getroot().get("aria-label"))
            for name, info in PROJECTS.items():
                path = out / name
                values = [el.text for el in ElementTree.parse(path / "used.svg").iter()
                          if el.tag.endswith("}text")]
                self.assertEqual(["I used this research", "1" if name == first else "0"], values)
                self.assertIn(f"#issuecomment-{info['comment_id']}", (path / "README.md").read_text(encoding="utf-8"))
            for path in out.rglob("*"):
                if path.is_file():
                    body = path.read_text(encoding="utf-8")
                    self.assertNotIn("test-reader", body)
                    self.assertNotIn("12345678", body)
