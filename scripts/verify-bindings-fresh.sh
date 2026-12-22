#!/usr/bin/env bash
# Check that the generated TypeScript bindings match the current contract (ROADMAP C-18).
#
#   scripts/verify-bindings-fresh.sh
#
# Builds the pact WASM (scripts/build.sh), generates bindings into a temporary
# directory with the same command scripts/bindings.sh uses, and diffs them against
# dist/bindings. If dist/bindings is absent there is nothing to compare, so the
# generated output is only checked for non-empty TypeScript sources.
# The repository tree is left untouched: all output goes to a temp dir, and
# dist/ is only read.
#
# Exit status: 0 fresh (or nothing to compare and generation works),
#              1 stale or generation failed, 2 prerequisites missing.
set -euo pipefail
cd "$(dirname "$0")/.."

for f in scripts/bindings.sh scripts/build.sh; do
  if [[ ! -f "$f" ]]; then
    echo "error: $f not found (run from a full checkout)" >&2
    exit 2
  fi
done

if ! command -v stellar >/dev/null 2>&1; then
  echo "error: the stellar CLI is not on PATH, so bindings cannot be generated." >&2
  echo "hint: install it (https://developers.stellar.org/docs/tools/cli), then re-run." >&2
  echo "      CI installs it before calling this script." >&2
  exit 2
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

read -r wasm _hash < <(scripts/build.sh)
stellar contract bindings typescript --wasm "$wasm" --output-dir "$tmp/bindings" --overwrite >&2

if [[ -z "$(find "$tmp/bindings" -name '*.ts' -print -quit 2>/dev/null)" ]]; then
  echo "error: stellar generated no TypeScript files for $wasm" >&2
  exit 1
fi

if [[ ! -d dist/bindings ]]; then
  echo "dist/bindings not present: nothing to compare. Generation works; run scripts/bindings.sh to produce it."
  exit 0
fi

# node_modules and lockfiles are produced by the pack step, not by the generator.
if diff -ru --exclude=node_modules --exclude=package-lock.json dist/bindings "$tmp/bindings" >"$tmp/diff.txt"; then
  echo "bindings are fresh: dist/bindings matches the current WASM ($(wc -c <"$wasm" | tr -d ' ') bytes)."
  exit 0
fi

echo "error: dist/bindings is stale: it differs from bindings generated from the current WASM." >&2
head -n 40 "$tmp/diff.txt" >&2
echo "fix: run scripts/bindings.sh and commit the regenerated bindings." >&2
exit 1
