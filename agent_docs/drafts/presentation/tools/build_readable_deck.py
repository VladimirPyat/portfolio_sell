#!/usr/bin/env python3
"""Build a readable 16:9 partner deck (Noto Sans, large type, card layouts)."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work" / "talk.pptx"
LOGO = ROOT / "assets" / "logo-a-mark-teal.png"
WM = ROOT / "assets" / "logo-a-wordmark-teal.png"

# Standard widescreen
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

FONT = "Noto Sans"
BG = RGBColor(0xF0, 0xF0, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x1C, 0x1D, 0x22)
BODY = RGBColor(0x2F, 0x2F, 0x2F)
MUTED = RGBColor(0x4A, 0x4A, 0x4A)
TEAL = RGBColor(0x00, 0xA9, 0x9D)
TEAL_SOFT = RGBColor(0xE6, 0xF7, 0xF5)
CARD_BORDER = RGBColor(0xDD, 0xDD, 0xDD)
LAVENDER = RGBColor(0xF3, 0xEE, 0xF8)
LAVENDER_BORDER = RGBColor(0x9B, 0x7E, 0xBD)


def set_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _run(p, text, size, bold=False, color=DARK):
    run = p.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return run


def add_textbox(slide, x, y, w, h, lines, size=22, bold=False, color=DARK, align=PP_ALIGN.LEFT, size_first=None):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        sz = size_first if (i == 0 and size_first) else size
        b = bold if i == 0 or bold else bold
        # allow per-line tuple (text, size, bold, color)
        if isinstance(line, tuple):
            text, sz, b, col = line
            _run(p, text, sz, b, col)
        else:
            _run(p, line, sz, b if i == 0 else False, color)
    return box


def add_title(slide, text: str) -> None:
    add_textbox(slide, Inches(0.55), Inches(0.28), Inches(12.2), Inches(0.7), [text], size=32, bold=True, color=DARK)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(0.95), Inches(1.6), Inches(0.07))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()


def add_card(slide, x, y, w, h, fill=WHITE, border=CARD_BORDER):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.color.rgb = border
    card.line.width = Pt(1.25)
    return card


def build() -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]  # blank

    # ----- 1 Title -----
    s = prs.slides.add_slide(blank)
    set_bg(s)
    if LOGO.exists():
        s.shapes.add_picture(str(LOGO), Inches(5.75), Inches(0.9), width=Inches(1.8))
    add_textbox(s, Inches(0.8), Inches(2.9), Inches(11.7), Inches(1.0), ["AGENTS LAB"], size=48, bold=True, color=DARK, align=PP_ALIGN.CENTER)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(5.7), Inches(3.95), Inches(1.9), Inches(0.07))
    bar.fill.solid(); bar.fill.fore_color.rgb = TEAL; bar.line.fill.background()
    add_textbox(
        s, Inches(1.2), Inches(4.3), Inches(10.9), Inches(2.2),
        [
            "Владимир Пятницкий  ·  AI Engineer  ·  финалист хакатонов",
            "ИИ для лидогенерации и удержания на сайте  ·  agents-lab.ru",
            "Ищем формат сотрудничества  ·  контакты в конце",
        ],
        size=18, color=MUTED, align=PP_ALIGN.CENTER,
    )

    # ----- 2 Pain -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Боль клиента")
    cards = [
        ("Снаружи", "Заявки в Telegram, на биржах и досках.\nРучной разбор долгий — тёплые совпадения теряются."),
        ("На сайте", "Нет ответа в прайсе / FAQ; менеджеры на однотипном.\n«Умный» бот выдумывает товары."),
    ]
    for i, (title, body) in enumerate(cards):
        x = Inches(0.55 + i * 6.35)
        add_card(s, x, Inches(1.35), Inches(6.0), Inches(4.3))
        add_textbox(s, x + Inches(0.35), Inches(1.6), Inches(5.3), Inches(0.55), [title], size=26, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.35), Inches(2.4), Inches(5.3), Inches(2.8), body.split("\n"), size=20, color=BODY)
    add_card(s, Inches(0.55), Inches(5.9), Inches(12.25), Inches(1.15), fill=TEAL_SOFT, border=TEAL)
    add_textbox(
        s, Inches(0.85), Inches(6.1), Inches(11.7), Inches(0.8),
        ["Итог: дыра между «появился сигнал» и «есть предложение / заявка»."],
        size=20, bold=True, color=DARK,
    )

    # ----- 3 Market gap -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Рынок: лоскуты или завод")
    add_textbox(
        s, Inches(0.55), Inches(1.15), Inches(12.2), Inches(0.45),
        ["Почему текущие решения не закрывают потребность SMB"],
        size=16, color=MUTED,
    )
    market = [
        (
            "Узкие инструменты",
            "Парсеры · конструкторы ботов · IDP",
            [
                "Сборка 3–4 сервисов своими силами",
                "Нет единой проверки качества цепочки",
                "При сбое — кто виноват: парсер или LLM?",
            ],
        ),
        (
            "Экосистемные гиганты",
            "Сбер · Яндекс · МТС и др.",
            [
                "Заточены под корпорации и крупные бюджеты",
                "Вендор-лок: инфраструктура и модели",
                "Внедрение месяцами — бюрократия и кастом",
            ],
        ),
    ]
    for i, (title, examples, bullets) in enumerate(market):
        x = Inches(0.45 + i * 6.4)
        add_card(s, x, Inches(1.7), Inches(6.1), Inches(3.9))
        add_textbox(s, x + Inches(0.3), Inches(1.9), Inches(5.5), Inches(0.5), [title], size=22, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.3), Inches(2.45), Inches(5.5), Inches(0.45), [examples], size=15, color=MUTED)
        add_textbox(
            s, x + Inches(0.3), Inches(3.1), Inches(5.5), Inches(2.2),
            [f"•  {b}" for b in bullets],
            size=17, color=BODY,
        )
    add_card(s, Inches(0.45), Inches(5.85), Inches(12.4), Inches(1.25), fill=TEAL_SOFT, border=TEAL)
    add_textbox(
        s, Inches(0.75), Inches(6.05), Inches(11.8), Inches(0.95),
        [
            "Вывод: SMB не хватает гибкого, но целостного решения —",
            "результат «из коробки», без покупки целого завода.",
        ],
        size=18, bold=True, color=DARK,
    )

    # ----- 4 Two products (user reference scale) -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Два продукта — одна логика")
    trio = [
        ("Сборщик лидов", "Найти клиента снаружи и подготовить почву для предложения.", WHITE, CARD_BORDER),
        ("Общий модуль", "Оценка и разбор ТЗ; единая логика, разные настройки.", LAVENDER, LAVENDER_BORDER),
        ("Ассистент сайта", "Удержать посетителя и довести до заявки или оценки задачи.", WHITE, CARD_BORDER),
    ]
    for i, (title, body, fill, border) in enumerate(trio):
        x = Inches(0.45 + i * 4.25)
        add_card(s, x, Inches(1.35), Inches(4.0), Inches(4.35), fill=fill, border=border)
        add_textbox(s, x + Inches(0.3), Inches(1.7), Inches(3.4), Inches(1.1), [title], size=24, bold=True, color=DARK)
        add_textbox(s, x + Inches(0.3), Inches(3.0), Inches(3.4), Inches(2.3), [body], size=18, color=BODY)
    add_card(s, Inches(0.45), Inches(5.95), Inches(12.4), Inches(1.1), fill=WHITE, border=CARD_BORDER)
    add_textbox(
        s, Inches(0.75), Inches(6.15), Inches(11.8), Inches(0.7),
        ["Стыкуемые приложения, а не монолит  ·  по отдельности или пакет (вместе дешевле)"],
        size=18, bold=True, color=DARK, align=PP_ALIGN.CENTER,
    )

    # ----- 4 Scout chain -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Сборщик лидов — цепочка")
    steps = [
        ("1", "Парсинг", "Telegram, биржи, доски → таблица"),
        ("2", "Класс", "Анализ и отсев нецелевого"),
        ("3", "Предложение", "Черновик по целевым заявкам"),
        ("4", "Человек", "Выход к клиенту с заготовкой"),
    ]
    for i, (num, title, body) in enumerate(steps):
        x = Inches(0.4 + i * 3.2)
        add_card(s, x, Inches(1.4), Inches(3.0), Inches(4.2))
        add_textbox(s, x + Inches(0.25), Inches(1.65), Inches(2.5), Inches(0.55), [num], size=28, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.25), Inches(2.4), Inches(2.5), Inches(0.7), [title], size=22, bold=True, color=DARK)
        add_textbox(s, x + Inches(0.25), Inches(3.3), Inches(2.5), Inches(1.8), [body], size=17, color=BODY)
    add_textbox(
        s, Inches(0.55), Inches(5.95), Inches(12.2), Inches(1.0),
        ["Пока нет: автоматический диалог бота с заказчиком по найденному лиду (next)."],
        size=18, bold=True, color=MUTED,
    )

    # ----- 5 Assistant -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Ассистент сайта — tools")
    items = [
        ("KB", "Консультация по FAQ, услугам, кейсам клиента"),
        ("Оценка ТЗ", "Тот же движок, что у сборщика — другие настройки"),
        ("Прайс", "Модуль готов; на agents-lab выключен (нет каталога). Демо в кейсах"),
        ("Заявка", "Путь к форме / контакту. Чат контакты не собирает"),
    ]
    for i, (title, body) in enumerate(items):
        y = Inches(1.3 + i * 1.25)
        add_card(s, Inches(0.55), y, Inches(12.25), Inches(1.1))
        add_textbox(s, Inches(0.85), y + Inches(0.15), Inches(2.8), Inches(0.8), [title], size=22, bold=True, color=TEAL)
        add_textbox(s, Inches(3.8), y + Inches(0.25), Inches(8.6), Inches(0.7), [body], size=18, color=BODY)
    add_textbox(
        s, Inches(0.55), Inches(6.5), Inches(12.2), Inches(0.6),
        ["Оффер: «демо за вечер» — набросать сценарий под материалы клиента."],
        size=18, bold=True, color=DARK,
    )

    # ----- 6 Packages -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Польза и упаковка")
    packs = [
        ("Пакет A", "Ассистент", "Сайт + KB/tools.\nПуть к заявке и оценке ТЗ."),
        ("Пакет B", "Сборщик", "Источники → таблица →\nчерновик предложения."),
        ("Пакет C", "Связка", "A + B вместе.\nДешевле суммы по отдельности."),
    ]
    for i, (tag, title, body) in enumerate(packs):
        x = Inches(0.45 + i * 4.25)
        fill = TEAL_SOFT if i == 2 else WHITE
        border = TEAL if i == 2 else CARD_BORDER
        add_card(s, x, Inches(1.35), Inches(4.0), Inches(4.5), fill=fill, border=border)
        add_textbox(s, x + Inches(0.3), Inches(1.6), Inches(3.4), Inches(0.5), [tag], size=16, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.3), Inches(2.2), Inches(3.4), Inches(0.7), [title], size=26, bold=True, color=DARK)
        add_textbox(s, x + Inches(0.3), Inches(3.2), Inches(3.4), Inches(2.2), body.split("\n"), size=18, color=BODY)
    add_textbox(
        s, Inches(0.55), Inches(6.2), Inches(12.2), Inches(0.8),
        ["Сейчас: project-based, кастом под клиента. Цифры ₽ на слайде не фиксируем."],
        size=18, bold=True, color=MUTED,
    )

    # ----- 7 Scale + partnership -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Масштаб и партнёрство")
    steps = [
        ("1", "Сейчас", "Кастом-внедрения.\nПартнёру — канал к клиентам."),
        ("2", "Playbook", "Пакеты A/B/C, чеклисты,\nwhite-label при необходимости."),
        ("3", "Витрина", "Каталог партнёра +\nобщий пресейл-демо."),
        ("4", "SaaS позже", "Кабинет / биллинг —\nпосле живых внедрений."),
    ]
    for i, (num, title, body) in enumerate(steps):
        x = Inches(0.4 + i * 3.2)
        add_card(s, x, Inches(1.35), Inches(3.0), Inches(3.9))
        add_textbox(s, x + Inches(0.25), Inches(1.55), Inches(2.5), Inches(0.5), [num], size=26, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.25), Inches(2.2), Inches(2.5), Inches(0.6), [title], size=20, bold=True, color=DARK)
        add_textbox(s, x + Inches(0.25), Inches(3.0), Inches(2.5), Inches(1.8), body.split("\n"), size=16, color=BODY)
    add_card(s, Inches(0.4), Inches(5.55), Inches(12.5), Inches(1.5), fill=TEAL_SOFT, border=TEAL)
    add_textbox(
        s, Inches(0.7), Inches(5.75), Inches(12.0), Inches(1.2),
        [
            "Я — продукт и delivery. Вы — канал и уровень интеграции на старте.",
            "Модель (реферал → встраивание) и коммерцию обсудим после вашего рассказа. Пилот: 1 клиент, A/B/C.",
        ],
        size=16, bold=True, color=DARK,
    )

    # ----- 8 Roadmap -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Roadmap продукта")
    cols = [
        ("Ближний", "Оценка ТЗ в ассистенте до конца\nУведомления о новых заявках\nИсточники под ниши"),
        ("Средний", "Авто-квалификация лида\nCRM (Bitrix / amo…)\nПрайс у клиентов\nАналитика воронки"),
        ("Дальний", "Кабинет / SaaS-обёртка\nМаршрутизация сценариев\nL1-саппорт у партнёра"),
    ]
    for i, (title, body) in enumerate(cols):
        x = Inches(0.45 + i * 4.25)
        add_card(s, x, Inches(1.35), Inches(4.0), Inches(4.7))
        add_textbox(s, x + Inches(0.3), Inches(1.6), Inches(3.4), Inches(0.7), [title], size=24, bold=True, color=TEAL)
        add_textbox(s, x + Inches(0.3), Inches(2.5), Inches(3.4), Inches(3.2), body.split("\n"), size=17, color=BODY)
    add_textbox(
        s, Inches(0.55), Inches(6.35), Inches(12.2), Inches(0.7),
        ["CRM и авто-диалог — в среднем контуре, не «уже умеем»."],
        size=17, bold=True, color=MUTED,
    )

    # ----- 9 Next + contacts -----
    s = prs.slides.add_slide(blank); set_bg(s)
    add_title(s, "Следующий шаг")
    add_textbox(
        s, Inches(0.55), Inches(1.25), Inches(7.5), Inches(1.3),
        [
            "Пилот A / B / C · критерии успеха на 2–4 недели",
            "Условия — после вашего стандарта партнёрства",
        ],
        size=18, color=BODY,
    )
    contacts = [
        ("Сайт", "agents-lab.ru"),
        ("Telegram", "t.me/v_pyatnitsky"),
        ("Email", "vpyatnitsky@yandex.ru"),
        ("Портфолио", "vladimir-py.gitverse.site/portfolio/"),
    ]
    for i, (label, value) in enumerate(contacts):
        y = Inches(2.8 + i * 0.9)
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.55), y + Inches(0.2), Inches(0.28), Inches(0.28))
        dot.fill.solid(); dot.fill.fore_color.rgb = TEAL; dot.line.fill.background()
        add_textbox(s, Inches(1.05), y, Inches(7.5), Inches(0.35), [label], size=14, bold=True, color=TEAL)
        add_textbox(s, Inches(1.05), y + Inches(0.32), Inches(7.5), Inches(0.45), [value], size=22, bold=True, color=DARK)
    if WM.exists():
        s.shapes.add_picture(str(WM), Inches(8.3), Inches(4.6), width=Inches(4.6))
    elif LOGO.exists():
        s.shapes.add_picture(str(LOGO), Inches(10.2), Inches(4.8), width=Inches(2.2))
    add_textbox(
        s, Inches(8.3), Inches(2.9), Inches(4.6), Inches(1.4),
        ["Владимир Пятницкий", "AI Engineer · самозанятый", "чеки юрлицам"],
        size=16, color=MUTED,
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print(f"saved {OUT} slides={len(prs.slides)} size={prs.slide_width.inches:.3f}x{prs.slide_height.inches:.3f}in")


if __name__ == "__main__":
    build()
