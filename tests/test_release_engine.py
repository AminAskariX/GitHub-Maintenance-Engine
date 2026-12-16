"""Offline regression tests for the pinned reusable release workflow."""
import contextlib
import io
import json
import os
from pathlib import Path
import textwrap
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/release-engine.yml"
OLD, HEAD = "1" * 40, "2" * 40
BASE = "/repos/AminAskariX/example"


def program():
    source = WORKFLOW.read_text(encoding="utf-8")
    script = source.split("          python3 - <<'PY'\n", 1)[1].split("\n          PY", 1)[0]
    return compile(textwrap.dedent(script), str(WORKFLOW), "exec")


class FakeResponse(io.BytesIO):
    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


class FakeAPI:
    def __init__(self, *, tag=None, messages=(), fork=False, check=None, ancestry="ahead", tagged_head=False):
        self.tag = tag
        self.messages = messages
        self.fork = fork
        self.check = check
        self.ancestry = ancestry
        self.tagged_head = tagged_head
        self.writes = []
        self.requests = []

    def open(self, request, timeout):
        path = urlsplit(request.full_url).path
        self.requests.append(path)
        if path == BASE:
            result = {"owner": {"login": "AminAskariX"}, "fork": self.fork, "default_branch": "main",
                      "archived": False, "disabled": False, "is_template": False}
        elif path == BASE + "/branches/main":
            result = {"commit": {"sha": HEAD}}
        elif path == BASE + "/tags":
            result = [] if not self.tag else [{"name": self.tag, "commit": {"sha": HEAD if self.tagged_head else OLD}}]
        elif path == BASE + "/releases" and request.data is None:
            result = []
        elif path.startswith(BASE + "/compare/"):
            result = {"status": self.ancestry, "total_commits": len(self.messages),
                      "commits": [{"sha": format(i + 10, "040x"), "commit": {"message": msg},
                                   "parents": [{}]} for i, msg in enumerate(self.messages)]}
        elif path.endswith("/check-runs"):
            result = {"check_runs": [] if self.check is None else [
                {"name": "Product CI", "status": "in_progress" if self.check == "pending" else "completed",
                 "conclusion": self.check}]}
        elif path.endswith("/status"):
            result = {"state": "pending", "total_count": 0}
        elif path == BASE + "/releases" and request.data is not None:
            body = json.loads(request.data)
            self.writes.append(body)
            result = {"tag_name": body["tag_name"]}
        elif path.startswith(BASE + "/git/ref/tags/"):
            result = {"object": {"type": "commit", "sha": HEAD}}
        else:
            raise AssertionError("Unexpected endpoint " + path)
        return FakeResponse(result)


class ReleaseEngineTests(unittest.TestCase):
    def run_engine(self, api, **overrides):
        env = {"RELEASE_REPOSITORY": "AminAskariX/example", "GH_TOKEN": "fake-token-for-offline-test",
               "GITHUB_REF": "refs/heads/main", "INITIAL_VERSION": "v0.2.0-beta.1", "MATURITY": "beta",
               "TAG_PREFIX": "v", "DOCS_ARE_PRODUCT": "false", "INITIAL_SUMMARY": "Initial project scope",
               "DRY_RUN": "false"}
        env.update(overrides)
        output = io.StringIO()
        with patch.dict(os.environ, env, clear=True), patch("urllib.request.build_opener", return_value=api), contextlib.redirect_stdout(output):
            try:
                exec(program(), {"__name__": "__main__"})
            except SystemExit as exc:
                self.assertIn(exc.code, (0, None))
        return output.getvalue()

    def test_initial_preview_targets_exact_head(self):
        api = FakeAPI()
        self.run_engine(api)
        self.assertEqual(len(api.writes), 1)
        self.assertEqual(api.writes[0]["tag_name"], "v0.2.0-beta.1")
        self.assertEqual(api.writes[0]["target_commitish"], HEAD)
        self.assertTrue(api.writes[0]["prerelease"])
        self.assertEqual(api.writes[0]["make_latest"], "false")

    def test_feature_bump_and_secret_free_notes(self):
        api = FakeAPI(tag="v0.2.0-beta.1", messages=["feat(ui): secret-value-not-for-notes", "fix: internal detail"])
        output = self.run_engine(api)
        release = api.writes[0]
        self.assertEqual(release["tag_name"], "v0.3.0-beta.1")
        self.assertIn("New features: 1", release["body"])
        self.assertIn("Bug fixes: 1", release["body"])
        self.assertNotIn("secret-value-not-for-notes", release["body"] + output)

    def test_fix_bumps_patch(self):
        api = FakeAPI(tag="v0.2.0-beta.1", messages=["fix: correct error"])
        self.run_engine(api)
        self.assertEqual(api.writes[0]["tag_name"], "v0.2.1-beta.1")

    def test_breaking_change_bumps_stable_major(self):
        api = FakeAPI(tag="v1.2.3", messages=["feat!: incompatible change"], check="success")
        self.run_engine(api, MATURITY="stable")
        self.assertEqual(api.writes[0]["tag_name"], "v2.0.0")
        self.assertFalse(api.writes[0]["prerelease"])

    def test_rc_track_is_separate(self):
        api = FakeAPI(tag="source-v1.0.0-rc.4", messages=["fix: correction"])
        self.run_engine(api, MATURITY="rc", TAG_PREFIX="source-v")
        self.assertEqual(api.writes[0]["tag_name"], "source-v1.0.0-rc.5")

    def test_native_tag_is_baseline_only(self):
        api = FakeAPI(tag="v1.1.0", messages=["docs: new guide chapter"], check="success")
        self.run_engine(api, TAG_PREFIX="source-v", DOCS_ARE_PRODUCT="true")
        self.assertEqual(api.writes[0]["tag_name"], "source-v1.1.1-beta.1")

    def test_no_release_for_maintenance_or_unknown(self):
        api = FakeAPI(tag="v0.2.0-beta.1", messages=["ci: update workflow", "unknown change", "docs: typo"])
        self.run_engine(api)
        self.assertFalse(api.writes)

    def test_forks_and_nondefault_branches_are_excluded(self):
        for api, env in [(FakeAPI(fork=True), {}), (FakeAPI(), {"GITHUB_REF": "refs/heads/feature"})]:
            self.run_engine(api, **env)
            self.assertFalse(api.writes)

    def test_ci_failure_or_pending_blocks_publication(self):
        for check in ("failure", "pending"):
            api = FakeAPI(check=check)
            self.run_engine(api)
            self.assertFalse(api.writes)

    def test_stable_requires_successful_check(self):
        api = FakeAPI()
        self.run_engine(api, INITIAL_VERSION="v1.0.0", MATURITY="stable")
        self.assertFalse(api.writes)

    def test_dry_run_never_writes(self):
        api = FakeAPI()
        self.assertIn("Dry run", self.run_engine(api, DRY_RUN="true"))
        self.assertFalse(api.writes)

    def test_duplicate_head_and_divergence_are_skipped(self):
        for api in (FakeAPI(tag="v0.2.0-beta.1", tagged_head=True),
                    FakeAPI(tag="v0.2.0-beta.1", messages=["feat: new"], ancestry="diverged")):
            self.run_engine(api)
            self.assertFalse(api.writes)


if __name__ == "__main__":
    unittest.main()
