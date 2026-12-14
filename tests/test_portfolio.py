import json
import tempfile
import unittest
from pathlib import Path
from scripts.portfolio import OWNER, collect, make_snapshot, render, run, validate_snapshot

def row(name="Example", **changes):
    data = {"id": 1, "name": name, "owner": {"login": OWNER}, "private": False,
            "visibility": "public", "stargazers_count": 5, "forks_count": 2,
            "open_issues_count": 3, "language": "Python", "fork": False,
            "archived": False, "pushed_at": "2026-12-01T10:00:00Z"}
    data.update(changes)
    return data

class PortfolioTests(unittest.TestCase):
    def test_public_filter(self):
        data = [row(), row("Private", id=2, private=True, visibility="private"),
                row("OtherOwner", id=3, owner={"login": "someone"}),
                row("GitHub-Maintenance-Engine", id=4)]
        self.assertEqual([r["name"] for r in collect(OWNER, lambda *_: data)], ["Example"])

    def test_pagination_and_totals(self):
        first = [row(f"r{i}", id=i) for i in range(100)]
        second = [row("forked", id=101, fork=True)]
        result = collect(OWNER, lambda _, page: first if page == 1 else second)
        stats = make_snapshot(result, "2026-12-14")["totals"]
        self.assertEqual(stats["repositories"], 101)
        self.assertEqual(stats["originals"], 100)
        self.assertEqual(stats["stars"], 505)
        self.assertEqual(stats["open_issues_and_prs"], 303)

    def test_daily_archive_and_idempotence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(run(root, "2026-12-14", lambda *_: [row()]))
            self.assertFalse(run(root, "2026-12-14", lambda *_: self.fail("unexpected fetch")))
            self.assertTrue(run(root, "2026-12-15", lambda *_: [row(stargazers_count=7)]))
            self.assertEqual(json.loads((root / "docs/latest.json").read_text())["totals"]["stars"], 7)
            self.assertTrue((root / "reports/2026/12/14.json").is_file())
            self.assertIn("+2 vs previous", (root / "docs/index.html").read_text())

    def test_fetch_failure_no_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fail(*_):
                raise RuntimeError("API error")
            with self.assertRaises(RuntimeError):
                run(root, "2026-12-14", fail)
            self.assertFalse((root / "reports").exists())

    def test_unexpected_api_fields_are_not_exported(self):
        rows = collect(OWNER, lambda *_: [row(secret="not-for-publication", email="private@example.invalid")])
        self.assertNotIn("not-for-publication", json.dumps(rows))
        self.assertNotIn("private@example.invalid", json.dumps(rows))

    def test_schema_rejects_unexpected_fields(self):
        snapshot = make_snapshot(collect(OWNER, lambda *_: [row()]), "2026-12-14")
        snapshot["repositories"][0]["secret"] = "unexpected"
        with self.assertRaises(ValueError):
            validate_snapshot(snapshot)

    def test_schema_rejects_invalid_name(self):
        with self.assertRaises(ValueError):
            make_snapshot(collect(OWNER, lambda *_: [row("<script>")]), "2026-12-14")

    def test_escape_html(self):
        s = make_snapshot(collect(OWNER, lambda *_: [row()]), "2026-12-14")
        s["repositories"][0]["name"] = "<script>alert(1)</script>"
        page = render(s, [s])
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;", page)

if __name__ == "__main__":
    unittest.main()
