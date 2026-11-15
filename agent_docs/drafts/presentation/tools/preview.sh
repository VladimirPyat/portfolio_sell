#!/usr/bin/env bash
# Export PPTX slide(s) to PNG via LibreOffice + pdftoppm.
# Temp under project .cache/tmp (no /tmp rm -rf). Cleanup → .trash/
#
# Usage:
#   PREFIX=slide bash tools/preview.sh work/talk.pptx previews 1 2
#   PREFIX=slide bash tools/preview.sh work/talk.pptx previews all
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
# dirname tools → presentation → drafts → agent_docs → repo root is 4 up from tools
# tools=…/presentation/tools → .. = presentation, ../.. = drafts, ../../.. = agent_docs, ../../../.. = repo
cd "$ROOT"
source scripts/dev/env.sh

DECK="${1:?Usage: preview.sh DECK.pptx OUT_DIR SLIDE|all …}"
OUT_DIR="${2:?}"
shift 2
if [[ $# -lt 1 ]]; then
  echo "Need slide numbers or 'all'" >&2
  exit 2
fi

PREFIX="${PREFIX:-slide}"
mkdir -p "$OUT_DIR" .cache/tmp .trash
STAMP="$(date +%Y%m%d-%H%M%S)"
TMP=".cache/tmp/pptx_preview_${STAMP}_$$"
mkdir -p "$TMP"
cleanup() {
  if [[ -d "$TMP" ]]; then
    mkdir -p .trash
    mv "$TMP" ".trash/pptx_preview_${STAMP}_$$"
  fi
}
trap cleanup EXIT

ABS_DECK="$(cd "$(dirname "$DECK")" && pwd)/$(basename "$DECK")"
cp -f "$ABS_DECK" "$TMP/deck.pptx"

(
  cd "$TMP"
  # LibreOffice needs a writable user profile outside read-only /run
  export HOME="$PWD/lo_home"
  mkdir -p "$HOME"
  soffice --headless --norestore --nolockcheck --nodefault \
    --convert-to pdf --outdir "$PWD" deck.pptx >/dev/null
  pdftoppm -png -r 120 deck.pdf page
)

mapfile -t PAGES < <(ls "$TMP"/page-*.png 2>/dev/null | sort -V)
if [[ ${#PAGES[@]} -eq 0 ]]; then
  echo "No PNG pages produced" >&2
  ls -la "$TMP" >&2 || true
  exit 1
fi

export_one() {
  local n="$1"
  local src idx
  idx=$((n - 1))
  if [[ $idx -lt 0 || $idx -ge ${#PAGES[@]} ]]; then
    echo "Slide $n out of range (have ${#PAGES[@]})" >&2
    return 1
  fi
  src="${PAGES[$idx]}"
  local dest
  dest="$(printf '%s/%s-%02d.png' "$OUT_DIR" "$PREFIX" "$n")"
  cp -f "$src" "$dest"
  echo "$dest"
}

if [[ "$1" == "all" ]]; then
  for i in $(seq 1 ${#PAGES[@]}); do
    export_one "$i"
  done
else
  for n in "$@"; do
    export_one "$n"
  done
fi
