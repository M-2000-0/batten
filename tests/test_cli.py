import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = Path(__file__).parent / "corpus"


def run(*args):
    return subprocess.run(
        [sys.executable, "-m", "batten", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


class CliTest(unittest.TestCase):
    def test_clean_migration_exits_zero(self):
        result = run(str(CORPUS / "safe.sql"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_unsafe_migration_exits_one(self):
        result = run(str(CORPUS / "drop_column.sql"))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("drop-column", result.stdout)
        self.assertIn(":3:", result.stdout)

    def test_json_output_parses_and_carries_rule_ids(self):
        result = run(str(CORPUS / "mixed.sql"), "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["count"], 4)
        self.assertEqual(
            [(f["rule"], f["line"]) for f in payload["findings"]],
            [
                ("drop-column", 7),
                ("rename-column", 9),
                ("alter-type", 11),
                ("create-index-not-concurrent", 13),
            ],
        )
        self.assertTrue(all(f["expand_contract"] for f in payload["findings"]))

    def test_clean_json_exits_zero(self):
        result = run(str(CORPUS / "safe.sql"), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_unreadable_path_exits_two(self):
        result = run(str(CORPUS / "does_not_exist.sql"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)


if __name__ == "__main__":
    unittest.main()
