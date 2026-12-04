import json
import unittest
from collections import Counter
from pathlib import Path

from batten.rules import RULE_IDS, lint

CORPUS = Path(__file__).parent / "corpus"
GOLDEN = json.loads((CORPUS / "expected.json").read_text(encoding="utf-8"))

# One dedicated file per rule: it must fire exactly once, on the right line.
RULE_EXAMPLES = {
    "alter-type": "alter_type.sql",
    "set-not-null": "set_not_null.sql",
    "add-column-default": "add_column_default.sql",
    "create-index-not-concurrent": "create_index.sql",
    "drop-column": "drop_column.sql",
    "rename-column": "rename_column.sql",
}


def findings_for(name):
    return lint((CORPUS / name).read_text(encoding="utf-8"))


class GoldenCorpusTest(unittest.TestCase):
    def test_every_corpus_file_has_a_golden_entry(self):
        self.assertEqual({p.name for p in CORPUS.glob("*.sql")}, set(GOLDEN))

    def test_corpus_matches_golden(self):
        for name, expected in GOLDEN.items():
            with self.subTest(name):
                actual = [{"rule": f.rule, "line": f.line} for f in findings_for(name)]
                self.assertEqual(actual, expected["findings"])

    def test_findings_carry_guidance(self):
        for finding in findings_for("mixed.sql"):
            self.assertIn(finding.rule, RULE_IDS)
            self.assertTrue(finding.message)
            self.assertTrue(finding.expand_contract)


class RuleExampleTest(unittest.TestCase):
    def test_each_rule_fires_exactly_once_on_its_example(self):
        self.assertEqual(set(RULE_EXAMPLES), set(RULE_IDS))
        for rule, name in RULE_EXAMPLES.items():
            with self.subTest(rule):
                self.assertEqual([f.rule for f in findings_for(name)], [rule])

    def test_keywords_in_comments_and_strings_do_not_fire(self):
        sql = (
            "-- ALTER TABLE t ALTER COLUMN c TYPE text;\n"
            "/* ALTER TABLE t DROP COLUMN c; */\n"
            "SELECT 'ALTER TABLE t RENAME COLUMN a TO b';\n"
            "SELECT $q$ ALTER TABLE t ADD COLUMN c int DEFAULT 0 $q$;\n"
        )
        self.assertEqual(lint(sql), [])

    def test_safe_rewrites_stay_silent(self):
        sql = (
            "ALTER TABLE t ADD COLUMN c text;\n"
            "CREATE UNIQUE INDEX CONCURRENTLY idx ON t (c);\n"
            "ALTER TABLE t RENAME TO t2;\n"
            "ALTER TABLE t ADD CONSTRAINT c_ck CHECK (c IS NOT NULL) NOT VALID;\n"
            "ALTER TYPE status ADD VALUE 'new';\n"
        )
        self.assertEqual(lint(sql), [])

    def test_validated_note_suppresses_set_not_null(self):
        sql = "-- backfill c, then VALIDATE CONSTRAINT\nALTER TABLE t ALTER COLUMN c SET NOT NULL;\n"
        self.assertEqual(lint(sql), [])


class MultiStatementTest(unittest.TestCase):
    def test_mixed_file_reports_exact_subset(self):
        counts = Counter(f.rule for f in findings_for("mixed.sql"))
        self.assertEqual(
            dict(counts),
            {
                "drop-column": 1,
                "rename-column": 1,
                "alter-type": 1,
                "create-index-not-concurrent": 1,
            },
        )
        self.assertEqual(sum(1 for f in findings_for("safe.sql")), 0)


if __name__ == "__main__":
    unittest.main()
