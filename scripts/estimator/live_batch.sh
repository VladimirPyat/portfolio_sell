#!/usr/bin/env bash
# Live estimator batch: index build / prelabel / eval-run (needs provider key + network).
# Usage:
#   scripts/estimator/live_batch.sh build-index
#   scripts/estimator/live_batch.sh prelabel
#   scripts/estimator/live_batch.sh eval-run
#   SAMPLE_IDS=2,3,10 RUNS=1 scripts/estimator/live_batch.sh eval-subset
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/scripts/dev/env.sh"
cd "$ROOT"
export PYTHONPATH=src

TARGET="${1:-}"
if [[ -z "$TARGET" ]]; then
  echo "usage: $0 {build-index|prelabel|eval-run|eval-subset}" >&2
  exit 2
fi

case "$TARGET" in
  build-index)
    echo "→ analogs_build build (docs/output.csv → data/analogs/index.jsonl)"
    uv run --locked python -m dev.analogs_build build --concurrency "${CONCURRENCY:-4}"
    echo "outputs:"
    echo "  data/analogs/index.jsonl"
    echo "  data/analogs/build_report.md"
    echo "  data/eval/work/estimator/profiles_all.jsonl"
    echo "  data/eval/work/estimator/index_id_map.jsonl"
    ;;
  prelabel)
    echo "→ sample + prelabel + review-export"
    uv run --locked python -m dev.eval sample --n "${SAMPLE_N:-55}" --seed "${SAMPLE_SEED:-42}"
    uv run --locked python -m dev.eval prelabel --concurrency "${CONCURRENCY:-4}"
    uv run --locked python -m dev.eval review-export
    echo "outputs:"
    echo "  data/eval/work/estimator/sample.jsonl"
    echo "  data/eval/work/estimator/labels_prelabel.jsonl"
    echo "  data/eval/work/estimator/labels_review.csv"
    echo "  data/eval/work/estimator/labels_review_values.md"
    ;;
  eval-run)
    echo "→ eval run (needs labels_frozen.jsonl) + report"
    RUN_ID="${RUN_ID:-}"
    if [[ -n "$RUN_ID" ]]; then
      uv run --locked python -m dev.eval run --runs "${RUNS:-3}" --concurrency "${CONCURRENCY:-4}" --run-id "$RUN_ID" ${MIN_BUDGET:+--min-budget "$MIN_BUDGET"}
      uv run --locked python -m dev.eval report --run-id "$RUN_ID"
    else
      # capture run_id from stdout
      OUT="$(uv run --locked python -m dev.eval run --runs "${RUNS:-3}" --concurrency "${CONCURRENCY:-4}" ${MIN_BUDGET:+--min-budget "$MIN_BUDGET"})"
      echo "$OUT"
      RID="$(printf '%s\n' "$OUT" | sed -n 's/.*run_id=\([^ ]*\).*/\1/p' | head -n1)"
      if [[ -z "$RID" ]]; then
        echo "failed to parse run_id from: $OUT" >&2
        exit 1
      fi
      uv run --locked python -m dev.eval report --run-id "$RID"
      echo "outputs: data/eval/results/estimator/$RID/"
    fi
    ;;
  eval-subset)
    if [[ -z "${SAMPLE_IDS:-}" ]]; then
      echo "SAMPLE_IDS=1,2,3 required for eval-subset" >&2
      exit 2
    fi
    echo "→ selective eval sample_ids=$SAMPLE_IDS runs=${RUNS:-1}"
    RUN_ID="${RUN_ID:-}"
    EXTRA=(--sample-ids "$SAMPLE_IDS" --runs "${RUNS:-1}" --concurrency "${CONCURRENCY:-4}")
    if [[ -n "${MIN_BUDGET:-}" ]]; then
      EXTRA+=(--min-budget "$MIN_BUDGET")
    fi
    if [[ -n "$RUN_ID" ]]; then
      EXTRA+=(--run-id "$RUN_ID")
      uv run --locked python -m dev.eval run "${EXTRA[@]}"
      uv run --locked python -m dev.eval report --run-id "$RUN_ID"
    else
      OUT="$(uv run --locked python -m dev.eval run "${EXTRA[@]}")"
      echo "$OUT"
      RID="$(printf '%s\n' "$OUT" | sed -n 's/.*run_id=\([^ ]*\).*/\1/p' | head -n1)"
      if [[ -z "$RID" ]]; then
        echo "failed to parse run_id from: $OUT" >&2
        exit 1
      fi
      uv run --locked python -m dev.eval report --run-id "$RID"
      echo "outputs: data/eval/results/estimator/$RID/"
    fi
    ;;
  *)
    echo "unknown target: $TARGET (expected build-index|prelabel|eval-run|eval-subset)" >&2
    exit 2
    ;;
esac
