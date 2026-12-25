#!/usr/bin/env bash
# Local full-suite gate: this fork's stand-in for .github/workflows/tests.yml (Actions are off on the fork).
# It runs what that workflow runs, in one place:
#   python  uv python install $PYTHON_VERSION
#   sync    uv sync --locked with the workflow's extras
#   tests   scripts/run_tests.sh: the unit suite, one subprocess per file, a failing file re-run once
#   e2e     the e2e job's pytest call, in a clean environment with the workflow's API keys blanked
# tests/scripts/test_local_gate.py pins every value below to tests.yml.
#
#   scripts/local-gate.sh [--dry-run] [--fetch-rg] [--] [run_tests.sh args...]
#
#   --dry-run   print the stages and run nothing; a missing tool is reported, not fatal
#   --fetch-rg  when rg is not on PATH, download ripgrep $RG_VERSION into .gate/bin and check it against
#               RG_SHA256, as the workflow does
#
# Environment:
#   HERMES_TEST_WORKERS  per-file workers; default half the cores, at most 8, because a gate host is shared
#                        (the runner's own default is cpu_count * 2)
#   GATE_TMP             temp dir for the suite; default .gate/tmp, so a RAM-backed /tmp is not filled
# Needs: uv (the workflow pins $UV_VERSION; another version is reported, not refused), rg, and network for the first
# `uv python install` and `uv sync`.
# Exit: 0 green · 1 a stage failed · 69 a tool is missing · 22 usage.
# A "gate: <stage> FAILED" line names each failed stage; the unit and e2e stages both run even when one fails.
# A failing test file is the suite's own unless a "gate: host:" line names the host's part (a missing tool, no network,
# disk). run_tests.sh already re-runs a failing file once and reports it FLAKY.
set -euo pipefail

PYTHON_VERSION=3.11
EXTRAS=(all dev anthropic mistral fal modal daytona hindsight parallel-web)
UV_VERSION=0.9.28
RG_VERSION=15.1.0
RG_SHA256=1c9297be4a084eea7ecaedf93eb03d058d6faae29bbc57ecdaf5063921491599
BLANK_KEYS=(OPENROUTER_API_KEY OPENAI_API_KEY NOUS_API_KEY)

DRY=0
FETCH_RG=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --fetch-rg) FETCH_RG=1; shift ;;
    --) shift; break ;;
    -h|--help) sed -n '2,26p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) break ;;  # the rest goes to run_tests.sh
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
GATE_DIR="$ROOT/.gate"

if [ -z "${HERMES_TEST_WORKERS:-}" ]; then
  n=$(( $(nproc 2>/dev/null || echo 2) / 2 ))
  [ "$n" -ge 1 ] || n=1
  [ "$n" -le 8 ] || n=8
  HERMES_TEST_WORKERS=$n
fi
case "$HERMES_TEST_WORKERS" in
  ''|*[!0-9]*|0) echo "gate: HERMES_TEST_WORKERS must be a positive integer, got '$HERMES_TEST_WORKERS'" >&2; exit 22 ;;
esac
export HERMES_TEST_WORKERS
echo "gate: workers $HERMES_TEST_WORKERS"

# run_tests.sh forwards TMP through its env -i; tempfile falls back to TMP when TMPDIR is unset.
TMP="${GATE_TMP:-$GATE_DIR/tmp}"
export TMP TMPDIR="$TMP"
[ "$DRY" = 1 ] || mkdir -p "$TMP"

[ -x "$GATE_DIR/bin/rg" ] && export PATH="$GATE_DIR/bin:$PATH"
if ! command -v rg >/dev/null 2>&1 && [ "$FETCH_RG" = 1 ] && [ "$DRY" = 0 ]; then
  tb="ripgrep-$RG_VERSION-x86_64-unknown-linux-musl.tar.gz"
  dl="$(mktemp -d "$TMP/rg.XXXXXX")"
  curl -sSfL --retry 3 --retry-delay 5 -o "$dl/$tb" \
    "https://github.com/BurntSushi/ripgrep/releases/download/$RG_VERSION/$tb" \
    || { echo "gate: host: cannot download ripgrep $RG_VERSION" >&2; exit 69; }
  (cd "$dl" && echo "$RG_SHA256  $tb" | sha256sum -c --quiet -) \
    || { echo "gate: host: the ripgrep download does not match RG_SHA256" >&2; exit 69; }
  tar -xzf "$dl/$tb" -C "$dl"
  mkdir -p "$GATE_DIR/bin"
  mv "$dl/ripgrep-$RG_VERSION-x86_64-unknown-linux-musl/rg" "$GATE_DIR/bin/rg"
  rm -rf -- "$dl"
  export PATH="$GATE_DIR/bin:$PATH"
fi

need() { # tool
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "gate: host: missing tool '$1'" >&2
    [ "$DRY" = 1 ] || exit 69
    return 0
  fi
}
need uv
need rg   # tests shell out to ripgrep (the workflow installs a pinned binary)
if command -v uv >/dev/null 2>&1; then
  uv_have="$(uv --version 2>/dev/null | awk '{print $2}')"
  [ "$uv_have" = "$UV_VERSION" ] || echo "gate: host: uv ${uv_have:-unknown}, the workflow pins $UV_VERSION"
fi

stage() { # name cmd...
  local name="$1"; shift
  echo "gate: $name start"
  if [ "$DRY" = 1 ]; then echo "gate: $name dry-run: $*"; return 0; fi
  local t0=$SECONDS rc=0
  "$@" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "gate: $name FAILED rc=$rc in $((SECONDS - t0))s"
    return 1
  fi
  echo "gate: $name ok in $((SECONDS - t0))s"
}

SYNC=(uv sync --locked --python "$PYTHON_VERSION")
for e in "${EXTRAS[@]}"; do SYNC+=(--extra "$e"); done
E2E_ENV=(PATH="$PATH" HOME="$HOME" TMPDIR="$TMP" LANG=C.UTF-8 LC_ALL=C.UTF-8)
for k in "${BLANK_KEYS[@]}"; do E2E_ENV+=("$k="); done

stage python uv python install "$PYTHON_VERSION" || exit 1
stage sync "${SYNC[@]}" || exit 1
failed=()
stage tests scripts/run_tests.sh "$@" || failed+=(tests)
stage e2e env -i "${E2E_ENV[@]}" "$ROOT/.venv/bin/python" -m pytest tests/e2e/ -v --tb=short || failed+=(e2e)

if [ "$DRY" = 1 ]; then
  echo "gate: DRY-RUN done (nothing ran)"
elif [ "${#failed[@]}" -eq 0 ]; then
  echo "gate: GREEN"
else
  echo "gate: RED (${failed[*]})"
  exit 1
fi
