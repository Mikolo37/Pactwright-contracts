"""Tests for check-notice-credits.py. Run: python3 -m unittest scripts/test_check_notice_credits.py"""

import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_notice_credits", HERE / "check-notice-credits.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

GOOD = """Pactwright

Accensa (MIT / Apache-2.0)
  https://example/accensa
Tollcraft (Apache-2.0 / MIT)
  https://example/tollcraft
Witness (Apache-2.0)
  https://example/witness
Ficha (MIT)
  https://example/ficha
Vespi (Apache-2.0)
  https://example/vespi
BookerBob (MIT)
  https://example/bookerbob
Pollar
  public SDK only
"""


class FindMissing(unittest.TestCase):
    def test_complete_notice_passes(self):
        self.assertEqual(mod.find_missing(GOOD), [])

    def test_real_notice_passes(self):
        self.assertEqual(mod.find_missing(mod.DEFAULT_NOTICE.read_text(encoding="utf-8")), [])

    def test_case_insensitive(self):
        self.assertEqual(mod.find_missing(GOOD.lower().replace("pactwright", "Pactwright")), [])

    def test_lists_every_missing_project(self):
        text = GOOD.replace("Vespi", "Other").replace("Ficha", "Another")
        problems = mod.find_missing(text)
        self.assertEqual(len(problems), 2)
        self.assertTrue(any(p.startswith("Vespi:") for p in problems))
        self.assertTrue(any(p.startswith("Ficha:") for p in problems))

    def test_missing_license_is_reported(self):
        problems = mod.find_missing(GOOD.replace("Witness (Apache-2.0)", "Witness"))
        self.assertEqual(problems, ["Witness: license attribution missing (Apache-2.0)"])

    def test_license_of_another_entry_does_not_count(self):
        # Ficha loses its (MIT); the MIT on neighbouring entries must not satisfy it.
        problems = mod.find_missing(GOOD.replace("Ficha (MIT)", "Ficha"))
        self.assertEqual(problems, ["Ficha: license attribution missing (MIT)"])

    def test_name_inside_a_url_is_not_an_entry(self):
        text = "Pactwright\n\nAccensa (MIT / Apache-2.0)\n  https://github.com/vespi/ficha witness\n"
        self.assertGreater(len(mod.find_missing(text)), 0)


class Main(unittest.TestCase):
    def run_main(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "NOTICE"
            p.write_text(text, encoding="utf-8")
            return mod.main(["x", str(p)])

    def test_exit_codes(self):
        self.assertEqual(self.run_main(GOOD), 0)
        self.assertEqual(self.run_main("Pactwright\n"), 1)
        self.assertEqual(mod.main(["x", "/nonexistent/NOTICE"]), 2)


if __name__ == "__main__":
    unittest.main()
