#!/usr/bin/env python3
"""Build one-slide font comparison deck for 'Два продукта — одна логика'."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work" / "font-variants.pptx"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

BG = RGBColor(0xF0, 0xF0, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x1C, 0x1D, 0x22)
BODY = RGBColor(0x2F, 0x2F, 0x2F)
TEAL = RGBColor(0x00, 0xA9, 0x9D)
CARD_BORDER = RGBColor(0xDD, 0xDD, 0xDD)
LAVENDER = RGBColor(0xF3, 0xEE, 0xF8)
LAVENDER_BORDER = RGBColor(0x9B, 0x7E, 0xBD)
LABEL_BG = RGBColor(0x1C, 0x1D, 0x22)

# (label, pptx font family name, short vibe note)
VARIANTS = [
    ("A  Noto Sans", "Noto Sans", "сейчас · нейтральный"),
    ("B  Ubuntu", "Ubuntu", "системный · чуть мягче"),
    ("C  Nunito", "Nunito", "круглый · дружелюбный"),
    ("D  Rubik", "Rubik", "геометрия · живой"),
    ("E  Manrope", "Manrope", "современный · спокойный"),
    ("F  Comfortaa", "Comfortaa", "очень мягкий · playful"),
    ("G  Exo 2", "Exo 2", "тех · характерный"),
]


def set_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _run(p, text, font, size, bold=False, color=DARK):
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return run


def add_textbox(slide, x, y, w, h, lines, font, size=22, bold=False, color=DARK, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        _run(p, line, font, size, bold if i == 0 else bold, color)
    return box


def add_card(slide, x, y, w, h, fill=WHITE, border=CARD_BORDER):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.color.rgb = border
    card.line.width = Pt(1.25)
    return card


def make_slide(prs, blank, label: str, font: str, vibe: str) -> None:
    s = prs.slides.add_slide(blank)
    set_bg(s)

    # corner badge so variants are easy to tell apart in a strip of PNGs
    badge = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.6), Inches(0.22), Inches(3.3), Inches(0.72))
    badge.fill.solid()
    badge.fill.fore_color.rgb = LABEL_BG
    badge.line.fill.background()
    add_textbox(s, Inches(9.7), Inches(0.28), Inches(3.1), Inches(0.6), [f"{label}\n{vibe}"], font, size=11, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    add_textbox(s, Inches(0.55), Inches(0.28), Inches(8.8), Inches(0.7), ["Два продукта — одна логика"], font, size=32, bold=True, color=DARK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(0.95), Inches(1.6), Inches(0.07))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()

    trio = [
        ("Сборщик лидов", "Найти клиента снаружи и подготовить почву для предложения.", WHITE, CARD_BORDER),
        ("Общий модуль", "Оценка и разбор ТЗ; единая логика, разные настройки.", LAVENDER, LAVENDER_BORDER),
        ("Ассистент сайта", "Удержать посетителя и довести до заявки или оценки задачи.", WHITE, CARD_BORDER),
    ]
    for i, (title, body, fill, border) in enumerate(trio):
        x = Inches(0.45 + i * 4.25)
        add_card(s, x, Inches(1.35), Inches(4.0), Inches(4.35), fill=fill, border=border)
        add_textbox(s, x + Inches(0.3), Inches(1.7), Inches(3.4), Inches(1.1), [title], font, size=24, bold=True, color=DARK)
        add_textbox(s, x + Inches(0.3), Inches(3.0), Inches(3.4), Inches(2.3), [body], font, size=18, color=BODY)

    add_card(s, Inches(0.45), Inches(5.95), Inches(12.4), Inches(1.1), fill=WHITE, border=CARD_BORDER)
    add_textbox(
        s, Inches(0.75), Inches(6.15), Inches(11.8), Inches(0.7),
        ["Стыкуемые приложения, а не монолит  ·  по отдельности или пакет (вместе дешевле)"],
        font, size=18, bold=True, color=DARK, align=PP_ALIGN.CENTER,
    )


def build() -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]
    for label, font, vibe in VARIANTS:
        make_slide(prs, blank, label, font, vibe)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"saved {OUT} variants={len(VARIANTS)}")


if __name__ == "__main__":
    build()
