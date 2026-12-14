import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from scripts.audit import audit

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def test_clean(self):
        self.put("README.md", "[Guide](docs/guide.md) [External](https://github.com) [Anchor](#hello)")
        self.put("docs/guide.md", "# Guide")
        self.put("config.json", '{"ok": true}')
        self.assertEqual(audit(self.root), [])

    def test_invalid_json(self):
        self.put("config.json", "{")
        self.assertIn("invalid JSON", audit(self.root)[0])

    def test_duplicate_json_key(self):
        self.put("config.json", '{"key": 1, "key": 2}')
        self.assertIn("duplicate JSON key", audit(self.root)[0])

    def test_nonstandard_json_constant(self):
        self.put("config.json", '{"key": NaN}')
        self.assertIn("non-standard JSON constant", audit(self.root)[0])

    def test_python_syntax(self):
        self.put("broken.py", "def invalid(:\n")
        self.assertIn("invalid Python syntax", audit(self.root)[0])

    def test_symlink_directory(self):
        with tempfile.TemporaryDirectory() as external:
            Path(external, "bad.json").write_text("{", encoding="utf-8")
            try:
                (self.root / "external").symlink_to(external, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks unavailable")
            self.assertEqual(audit(self.root), [])

    def test_code_label_link(self):
        self.put("README.md", "[`module`](missing.md)")
        self.assertIn("broken relative link", audit(self.root)[0])

    def test_inline_code_example(self):
        self.put("README.md", "`[Example](missing.md)`")
        self.assertEqual(audit(self.root), [])

    def test_json_output(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "audit.py"
        for broken in (False, True):
            with self.subTest(broken=broken):
                if broken:
                    self.put("config.json", "{")
                result = subprocess.run(
                    [sys.executable, str(script), str(self.root), "--format", "json"],
                    capture_output=True, text=True, check=False,
                )
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, int(broken))
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["finding_count"], int(broken))
                self.assertEqual(report["status"], "failed" if broken else "passed")
                self.assertEqual(len(report["findings"]), int(broken))

    def test_broken_link(self):
        self.put("README.md", "[Missing](missing.md)")
        self.assertIn("broken relative link", audit(self.root)[0])

    def test_conflict(self):
        self.put("file.txt", "<" * 7 + " HEAD\n")
        self.assertIn("merge conflict", audit(self.root)[0])

    def test_fenced_example_and_vendor(self):
        self.put("README.md", "```md\n[Example](missing.md)\n```")
        self.put("node_modules/bad.json", "{")
        self.assertEqual(audit(self.root), [])

    def test_escape(self):
        self.put("README.md", "[Outside](../outside.md)")
        self.assertIn("escapes repository", audit(self.root)[0])

    def test_encoded_path(self):
        self.put("README.md", "[Guide](a%20b.md#intro)")
        self.put("a b.md", "# Intro")
        self.assertEqual(audit(self.root), [])

if __name__ == "__main__":
    unittest.main()
