#!/usr/bin/python3.11
"""One-off hosting probe (sweb). Upload to public_html/, open over HTTPS, record results, DELETE.

Prints only facts needed for the S0.3 decision: Python version/path, layout, HTTPS flags,
whether the request came via rewrite, client address class, outbound SMTP reachability.
No env dump, no secrets, no file reads outside its own directory.
"""

import ipaddress
import os
import socket
import ssl
import sys
from pathlib import Path

SMTP_HOST = "smtp.yandex.ru"
SMTP_PORTS = (465, 587)
TLS_PORT = 465
TIMEOUT_S = 5


def tcp_check(host, port):
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT_S):
            return "OK"
    except socket.timeout:
        return "TIMEOUT"
    except OSError as exc:
        return "FAIL (%s)" % type(exc).__name__


def tls_check(host, port):
    try:
        context = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=TIMEOUT_S) as raw:
            with context.wrap_socket(raw, server_hostname=host):
                return "OK"
    except socket.timeout:
        return "TIMEOUT"
    except OSError as exc:
        return "FAIL (%s)" % type(exc).__name__


def address_class(value):
    if not value:
        return "missing"
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return "unparsable"
    if ip.is_loopback:
        return "loopback (proxy in front? limits would be shared)"
    if ip.is_private:
        return "private (proxy in front? limits would be shared)"
    return "public"


def forwarded_chain(env):
    raw = env.get("HTTP_X_FORWARDED_FOR", "")
    return [part.strip() for part in raw.split(",") if part.strip()]


def remote_matches_forwarded(env):
    # Compares addresses without printing them: "yes" means the proxy already put the client IP into REMOTE_ADDR.
    chain = forwarded_chain(env)
    if not chain:
        return "-"
    return "yes" if chain[0] == env.get("REMOTE_ADDR", "") else "no"


def main():
    here = Path(__file__).resolve().parent
    env = os.environ
    request_uri = env.get("REQUEST_URI", "")
    lines = [
        "agents-lab probe",
        "python_version: %s" % sys.version.split()[0],
        "python_executable: %s" % sys.executable,
        "python_ok_for_handler (>=3.11): %s" % ("yes" if sys.version_info >= (3, 11) else "NO"),
        "openssl: %s" % ssl.OPENSSL_VERSION,
        "script_dir: %s" % here,
        "lead_app_dir_exists (../lead_app): %s" % (here.parent / "lead_app").is_dir(),
        "HTTPS: %s" % (env.get("HTTPS") or "-"),
        "REQUEST_SCHEME: %s" % (env.get("REQUEST_SCHEME") or "-"),
        "SERVER_PORT: %s" % (env.get("SERVER_PORT") or "-"),
        "X-Forwarded-Proto: %s" % (env.get("HTTP_X_FORWARDED_PROTO") or "-"),
        "via_rewrite (/probe without .cgi): %s" % ("yes" if request_uri.split("?")[0].rstrip("/").endswith("/probe") else "no"),
        "REMOTE_ADDR class: %s" % address_class(env.get("REMOTE_ADDR", "")),
        "X-Forwarded-For present: %s" % ("yes" if env.get("HTTP_X_FORWARDED_FOR") else "no"),
        "X-Forwarded-For entries: %d" % len(forwarded_chain(env)),
        "REMOTE_ADDR equals first X-Forwarded-For: %s" % remote_matches_forwarded(env),
    ]
    for port in SMTP_PORTS:
        lines.append("tcp %s:%d: %s" % (SMTP_HOST, port, tcp_check(SMTP_HOST, port)))
    lines.append("tls %s:%d: %s" % (SMTP_HOST, TLS_PORT, tls_check(SMTP_HOST, TLS_PORT)))
    lines.append("REMINDER: delete probe.cgi from public_html after recording the results.")
    body = "\n".join(lines) + "\n"
    sys.stdout.write("Content-Type: text/plain; charset=utf-8\r\nCache-Control: no-store\r\n\r\n")
    sys.stdout.write(body)


main()
