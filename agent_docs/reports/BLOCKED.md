# BLOCKED

## API-001 — Production proxy / IP topology (CR-001)

**Status:** blocked on owner decision  
**Date:** 2026-11-15  
**Branch:** `fix/cr001-llm-api`

### What is already implemented (safe hooks)

- `ip.source: trusted_proxy` requires a non-empty `ip.trusted_proxies` list (fail-fast at config load).
- Spoofed forwarded headers from untrusted peers are ignored (`tests/unit/test_client_ip.py`).
- Local launch remains one worker + `--no-access-log` (`scripts/dev/run.sh`).
- Tracked `prod` still uses `ip.source: direct` and logs `ip_topology_unset` at profile load.
- `manuals/architecture.md` distinguishes implemented local bind from planned EU reverse-proxy deploy.

### What the owner must decide

1. Production reverse-proxy stack (Caddy in Docker vs host nginx vs other) and whether tracked `Dockerfile` / `Caddyfile` / `compose` land in-repo.
2. Exact trusted proxy CIDR(s) for `config/app.yaml` `prod.ip.trusted_proxies`.
3. Confirm proxy access logs omit raw client IP (format without `$remote_addr` / equivalent).

Until then: do **not** invent a production host topology in tracked deploy artifacts. After the decision, set `prod.ip.source: trusted_proxy`, fill `trusted_proxies`, add deploy artifacts, and extend chain tests.
