#!/usr/bin/env bash
# Thin wrapper: estimate a ТЗ file via the S2a CLI.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/scripts/dev/env.sh"
cd "$ROOT"
exec uv run --locked python -m dev.eval estimate "$@"
