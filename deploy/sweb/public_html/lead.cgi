#!/usr/bin/python3.11
"""CGI entry for the lead form (sweb). Handler code lives in ../lead_app (outside webroot)."""

import sys
from pathlib import Path


def _app_dir():
    here = Path(__file__)
    for base in (here.resolve().parent, here.absolute().parent):
        candidate = base.parent / "lead_app"
        if candidate.is_dir():
            return candidate
    return here.resolve().parent.parent / "lead_app"


def main():
    sys.path.insert(0, str(_app_dir()))
    try:
        from wsgiref.handlers import CGIHandler

        from lead_handler.app import create_app
    except Exception as exc:  # any import failure must still produce a valid CGI response
        sys.stderr.write("lead.cgi: import failed (%s)\n" % type(exc).__name__)
        sys.stdout.write(
            "Status: 503 Service Unavailable\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            '{"ok": false, "error": "unavailable"}'
        )
        return
    CGIHandler().run(create_app())


main()
