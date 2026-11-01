#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=env.sh
source "${ROOT}/scripts/dev/env.sh"
cd "${ROOT}"
exec uv run --locked uvicorn api.main:app --app-dir src --host 127.0.0.1 --port 8080 --no-access-log "$@"
