#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=env.sh
source "${ROOT}/scripts/dev/env.sh"
cd "${ROOT}"
exec uv run --locked ruff check src/ dev/ tests/ deploy/sweb/
