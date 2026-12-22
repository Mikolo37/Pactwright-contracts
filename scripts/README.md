# scripts/

Helper scripts for building, deploying and checking `pactwright-contracts`. Run them from anywhere; each one changes to the repository root itself.

| Script | Purpose |
|---|---|
| `build.sh` | Build the pact WASM and print `<path> <sha256>` |
| `bindings.sh` | Generate the TypeScript bindings into `dist/bindings` and pack them |
| `verify-bindings-fresh.sh` | Check that `dist/bindings` matches the current WASM (see below) |
| `deploy.sh` | Deploy to testnet or pubnet (`--dry-run` available) |
| `pubnet-preflight.sh` | Offline readiness checklist before a pubnet deployment (see below) |
| `rent-estimator.py` | Project persistent-storage rent for a pact's TTL plus `GRACE` |
| `check-notice-credits.py` | Check `NOTICE` still credits all seven source projects |
| `check_vendor_hashes.sh` | Verify `vendor/wasm` against `SHA256SUMS` |

## `verify-bindings-fresh.sh`

```bash
scripts/verify-bindings-fresh.sh
```

Builds the WASM, generates the bindings into a temporary directory with the same `stellar contract bindings typescript` command as `bindings.sh`, and diffs the result against `dist/bindings`. It does not write to the repository. If `dist/bindings` does not exist yet it only checks that TypeScript sources are generated.

Exit status: `0` fresh, `1` stale or generation failed, `2` prerequisites missing (for example the `stellar` CLI is not installed, which is reported with an install hint). Fix a stale result with `scripts/bindings.sh`.

## `pubnet-preflight.sh`

```bash
scripts/pubnet-preflight.sh [--skip-tests]
```

Read-only: it never sends a transaction and never reads a key or `deployments/*.env`. It stops at the first failed check and prints how to fix it: clean git tree, vendored WASM hashes, frozen `Cargo.lock`, `budget.toml` present, audit scope and report present, `cargo test --locked`, and the WASM size against the 64 KiB contract limit. `--skip-tests` skips the tests (and the WASM check if no WASM is built) for a quick dry run; a run with skipped checks says so and is not a full pre-deploy check. The deploy itself is `deploy.sh`, which still requires `PACTWRIGHT_CONFIRM_PUBNET=yes`.

## `rent-estimator.py`

```bash
python3 scripts/rent-estimator.py --sizes 240 --durations 1h,24h,7d,30d
python3 -m unittest scripts/test_rent_estimator.py
```

Ledger count is `ceil(duration / 5s) + GRACE_LEDGERS` (17,280). The default rent rate is calibrated to `docs/PUBNET_RENT_TTL.md`, not the live network; pass `--rate` (stroops per byte per ledger) to override it.

## `check-notice-credits.py`

```bash
python3 -m unittest scripts/test_check_notice_credits.py && python3 scripts/check-notice-credits.py
```
