import unittest

from batten.tokenizer import parse, tokenize


class TokenizerTest(unittest.TestCase):
    def test_string_literals_hide_semicolons(self):
        stmts = parse("SELECT 'a;b', 'it''s'; SELECT 1;")
        self.assertEqual(len(stmts), 2)
        strings = [t.text for t in stmts[0].words if t.kind == "string"]
        self.assertEqual(strings, ["'a;b'", "'it''s'"])

    def test_dollar_quoted_bodies_are_one_token(self):
        stmts = parse("SELECT $fn$ DROP COLUMN x; $fn$; SELECT $$ RENAME COLUMN a TO b $$;")
        self.assertEqual(len(stmts), 2)
        self.assertEqual(stmts[1].words[1].text, "$$ RENAME COLUMN a TO b $$")

    def test_comments_are_single_tokens(self):
        stmts = parse("-- DROP COLUMN nothing\n/* CREATE INDEX a; b /* nested */ */ SELECT 1;")
        self.assertEqual(len(stmts), 1)
        self.assertEqual(len(stmts[0].comments), 2)
        self.assertNotIn("DROP", [t.text.upper() for t in stmts[0].words])

    def test_quoted_identifier_hides_semicolon(self):
        stmts = parse('CREATE TABLE "odd;name" (id int);')
        self.assertEqual(len(stmts), 1)
        self.assertEqual(stmts[0].words[2].text, '"odd;name"')

    def test_statement_lines_track_blank_lines_and_comments(self):
        stmts = parse("SELECT 1;\n\n-- note\nSELECT 2;\nSELECT 3;")
        self.assertEqual([s.line for s in stmts], [1, 4, 5])

    def test_multiline_statement_reports_start_line(self):
        (stmt,) = parse("ALTER TABLE t\n    ADD COLUMN c text;\n")
        self.assertEqual(stmt.line, 1)
        self.assertEqual([t.line for t in tokenize("a\nb")], [1, 2])


if __name__ == "__main__":
    unittest.main()
