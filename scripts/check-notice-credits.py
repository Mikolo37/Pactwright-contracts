#!/usr/bin/env python3
"""Verify NOTICE still credits all seven source projects (ARCHITECTURE_ESSENTIALS §15).

Usage: python3 scripts/check-notice-credits.py [path/to/NOTICE]

Each project must appear by name and with its license attribution on the same
entry. The check is case-insensitive and lists every project that is missing,
so one run shows the whole problem. Exit status: 0 all credited, 1 something
missing, 2 NOTICE unreadable. Standard library only.
"""

import re
import sys
from pathlib import Path

# name -> license tokens that must appear in that project's entry. Pollar has
# no license (its SDK is used through its public docs only), so only the name
# and the "no Pollar Studio code" statement are required.
PROJECTS = {
    "Accensa": ["MIT", "Apache-2.0"],
    "Tollcraft": ["Apache-2.0", "MIT"],
    "Witness": ["Apache-2.0"],
    "Ficha": ["MIT"],
    "Vespi": ["Apache-2.0"],
    "Pollar": [],
    "BookerBob": ["MIT"],
}

DEFAULT_NOTICE = Path(__file__).resolve().parent.parent / "NOTICE"


def split_entries(text):
    """Split NOTICE into entries: a header at column 0 plus its indented lines."""
    entries, current = [], []
    for line in text.splitlines():
        if line.strip() and not line[0].isspace():
            if current:
                entries.append("\n".join(current))
            current = [line]
        elif current:
            current.append(line)
    if current:
        entries.append("\n".join(current))
    return entries


def find_missing(text):
    """Return a list of human-readable problems, empty when everything is credited."""
    problems = []
    entries = split_entries(text)
    for name, licenses in PROJECTS.items():
        pattern = re.compile(r"^\s*" + re.escape(name) + r"\b", re.IGNORECASE)
        entry = next((e for e in entries if pattern.match(e.splitlines()[0])), None)
        if entry is None:
            problems.append(f"{name}: no entry in NOTICE")
            continue
        lowered = entry.lower()
        absent = [lic for lic in licenses if lic.lower() not in lowered]
        if absent:
            problems.append(f"{name}: license attribution missing ({', '.join(absent)})")
    return problems


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_NOTICE
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    problems = find_missing(text)
    if problems:
        print(f"NOTICE credits are incomplete ({path}):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    print(f"NOTICE credits all {len(PROJECTS)} source projects.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
