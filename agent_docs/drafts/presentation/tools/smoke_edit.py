#!/usr/bin/env python3
"""Smoke-test edits on work/talk.pptx (template copy)."""
from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt


def set_shape_text(shape, text: str) -> None:
    """Replace all paragraph/run text (avoids leftover runs like 'PROPOSAL')."""
    tf = shape.text_frame
    first = True
    for p in tf.paragraphs:
        if first:
            if p.runs:
                p.runs[0].text = text
                for r in p.runs[1:]:
                    r.text = ""
            else:
                p.text = text
            first = False
        else:
            for r in p.runs:
                r.text = ""


def delete_slide(prs: Presentation, index_zero: int) -> None:
    sld_id_lst = prs.slides._sldIdLst  # noqa: SLF001
    sld_id = list(sld_id_lst)[index_zero]
    r_id = sld_id.get(qn("r:id"))
    prs.part.drop_rel(r_id)
    sld_id_lst.remove(sld_id)


def main() -> int:
    deck = Path(sys.argv[1] if len(sys.argv) > 1 else "agent_docs/drafts/presentation/work/talk.pptx")
    prs = Presentation(str(deck))
    print(f"before: {len(prs.slides)} slides")

    # 1) Rewrite title-ish text on slide 1 (clear leftover runs)
    slide1 = prs.slides[0]
    changed = False
    for shape in slide1.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            set_shape_text(shape, "Agents Lab — smoke test")
            changed = True
            break
    print(f"slide1 text rewrite: {changed}")

    # 2) Delete last slide ("Thank you!")
    last = len(prs.slides) - 1
    delete_slide(prs, last)
    print(f"after delete last: {len(prs.slides)} slides")

    # 3) Append a simple new slide with a text box
    layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    new = prs.slides.add_slide(layout)
    box = new.shapes.add_textbox(Inches(0.8), Inches(2.5), Inches(11), Inches(1.5))
    tf = box.text_frame
    tf.text = "Новый слайд: тест добавления"
    if tf.paragraphs[0].runs:
        tf.paragraphs[0].runs[0].font.size = Pt(28)
    print(f"after add: {len(prs.slides)} slides")

    prs.save(str(deck))
    print(f"saved {deck}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
