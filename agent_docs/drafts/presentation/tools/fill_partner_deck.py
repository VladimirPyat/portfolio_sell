#!/usr/bin/env python3
"""Fill reordered talk.pptx (9 slides) from data/presentation.md content."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
TALK = ROOT / "work" / "talk.pptx"
LOGO = ROOT / "assets" / "logo-a-mark-teal.png"
WORDMARK = ROOT / "assets" / "logo-a-wordmark-teal.png"


def set_shape_text(shape, text: str) -> None:
    if not shape.has_text_frame:
        return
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


def texts(slide):
    out = []
    for i, sh in enumerate(slide.shapes):
        if sh.has_text_frame and sh.text_frame.text.strip():
            out.append((i, sh, sh.text_frame.text.strip()))
    return out


def by_contains(slide, needle: str):
    for i, sh, t in texts(slide):
        if needle in t:
            return sh
    return None


def by_exact(slide, needle: str):
    for i, sh, t in texts(slide):
        if t == needle:
            return sh
    return None


def replace_footer_brand(slide) -> None:
    for _, sh, t in texts(slide):
        if "BUSINESS" in t.upper() and "PROPOSAL" in t.upper():
            set_shape_text(sh, "AGENTS LAB")
        elif "FREE POWERPOINT" in t.upper() or "KEYNOTE" in t.upper():
            set_shape_text(sh, "agents-lab.ru")
        elif t.strip().isdigit() and len(t.strip()) <= 2:
            pass  # keep page-ish numbers; will renumber lightly


def fill_title(slide) -> None:
    # Main title + subtitle
    shapes = [(sh, t) for _, sh, t in texts(slide)]
    # largest / first title-like
    if shapes:
        set_shape_text(shapes[0][0], "AGENTS LAB")
    if len(shapes) > 1:
        set_shape_text(
            shapes[1][0],
            "Владимир Пятницкий · AI Engineer\n"
            "ИИ для лидогенерации и удержания на сайте\n"
            "Формат сотрудничества обсудим · контакты в конце",
        )
    # Add logo picture centered-ish upper
    if LOGO.exists():
        # template is huge 26.6" x 15" — place logo near top center
        slide.shapes.add_picture(
            str(LOGO),
            Inches(11.5),
            Inches(2.2),
            width=Inches(3.5),
        )


def fill_funnel_pain(slide) -> None:
    mapping = {
        "AWARENESS": "СНАРУЖИ",
        "INTEREST": "НА САЙТЕ",
        "DECISION": "РАЗРЫВ",
        "ACTION": "НУЖЕН МОСТ",
    }
    for old, new in mapping.items():
        sh = by_exact(slide, old) or by_contains(slide, old)
        if sh:
            set_shape_text(sh, new)
    # body placeholders — assign four descriptions in order of Lobrtis shapes
    bodies = [
        "Заявки в Telegram, на биржах и досках. Ручной разбор, легко пропустить тёплое.",
        "Посетитель не находит ответ; менеджеры на однотипном; бот выдумывает товары.",
        "Дыра между «появился сигнал» и «есть предложение / заявка».",
        "Связка: отбор снаружи + ответы из данных на сайте → диалог.",
    ]
    body_shapes = [sh for _, sh, t in texts(slide) if t.startswith("Lobrtis") or t.startswith("Lorem")]
    for sh, txt in zip(body_shapes, bodies):
        set_shape_text(sh, txt)
    replace_footer_brand(slide)


def fill_gears_products(slide) -> None:
    titles = {
        "01. PROCESS NAME": "01. Сборщик лидов",
        "02. PROCESS NAME": "02. Ассистент сайта",
        "03. PROCESS NAME": "03. Оценка ТЗ",
    }
    for old, new in titles.items():
        sh = by_contains(slide, old)
        if sh:
            set_shape_text(sh, new)
    bodies = [
        "Найти клиента снаружи: парсинг → класс → черновик предложения. Дальше — человек.",
        "Удержать посетителя: KB, tools, путь к заявке. Без сбора контактов в чате.",
        "Общий модуль: в сборщике — на заявках; в ассистенте — tool с другими настройками.",
    ]
    body_shapes = [
        sh
        for _, sh, t in texts(slide)
        if t.startswith("Lobrtis") or t.startswith("Lorem") or "commodo" in t
    ]
    for sh, txt in zip(body_shapes[:3], bodies):
        set_shape_text(sh, txt)
    replace_footer_brand(slide)


def fill_bubbles_scout(slide) -> None:
    titles = ["Парсинг", "Класс", "Предложение", "Человек", "Next", "—"]
    title_shapes = [sh for _, sh, t in texts(slide) if t == "TITLE TEXT"]
    for sh, txt in zip(title_shapes, titles):
        set_shape_text(sh, txt)
    bodies = [
        "Telegram, биржи, доски — открытые источники в таблицу.",
        "Анализ и отсев нецелевого.",
        "Черновик решения по целевым заявкам.",
        "Выход к клиенту с заготовкой.",
        "Авто-диалог бота — пока нет.",
        "",
    ]
    body_shapes = [
        sh for _, sh, t in texts(slide) if t.startswith("Lorem ipsum dolor sit amet, tincidunt")
    ]
    for sh, txt in zip(body_shapes, bodies):
        set_shape_text(sh, txt if txt else " ")
    replace_footer_brand(slide)


def fill_text_assistant(slide) -> None:
    sh = by_contains(slide, "Text page") or by_contains(slide, "Text")
    if sh:
        set_shape_text(sh, "Ассистент сайта")
    cols = [
        sh
        for _, sh, t in texts(slide)
        if t.startswith("Lorem ipsum dolor sit amet, consectetuer")
    ]
    left = (
        "1. Консультация по KB клиента (FAQ, услуги, кейсы).\n\n"
        "2. Tool: оценка ТЗ — тот же движок, что у сборщика, другие настройки.\n\n"
        "3. Tool: поиск по прайсу — модуль готов; на agents-lab выключен (нет каталога)."
    )
    right = (
        "4. Путь к заявке / живому контакту. Чат контакты не собирает.\n\n"
        "Оффер: «демо за вечер» — набросать сценарий под ваши материалы.\n\n"
        "Демо прайса — в кейсах на сайте."
    )
    if len(cols) >= 1:
        set_shape_text(cols[0], left)
    if len(cols) >= 2:
        set_shape_text(cols[1], right)
    replace_footer_brand(slide)


def fill_cards_packages(slide) -> None:
    names = [
        "Пакет A — ассистент",
        "Пакет B — сборщик",
        "Пакет C — связка",
        "Польза ассистента",
        "Польза сборщика",
        "Как внедряем",
    ]
    bodies = [
        "Сайт + KB/tools. Путь к заявке и оценке ТЗ.",
        "Источники → таблица → черновик предложения.",
        "A + B вместе дешевле суммы по отдельности.",
        "Ответы только из данных клиента; меньше рутины и выдумок.",
        "Время на тёплые совпадения, не на скролл лент.",
        "Project-based, кастом под клиента. Без цифр ₽ на слайде.",
    ]
    name_shapes = [sh for _, sh, t in texts(slide) if t.startswith("PROCESS NAME")]
    # order may be 1,2,3,1,2,3
    for sh, name in zip(name_shapes, names):
        set_shape_text(sh, name)
    body_shapes = [sh for _, sh, t in texts(slide) if t.startswith("Adipiscing")]
    for sh, b in zip(body_shapes, bodies):
        set_shape_text(sh, b)
    replace_footer_brand(slide)


def fill_wave_scale(slide) -> None:
    bodies = [
        "Сейчас: кастом-внедрения; партнёру — канал к клиентам.",
        "Playbook: пакеты A/B/C, чеклисты, white-label при необходимости.",
        "Витрина / интеграция в каталоге партнёра + общий пресейл-демо.",
        "Позже SaaS: кабинет и биллинг — после живых внедрений.",
        "Модель (реферал → встраивание) и коммерцию — после вашего рассказа. Пилот: 1 клиент, A/B/C.",
    ]
    body_shapes = [sh for _, sh, t in texts(slide) if t.startswith("Lobrtis")]
    for sh, b in zip(body_shapes, bodies):
        set_shape_text(sh, b)
    replace_footer_brand(slide)


def fill_orbit_roadmap(slide) -> None:
    sh = by_exact(slide, "START")
    if sh:
        set_shape_text(sh, "СЕЙЧАС")
    sh = by_exact(slide, "FINISH")
    if sh:
        set_shape_text(sh, "ДАЛЬШЕ")
    bodies = [
        "Ближний: оценка ТЗ в ассистенте; уведомления о заявках; источники под ниши.",
        "Средний → дальний: авто-квалификация лида; CRM; прайс у клиентов; аналитика; кабинет/SaaS; L1 у партнёра. CRM и авто-диалог — next, не «уже умеем».",
    ]
    body_shapes = [
        sh for _, sh, t in texts(slide) if t.startswith("Dolore") or t.startswith("Lorem")
    ]
    for sh, b in zip(body_shapes, bodies):
        set_shape_text(sh, b)
    replace_footer_brand(slide)


def fill_contact(slide) -> None:
    sh = by_contains(slide, "Contact")
    if sh:
        set_shape_text(sh, "Следующий шаг")
    sh = by_contains(slide, "INFORMATION")
    if sh:
        set_shape_text(
            sh,
            "Пилот A / B / C · критерии на 2–4 недели\n"
            "Условия — после вашего стандарта партнёрства",
        )
    # replace social placeholders with real contacts
    replacements = [
        ("www.fb.com/companyname", "agents-lab.ru"),
        ("@site2max", "t.me/v_pyatnitsky"),
        ("www.googleplus/companyname", "vpyatnitsky@yandex.ru"),
        ("www.youtube/companyname", "vladimir-py.gitverse.site/portfolio/"),
    ]
    for old, new in replacements:
        sh = by_contains(slide, old.strip()) or by_contains(slide, old)
        if sh:
            set_shape_text(sh, new)
    if WORDMARK.exists():
        slide.shapes.add_picture(str(WORDMARK), Inches(14.5), Inches(1.2), width=Inches(9))
    replace_footer_brand(slide)


def main() -> int:
    prs = Presentation(str(TALK))
    assert len(prs.slides) == 9, len(prs.slides)
    fillers = [
        fill_title,
        fill_funnel_pain,
        fill_gears_products,
        fill_bubbles_scout,
        fill_text_assistant,
        fill_cards_packages,
        fill_wave_scale,
        fill_orbit_roadmap,
        fill_contact,
    ]
    for slide, fn in zip(prs.slides, fillers):
        fn(slide)
    prs.save(str(TALK))
    print(f"filled {TALK}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
