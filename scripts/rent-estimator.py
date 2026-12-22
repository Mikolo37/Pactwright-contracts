#!/usr/bin/env python3
"""Project Soroban persistent-storage rent for a pact's TTL plus GRACE (ROADMAP P8-06).

Usage:
    python3 scripts/rent-estimator.py [--sizes 160,240] [--durations 1h,24h,7d,30d]
                                      [--grace LEDGERS] [--ledger-seconds 5]
                                      [--rate STROOPS_PER_BYTE_LEDGER] [--json]

For each (entry size, duration) it prints the ledgers an entry must live
(`ceil(duration / ledger_seconds) + grace`, integer arithmetic on the ceiling)
and the estimated rent in stroops and XLM. Use it to pick `max_pact_ledgers`.

The default rate is calibrated to the table in docs/PUBNET_RENT_TTL.md (a
~240-byte persistent entry costs ~0.0004 XLM = 4,000 stroops per day), not read
from the network. It is an estimate: replace it with `--rate` from the current
network fee configuration before relying on a number. Durations take s, m, h,
d suffixes (`90m`, `7d`); a bare number is seconds. Zero or negative durations,
sizes, ledger lengths and rates are rejected, and so is a negative grace.

Standard library only; all money arithmetic uses decimal.Decimal.
"""

import argparse
import json
import re
import sys
from decimal import ROUND_CEILING, Decimal, getcontext

getcontext().prec = 50

STROOPS_PER_XLM = Decimal(10_000_000)
# contracts/pact/src/storage.rs: GRACE_LEDGERS = DAY_LEDGERS.
DEFAULT_GRACE_LEDGERS = 17_280
DAY_LEDGERS = 17_280
# docs/PUBNET_RENT_TTL.md §2: ~240 B persistent entry ~ 0.0004 XLM per day.
DEFAULT_RATE = Decimal(4_000) / Decimal(240) / Decimal(DAY_LEDGERS)
DEFAULT_SIZES = (160, 240)
DEFAULT_DURATIONS = ("1h", "24h", "7d", "30d")
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86_400}


class EstimateError(ValueError):
    """Bad input."""


def parse_duration(text):
    """Seconds in a duration like `24h`, `7d`, `90m`, `45s` or `3600`."""
    m = re.fullmatch(r"\s*(\d+)\s*([smhd]?)\s*", text)
    if not m:
        raise EstimateError(f"invalid duration {text!r}")
    seconds = int(m.group(1)) * UNITS[m.group(2) or "s"]
    if seconds <= 0:
        raise EstimateError(f"duration must be positive: {text!r}")
    return seconds


def ledgers_for(seconds, ledger_seconds):
    """Whole ledgers needed to cover `seconds`, rounded up."""
    if seconds <= 0:
        raise EstimateError("duration must be positive")
    ledger_seconds = Decimal(ledger_seconds)
    if ledger_seconds <= 0:
        raise EstimateError("ledger length must be positive")
    return int((Decimal(seconds) / ledger_seconds).to_integral_value(ROUND_CEILING))


def estimate(size_bytes, seconds, grace, ledger_seconds=Decimal(5), rate=DEFAULT_RATE):
    """One row: ledgers (duration + grace) and rent, rounded up to whole stroops."""
    if size_bytes <= 0:
        raise EstimateError("entry size must be positive")
    if grace < 0:
        raise EstimateError("grace ledgers cannot be negative")
    rate = Decimal(rate)
    if rate <= 0:
        raise EstimateError("rate must be positive")
    duration_ledgers = ledgers_for(seconds, ledger_seconds)
    total = duration_ledgers + grace
    # The default rate is a repeating decimal; rounding to 1e-12 stroop before
    # the ceiling stops that noise from adding a phantom stroop.
    exact = (Decimal(size_bytes) * total * rate).quantize(Decimal("1e-12"))
    stroops = int(exact.to_integral_value(ROUND_CEILING))
    return {
        "size_bytes": size_bytes,
        "duration_seconds": seconds,
        "duration_ledgers": duration_ledgers,
        "grace_ledgers": grace,
        "total_ledgers": total,
        "rent_stroops": stroops,
        "rent_xlm": str(Decimal(stroops) / STROOPS_PER_XLM),
    }


def build_parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--sizes", default=",".join(map(str, DEFAULT_SIZES)),
                   help="entry sizes in bytes, comma separated (default: %(default)s)")
    p.add_argument("--durations", default=",".join(DEFAULT_DURATIONS),
                   help="TTL durations, comma separated (default: %(default)s)")
    p.add_argument("--grace", type=int, default=DEFAULT_GRACE_LEDGERS,
                   help="GRACE ledgers added to every row (default: %(default)s)")
    p.add_argument("--ledger-seconds", default="5", help="seconds per ledger (default: 5)")
    p.add_argument("--rate", default=None,
                   help="stroops per byte per ledger (default: calibrated to docs/PUBNET_RENT_TTL.md)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    return p


def run(args):
    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    durations = [parse_duration(d) for d in args.durations.split(",") if d.strip()]
    if not sizes or not durations:
        raise EstimateError("need at least one size and one duration")
    ledger_seconds = Decimal(args.ledger_seconds)
    rate = DEFAULT_RATE if args.rate is None else Decimal(args.rate)
    return [estimate(s, d, args.grace, ledger_seconds, rate) for s in sizes for d in durations]


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        rows = run(args)
    except (EstimateError, ArithmeticError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'bytes':>6} {'duration':>10} {'ledgers':>9} {'+grace':>7} {'total':>9} {'stroops':>12} {'XLM':>14}")
    for r in rows:
        print(f"{r['size_bytes']:>6} {r['duration_seconds']:>9}s {r['duration_ledgers']:>9} "
              f"{r['grace_ledgers']:>7} {r['total_ledgers']:>9} {r['rent_stroops']:>12} {r['rent_xlm']:>14}")
    print("estimate: default rate is calibrated to docs/PUBNET_RENT_TTL.md; pass --rate for the live network.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
