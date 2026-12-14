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
