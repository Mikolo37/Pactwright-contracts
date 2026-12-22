#!/usr/bin/env bash
# Offline readiness checklist to run before a pubnet deployment (ROADMAP P8-03).
#
#   scripts/pubnet-preflight.sh [--skip-tests]
#
# Checks, in order, stopping at the first failure with remediation steps:
#   1. git working tree is clean
#   2. vendor/wasm hashes match SHA256SUMS (scripts/check_vendor_hashes.sh)
#   3. Cargo.lock is up to date and frozen (cargo metadata --locked)
#   4. budget.toml is present and configured (network and source)
#   5. audit scope and pre-pubnet audit report are present
#   6. cargo test --locked passes            (skipped with --skip-tests)
#   7. the pact WASM builds and fits the 64 KiB contract limit
#                                            (skipped with --skip-tests unless already built)
#
# Read-only: it never sends a transaction, never touches the stellar keystore and
# never reads a secret key or deployments/*.env. The actual deploy is
# scripts/deploy.sh, which still needs PACTWRIGHT_CONFIRM_PUBNET=yes.
# Exit status: 0 all checks passed, 1 a check failed, 2 bad usage.
set -euo pipefail
cd "$(dirname "$0")/.."

readonly MAX_WASM_BYTES=65536
readonly WASM="target/wasm32v1-none/release/pactwright_pact.wasm"

skip_tests=0
for arg in "$@"; do
  case "$arg" in
    --skip-tests) skip_tests=1 ;;
    -h | --help)
      sed -n '2,19p' "$0"
      exit 0
      ;;
    *)
      echo "error: unknown argument '$arg' (expected --skip-tests)" >&2
      exit 2
      ;;
  esac
done

passed=()
skipped=()

summary() {
  echo
  echo "== pubnet preflight summary =="
  local item
  for item in "${passed[@]+"${passed[@]}"}"; do echo "  PASS  $item"; done
  for item in "${skipped[@]+"${skipped[@]}"}"; do echo "  SKIP  $item"; done
}

fail() {
  local name="$1"
  shift
  echo "  FAIL  $name" >&2
  local line
  for line in "$@"; do echo "        $line" >&2; done
  summary >&2
  echo "preflight failed: do not deploy to pubnet." >&2
  exit 1
}

pass() {
  passed+=("$1")
  echo "  ok    $1"
}

skip() {
  skipped+=("$1")
  echo "  skip  $1"
}

echo "pubnet preflight (read-only)"

# 1. Clean tree: what is deployed must be what is committed.
if [[ -n "$(git status --porcelain)" ]]; then
  fail "git working tree is clean" \
    "Uncommitted or untracked changes found:" \
    "$(git status --short | head -n 10)" \
    "Fix: commit or stash them, then re-run."
fi
pass "git working tree is clean"

# 2. Vendored WASM hashes (ADR-008).
if ! scripts/check_vendor_hashes.sh >/dev/null 2>&1; then
  fail "vendor/wasm hashes match SHA256SUMS" \
    "Run scripts/check_vendor_hashes.sh to see which file differs." \
    "Fix: restore the file from the pinned release, or update SHA256SUMS in a reviewed change (ADR-008)."
fi
pass "vendor/wasm hashes match SHA256SUMS"

# 3. Frozen Cargo.lock.
if ! command -v cargo >/dev/null 2>&1; then
  fail "Cargo.lock is frozen" "cargo is not on PATH." "Fix: install the toolchain from rust-toolchain.toml."
fi
if ! cargo metadata --locked --format-version 1 >/dev/null 2>&1; then
  fail "Cargo.lock is frozen" \
    "Cargo.lock does not match the manifests." \
    "Fix: run 'cargo update -w', review the diff, commit it, then re-run."
fi
pass "Cargo.lock is up to date (--locked)"

# 4. Budget config committed (the Tier A limits live in budget.toml's comments and
#    contracts/pact/src/test/budget.rs, which cargo test enforces).
if [[ ! -s budget.toml ]] || ! grep -q '^network = ' budget.toml || ! grep -q '^source = ' budget.toml; then
  fail "budget.toml is present and configured" \
    "budget.toml is missing or has no network/source settings." \
    "Fix: restore it and re-baseline with 'cargo budget-report' if needed (ROADMAP C-12, XC-04)."
fi
pass "budget.toml is present and configured"

# 5. Audit scope + report.
for f in docs/AUDIT_SCOPE.md docs/AUDIT_REPORT_PRE_PUBNET.md; do
  if [[ ! -s "$f" ]]; then
    fail "audit scope and report present" \
      "$f is missing or empty." \
      "Fix: restore it; pubnet needs a scoped, reviewed audit (ROADMAP P8-03)."
  fi
done
pass "audit scope and pre-pubnet report present"

# 6. Tests.
if ((skip_tests)); then
  skip "cargo test --locked (--skip-tests)"
else
  if ! cargo test --locked --workspace >/dev/null 2>&1; then
    fail "cargo test --locked passes" \
      "Run 'cargo test --locked --workspace' to see the failures." \
      "Fix: all tests must pass on the exact commit being deployed."
  fi
  pass "cargo test --locked passes"
fi

# 7. WASM size.
if [[ ! -f "$WASM" ]]; then
  if ((skip_tests)); then
    skip "WASM size ($WASM not built; run scripts/build.sh)"
    summary
    echo "preflight passed with skipped checks: not a full pre-deploy check."
    exit 0
  fi
  if ! scripts/build.sh >/dev/null 2>&1 || [[ ! -f "$WASM" ]]; then
    fail "pact WASM builds" \
      "scripts/build.sh did not produce $WASM." \
      "Fix: install the stellar CLI and the wasm32v1-none target, then re-run."
  fi
fi
size="$(wc -c <"$WASM" | tr -d ' ')"
if ((size > MAX_WASM_BYTES)); then
  fail "pact WASM fits the contract size limit" \
    "$WASM is $size bytes; the limit is $MAX_WASM_BYTES." \
    "Fix: reduce the contract size before deploying."
fi
pass "pact WASM is $size bytes (limit $MAX_WASM_BYTES)"

summary
if ((${#skipped[@]})); then
  echo "preflight passed with skipped checks: not a full pre-deploy check."
else
  echo "preflight passed. Deploy with scripts/deploy.sh (needs PACTWRIGHT_CONFIRM_PUBNET=yes)."
fi
