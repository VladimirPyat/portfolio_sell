#!/usr/bin/env bash
# Project-local temp and tool caches. Source once per shell before other commands.
# Usage: source scripts/dev/env.sh

_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PROJECT_ROOT="${PROJECT_ROOT:-$_ROOT}"

mkdir -p \
  "${PROJECT_ROOT}/.cache/tmp" \
  "${PROJECT_ROOT}/.cache/pytest" \
  "${PROJECT_ROOT}/.cache/ruff" \
  "${PROJECT_ROOT}/.cache/mypy" \
  "${PROJECT_ROOT}/.cache/uv"

export TMPDIR="${PROJECT_ROOT}/.cache/tmp"
export TEMP="${TMPDIR}"
export TMP="${TMPDIR}"
export UV_CACHE_DIR="${PROJECT_ROOT}/.cache/uv"
export MYPY_CACHE_DIR="${PROJECT_ROOT}/.cache/mypy"
export RUFF_CACHE_DIR="${PROJECT_ROOT}/.cache/ruff"
export PYTEST_ADDOPTS="${PYTEST_ADDOPTS:-}"
export PYTHONPATH="${PROJECT_ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"

unset _ROOT
