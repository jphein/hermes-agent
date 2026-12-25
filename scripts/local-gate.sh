#!/usr/bin/env bash
# Local full-suite gate (replaces the GitHub Actions tests.yml run on this fork).
# Mirrors .github/workflows/tests.yml: Python 3.11, `uv sync --locked` with the CI extras,
# then scripts/run_tests.sh (per-file isolation, one retry). One line per stage, so a
# wrapper (e.g. a heavy-run host lock) can show a short summary.
#
#   scripts/local-gate.sh [--dry-run] [-- run_tests.sh args...]
#
# Needs: uv (>=0.9), network for the first `uv python install 3.11` / `uv sync`, ripgrep (rg).
# Exit: 0 green · 1 a stage failed (the last "gate:" line names it) · 69 a tool is missing · 22 usage.
# Each failing test file is the suite's own unless the stage line says "host:" (missing tool,
# no network, disk); run_tests.sh already re-runs a failing file once and reports FLAKY.
set -euo pipefail

DRY=0
if [ "${1:-}" = "--dry-run" ]; then DRY=1; shift; fi
if [ "${1:-}" = "--" ]; then shift; fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Same extras as tests.yml "Install dependencies".
EXTRAS=(all dev anthropic mistral fal modal daytona hindsight parallel-web)
SYNC=(uv sync --locked --python 3.11)
for e in "${EXTRAS[@]}"; do SYNC+=(--extra "$e"); done

stage() { # name cmd...
  local name="$1"; shift
  echo "gate: $name start"
  if [ "$DRY" = 1 ]; then echo "gate: $name dry-run: $*"; return 0; fi
  local t0=$SECONDS rc=0
  "$@" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "gate: $name FAILED rc=$rc in $((SECONDS - t0))s"
    exit 1
  fi
  echo "gate: $name ok in $((SECONDS - t0))s"
}

need() { # tool
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "gate: host: missing tool '$1'" >&2
    [ "$DRY" = 1 ] || exit 69
  fi
}

need uv
need rg   # tests shell out to ripgrep (CI installs a prebuilt binary)

stage python-3.11 uv python install 3.11
stage sync "${SYNC[@]}"
# run_tests.sh probes .venv first; uv sync created it.
stage tests scripts/run_tests.sh "$@"
if [ "$DRY" = 1 ]; then echo "gate: DRY-RUN done (nothing ran)"; else echo "gate: GREEN"; fi
