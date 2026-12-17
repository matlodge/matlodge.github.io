import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from validate_tsv import main, validate_tsv, validate_tsv_text


class ValidateTsvTests(unittest.TestCase):
    def validate_content(self, content: str) -> list[str]:
        return validate_tsv_text(content)

    def test_validate_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.txt"
            path.write_text("400\t2.5\t0.1\n", encoding="utf-8")
            self.assertEqual(validate_tsv(path), [])

    def test_valid_without_header(self):
        self.assertEqual(self.validate_content("400\t2.5\t0.1\n410\t2.6\t0.2\n"), [])

    def test_headers_are_rejected(self):
        for header in ("lambda\tn\tk", "nm\tn\tk"):
            errors = self.validate_content(f"{header}\n400\t2.5\t0.1\n")
            self.assertTrue(any("not a real number" in e for e in errors))
            self.assertFalse(any("found" in e for e in errors))

    def test_column_count_and_blank_lines(self):
        errors = self.validate_content("400\t2.5\n\n400\t2.5\t0.1\t\n")
        self.assertTrue(any("expected 3 tab-separated columns, found 2" in e for e in errors))
        self.assertTrue(any("blank line" in e for e in errors))
        self.assertTrue(any("expected 3 tab-separated columns, found 4" in e for e in errors))

    def test_mandatory_real_numbers(self):
        errors = self.validate_content(
            "400\t\t0.1\n410\tNaN\t0.2\n420\tinf\t0.3\n430\tabc\t0.4\n"
            "-1\t2\t0.1\n400\t0\t0.1\n400\t2.5\t-0.1\n"
        )
        self.assertTrue(any("missing value for n" in e for e in errors))
        self.assertEqual(sum("not a real number" in e for e in errors), 3)
        self.assertTrue(any("lambda value" in e for e in errors))
        self.assertTrue(any("n value" in e for e in errors))
        self.assertTrue(any("k value" in e for e in errors))

    def test_boundary_values(self):
        self.assertEqual(self.validate_content("400\t2.5\t0\n"), [])

    def test_header_only_and_no_data(self):
        errors = self.validate_content("lambda\tn\tk\n")
        self.assertTrue(any("not a real number" in e for e in errors))
        self.assertTrue(any("no data rows" in e for e in errors))
        self.assertTrue(any("no data rows" in e for e in self.validate_content("")))

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.txt"
            path.write_text("400\t2.5\t0.1\n", encoding="utf-8")
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                self.assertEqual(main([str(path)]), 0)
            self.assertEqual(stdout.getvalue(), f"{path}: valid\n")
            self.assertEqual(stderr.getvalue(), "")

            path.write_text("400\t2.5\n", encoding="utf-8")
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                self.assertEqual(main([str(path)]), 1)
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn(
                f"{path}: line 1: expected 3 tab-separated columns, found 2\n",
                stderr.getvalue(),
            )
            self.assertIn(
                f"{path}: file contains no data rows\n", stderr.getvalue()
            )


if __name__ == "__main__":
    unittest.main()
