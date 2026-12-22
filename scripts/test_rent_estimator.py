"""Tests for rent-estimator.py. Run: python3 -m unittest scripts/test_rent_estimator.py"""

import contextlib
import importlib.util
import io
import json
import unittest
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rent_estimator", HERE / "rent-estimator.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Durations(unittest.TestCase):
    def test_units(self):
        self.assertEqual(mod.parse_duration("1h"), 3600)
        self.assertEqual(mod.parse_duration("24h"), 86_400)
        self.assertEqual(mod.parse_duration("7d"), 604_800)
        self.assertEqual(mod.parse_duration("90m"), 5400)
        self.assertEqual(mod.parse_duration("45"), 45)

    def test_rejects_non_positive_and_garbage(self):
        for bad in ("0", "0h", "-1h", "", "abc", "1.5h", "5w"):
            with self.assertRaises(mod.EstimateError, msg=bad):
                mod.parse_duration(bad)


class Ledgers(unittest.TestCase):
    def test_five_second_ledgers(self):
        self.assertEqual(mod.ledgers_for(3600, 5), 720)
        self.assertEqual(mod.ledgers_for(86_400, 5), 17_280)
        self.assertEqual(mod.ledgers_for(604_800, 5), 120_960)  # max_pact_ledgers, ~7 days
        self.assertEqual(mod.ledgers_for(30 * 86_400, 5), 518_400)

    def test_rounds_up(self):
        self.assertEqual(mod.ledgers_for(1, 5), 1)
        self.assertEqual(mod.ledgers_for(11, 5), 3)

    def test_rejects_non_positive(self):
        with self.assertRaises(mod.EstimateError):
            mod.ledgers_for(0, 5)
        with self.assertRaises(mod.EstimateError):
            mod.ledgers_for(-5, 5)
        with self.assertRaises(mod.EstimateError):
            mod.ledgers_for(10, 0)


class Estimate(unittest.TestCase):
    def test_grace_is_added(self):
        row = mod.estimate(240, 604_800, 17_280)
        self.assertEqual(row["duration_ledgers"], 120_960)
        self.assertEqual(row["total_ledgers"], 138_240)

    def test_zero_grace_allowed_negative_not(self):
        self.assertEqual(mod.estimate(240, 3600, 0)["total_ledgers"], 720)
        with self.assertRaises(mod.EstimateError):
            mod.estimate(240, 3600, -1)

    def test_default_rate_matches_the_documented_day_cost(self):
        # docs/PUBNET_RENT_TTL.md: ~0.0004 XLM per day for a ~240 B entry.
        row = mod.estimate(240, 86_400, 0)
        self.assertEqual(row["rent_stroops"], 4_000)
        self.assertEqual(Decimal(row["rent_xlm"]), Decimal("0.0004"))

    def test_rent_scales_with_size_and_duration(self):
        a = mod.estimate(240, 86_400, 0)["rent_stroops"]
        self.assertEqual(mod.estimate(480, 86_400, 0)["rent_stroops"], 2 * a)
        self.assertEqual(mod.estimate(240, 7 * 86_400, 0)["rent_stroops"], 7 * a)

    def test_rounds_stroops_up_never_down(self):
        row = mod.estimate(1, 5, 0, rate=Decimal("0.001"))
        self.assertEqual(row["rent_stroops"], 1)

    def test_rejects_bad_inputs(self):
        for kwargs in ({"size_bytes": 0}, {"size_bytes": -1}, {"seconds": 0}, {"seconds": -10}, {"rate": 0}):
            base = {"size_bytes": 240, "seconds": 3600, "grace": 0, "rate": mod.DEFAULT_RATE}
            base.update(kwargs)
            with self.assertRaises(mod.EstimateError, msg=str(kwargs)):
                mod.estimate(base["size_bytes"], base["seconds"], base["grace"], Decimal(5), base["rate"])


class Cli(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_default_table_has_every_row(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.strip().startswith(("160", "240"))]), 8)

    def test_json_output(self):
        code, out, _ = self.run_cli("--json", "--sizes", "240", "--durations", "7d")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual(rows[0]["total_ledgers"], 138_240)

    def test_bad_duration_exits_2(self):
        code, _, err = self.run_cli("--durations", "0h")
        self.assertEqual(code, 2)
        self.assertIn("duration", err)

    def test_negative_grace_exits_2(self):
        self.assertEqual(self.run_cli("--grace", "-1")[0], 2)


if __name__ == "__main__":
    unittest.main()
