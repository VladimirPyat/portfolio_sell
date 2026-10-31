#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=env.sh
source "${ROOT}/scripts/dev/env.sh"
cd "${ROOT}"

echo "== ruff =="
uv run --locked ruff check src/ dev/ tests/ deploy/sweb/
echo "== mypy =="
uv run --locked mypy src/ dev/ deploy/sweb/
echo "== bandit =="
uv run --locked bandit -r src/ dev/ deploy/sweb/ -ll
echo "== pytest (offline) =="
uv run --locked pytest tests/ -q -m "not live and not live_mail"
echo "== site_check =="
uv run --locked python -m dev.site_check
echo "ALL OFFLINE GATES GREEN"
