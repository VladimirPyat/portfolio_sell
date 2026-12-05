#!/usr/bin/env bash
# Build the sweb.ru upload bundle (file-manager upload, no git on the hosting).
#   data/tmp/sweb_bundle/public_html/  = ai_landing/* + lead.cgi + .htaccess [+ probe.cgi]
#   data/tmp/sweb_bundle/lead_app/     = lead_handler/ + lead_config.json + env.example.txt
#   data/tmp/sweb_bundle.zip           = both folders, extract inside the site folder
# Never copies any .env file or state/ dir. See manuals/deploy.md.
#
# Usage: scripts/deploy/build_sweb_bundle.sh [--noindex] [--probe] [--python /usr/bin/python3.11]
#                                            [--api-base https://api.<domain>]
# --api-base: chat API URL written into public_html/js/config.js (https:// required unless --noindex).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=../dev/env.sh
source "${ROOT}/scripts/dev/env.sh"
cd "${ROOT}"

NOINDEX=0
PROBE=0
PY_SHEBANG="/usr/bin/python3.11"
API_BASE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --noindex) NOINDEX=1; shift ;;
    --probe) PROBE=1; shift ;;
    --python)
      [[ $# -ge 2 ]] || { echo "--python needs a path" >&2; exit 2; }
      PY_SHEBANG="$2"; shift 2 ;;
    --api-base)
      [[ $# -ge 2 ]] || { echo "--api-base needs a URL" >&2; exit 2; }
      API_BASE="${2%/}"; shift 2 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "${API_BASE}" ]]; then
  # Scheme + host[:port][/path]; no quotes or spaces (value is written into a JS string).
  if [[ ! "${API_BASE}" =~ ^https?://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._~/-]*)?$ ]]; then
    echo "--api-base: not a plain http(s) URL: ${API_BASE}" >&2; exit 2
  fi
  if [[ "${NOINDEX}" -eq 0 && "${API_BASE}" != https://* ]]; then
    echo "--api-base must be https:// for an indexed (prod) bundle; use --noindex for dev" >&2; exit 2
  fi
fi

LANDING="ai_landing"
SWEB="deploy/sweb"
OUT="data/tmp/sweb_bundle"
ZIP="data/tmp/sweb_bundle.zip"

[[ -d "${LANDING}" ]] || { echo "missing ${LANDING}/" >&2; exit 1; }
[[ -d "${SWEB}/lead_handler" ]] || { echo "missing ${SWEB}/lead_handler/" >&2; exit 1; }

# Old bundle → .trash (no rm).
STAMP="$(date +%Y%m%d-%H%M%S)"
mkdir -p .trash data/tmp
for old in "${OUT}" "${ZIP}"; do
  if [[ -e "${old}" ]]; then
    mv "${old}" ".trash/$(basename "${old}").${STAMP}"
  fi
done

mkdir -p "${OUT}/public_html" "${OUT}/lead_app"

# Copy a tree without env files, VCS dirs, caches or runtime state.
copy_tree() {
  local src="$1" dst="$2"
  tar -C "${src}" \
    --exclude='.env' --exclude='.env.*' --exclude='*.env' \
    --exclude='.git' --exclude='.DS_Store' \
    --exclude='__pycache__' --exclude='*.pyc' \
    --exclude='state' \
    -cf - . | tar -C "${dst}" -xf -
}

# Write a CGI script with the chosen shebang and LF endings, mode 755.
write_cgi() {
  local src="$1" dst="$2"
  { printf '#!%s\n' "${PY_SHEBANG}"; tail -n +2 "${src}"; } | tr -d '\r' > "${dst}"
  chmod 755 "${dst}"
}

# --- public_html ---
copy_tree "${LANDING}" "${OUT}/public_html"
write_cgi "${SWEB}/public_html/lead.cgi" "${OUT}/public_html/lead.cgi"
tr -d '\r' < "${SWEB}/public_html/.htaccess" > "${OUT}/public_html/.htaccess"

CONFIG_JS="${OUT}/public_html/js/config.js"
if [[ -n "${API_BASE}" ]]; then
  sed -i -E "s|apiBase: \"[^\"]*\"|apiBase: \"${API_BASE}\"|" "${CONFIG_JS}"
  grep -q "apiBase: \"${API_BASE}\"" "${CONFIG_JS}" \
    || { echo "ERROR: failed to set apiBase in ${CONFIG_JS}" >&2; exit 1; }
  if grep -q 'estimateBase:' "${CONFIG_JS}"; then
    sed -i -E "s|estimateBase: \"[^\"]*\"|estimateBase: \"${API_BASE}\"|" "${CONFIG_JS}"
    grep -q "estimateBase: \"${API_BASE}\"" "${CONFIG_JS}" \
      || { echo "ERROR: failed to set estimateBase in ${CONFIG_JS}" >&2; exit 1; }
  fi
fi
API_BASE_SHOWN="$(grep -oE 'apiBase: "[^"]*"' "${CONFIG_JS}" | head -n 1 || true)"

if [[ "${PROBE}" -eq 1 ]]; then
  write_cgi "${SWEB}/probe/probe.cgi" "${OUT}/public_html/probe.cgi"
  cat >> "${OUT}/public_html/.htaccess" <<'HTACCESS'

# Probe only (S0.3): /probe -> probe.cgi checks mod_rewrite. Delete probe.cgi after the probe.
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteRule ^probe/?$ probe.cgi [L]
</IfModule>
HTACCESS
fi

if [[ "${NOINDEX}" -eq 1 ]]; then
  printf 'User-agent: *\nDisallow: /\n' > "${OUT}/public_html/robots.txt"
  cat >> "${OUT}/public_html/.htaccess" <<'HTACCESS'

# Tech domain / pre-launch: keep the whole site out of search engines.
<IfModule mod_headers.c>
  Header set X-Robots-Tag "noindex, nofollow"
</IfModule>
HTACCESS
fi

# --- lead_app (outside webroot) ---
mkdir -p "${OUT}/lead_app/lead_handler"
copy_tree "${SWEB}/lead_handler" "${OUT}/lead_app/lead_handler"
cp "${SWEB}/lead_config.json" "${OUT}/lead_app/lead_config.json"
cp "${SWEB}/.env.example" "${OUT}/lead_app/env.example.txt"
# Defence in depth if lead_app ever lands inside the webroot by mistake.
cat > "${OUT}/lead_app/.htaccess" <<'HTACCESS'
<IfModule mod_authz_core.c>
  Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
  Order allow,deny
  Deny from all
</IfModule>
HTACCESS

# --- safety net: nothing secret or runtime in the bundle ---
forbidden="$(find "${OUT}" \( -name '.env' -o -name '.env.*' -o -name 'state' \
  -o -name '__pycache__' \) -print)"
if [[ -n "${forbidden}" ]]; then
  echo "ERROR: forbidden file in bundle:" >&2
  echo "${forbidden}" >&2
  exit 1
fi

# --- zip ---
(cd "${OUT}" && uv run --locked python -m zipfile -c "../$(basename "${ZIP}")" public_html lead_app)

echo "Bundle: ${OUT}/"
echo "Zip:    ${ZIP}"
echo "Shebang: #!${PY_SHEBANG}   noindex: ${NOINDEX}   probe: ${PROBE}"
echo "Chat API (js/config.js): ${API_BASE_SHOWN}$([[ -z "${API_BASE}" ]] && echo '   (repo default)')"
cat <<'NEXT'

Next steps (details: manuals/deploy.md):
  1. sweb panel → File manager → site folder agents-lab_ru/ → upload sweb_bundle.zip → extract.
  2. chmod 755 public_html/lead.cgi (and probe.cgi if present).
  3. Create lead_app/.env from lead_app/env.example.txt (APP_ENV=prod, app password), chmod 600.
  4. Open https://<domain>/lead.html, send a test lead, check the mailbox.
  5. Probe bundle: open /probe.cgi and /probe, record results, then DELETE probe.cgi.
NEXT
