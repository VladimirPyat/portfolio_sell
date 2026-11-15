#!/usr/bin/env python3
"""Dump slide texts from a PPTX (stdlib + python-pptx)."""
from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} DECK.pptx [slide_num…]", file=sys.stderr)
        return 2
    path = sys.argv[1]
    only = {int(x) for x in sys.argv[2:]} if len(sys.argv) > 2 else None

    from pptx import Presentation

    prs = Presentation(path)
    print(f"slides: {len(prs.slides)}  size_emu: {prs.slide_width}x{prs.slide_height}")
    for i, slide in enumerate(prs.slides, start=1):
        if only is not None and i not in only:
            continue
        print(f"\n=== slide {i} ===")
        for si, shape in enumerate(slide.shapes):
            name = shape.name
            if shape.has_text_frame:
                text = shape.text_frame.text.strip()
                if text:
                    print(f"[{si}] {name}: {text[:200]!r}")
            elif shape.shape_type is not None:
                print(f"[{si}] {name}: <{shape.shape_type}>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
