#!/usr/bin/env python3
"""Deterministic plain-text КП from KpDocument JSON. No LLM."""

from __future__ import annotations

import json
import sys
from pathlib import Path

STAGE_LABEL = {
    "mvp": "MVP",
    "demo": "Тестовый показ",
    "handover": "Полная передача",
}

BANNER_COMPLEX = (
    "Сложные условия. По формулировке ТЗ автоматической оценки недостаточно, "
    "чтобы фиксировать цену и стек: нужна консультация с инженером. "
    "Ниже — предварительный ориентир, не оферта."
)

DISCLAIMER_STANDARD = (
    "КП не является офертой и служит для предварительной оценки. "
    "Итоговую стоимость, состав работ и график утверждает исполнитель после уточнения вводных."
)

DISCLAIMER_COMPLEX = (
    "КП не является офертой и служит для предварительной оценки. "
    "При сложных условиях цифры и стек подлежат ревью инженером; "
    "итоговую стоимость и график утверждает исполнитель."
)


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {x}" for x in items)


def _contacts_line(c: dict) -> str:
    return (
        f"**{c['brand']} · {c['year']}**  \n"
        f"Email: [{c['email']}](mailto:{c['email']}) · "
        f"Telegram: [{c['telegram_label']}]({c['telegram']})"
    )


def _footer_contacts(c: dict) -> str:
    return (
        f"**{c['brand']} · {c['year']}** · "
        f"[{c['email']}](mailto:{c['email']}) · "
        f"[{c['telegram_label']}]({c['telegram']})"
    )


def render(doc: dict) -> str:
    c = doc["contacts"]
    parts: list[str] = []

    title = f"# КП на разработку {doc['title_subject']}"
    if doc.get("price_is_orient_only"):
        title += " (ориентир)"
    parts.append(title)
    parts.append("")
    parts.append(_contacts_line(c))
    parts.append("")

    if doc["mode"] == "complex_conditions":
        parts.append(f"> **{BANNER_COMPLEX}**")
        parts.append("")

    if doc.get("work_order"):
        parts.append("## 0. Порядок работ относительно ТЗ")
        parts.append("")
        parts.append(_bullets(doc["work_order"]))
        parts.append("")

    if doc.get("extra_checks"):
        parts.append("### Дополнительные проверки")
        parts.append("")
        parts.append(_bullets(doc["extra_checks"]))
        parts.append("")

    parts.append("## 1. Вход и результат (по ТЗ)")
    parts.append("")
    parts.append("**Вход**")
    parts.append(_bullets(doc["inputs"]))
    parts.append("")
    parts.append("**Результат**")
    parts.append(_bullets(doc["outputs"]))
    parts.append("")

    if doc.get("proposals"):
        parts.append("### 1.1. Уточнения — предложения")
        parts.append("")
        parts.append("| Тема | Предложение |")
        parts.append("|---|---|")
        for p in doc["proposals"]:
            parts.append(f"| {p['topic']} | {p['proposal']} |")
        parts.append("")

    if doc.get("variants"):
        parts.append("### 1.1. Варианты")
        parts.append("")
        parts.append("| Вариант | Суть | Заметка |")
        parts.append("|---|---|---|")
        for v in doc["variants"]:
            vid = v["id"]
            if v.get("preferred"):
                vid = f"{vid} (предпочтителен)"
            parts.append(f"| {vid} | {v['summary']} | {v.get('note') or '—'} |")
        parts.append("")

    parts.append("## 2. Примерный стек")
    parts.append("")
    has_alt = any(r.get("choice_alt") for r in doc["stack"])
    if has_alt:
        parts.append("| Слой | Выбор | Альтернатива |")
        parts.append("|---|---|---|")
        for r in doc["stack"]:
            alt = r.get("choice_alt") or "—"
            parts.append(f"| {r['layer']} | {r['choice']} | {alt} |")
    else:
        parts.append("| Слой | Решение |")
        parts.append("|---|---|")
        for r in doc["stack"]:
            parts.append(f"| {r['layer']} | {r['choice']} |")
    parts.append("")

    parts.append("## 3. Этапы, срок и стоимость")
    parts.append("")
    parts.append("| Этап | Что получает заказчик |")
    parts.append("|---|---|")
    for s in doc["stages"]:
        label = STAGE_LABEL.get(s["key"], s["key"])
        parts.append(f"| **{label}** | {s['deliverable']} |")
    parts.append("")

    orient = f"**Ориентир:** срок **{doc['term_ru']}** · стоимость **{doc['price_ru']}**."
    if doc.get("price_is_orient_only"):
        orient += " Цифры не фиксируем до консультации."
    parts.append(orient)
    parts.append("")

    if doc.get("optional_after_mvp"):
        parts.append(_bullets(doc["optional_after_mvp"]))
        parts.append("")

    if doc.get("runtime_excluded"):
        parts.append(
            "**Не входит в нашу цену:** " + "; ".join(doc["runtime_excluded"]) + "."
        )
        parts.append("")

    if doc.get("risks"):
        parts.append("## 4. Риски и как закрываем")
        parts.append("")
        parts.append("| Риск | Откуда в ТЗ | Что делаем |")
        parts.append("|---|---|---|")
        for r in doc["risks"]:
            parts.append(f"| **{r['title']}** | {r['evidence']} | {r['action']} |")
        parts.append("")

    if doc.get("arch_questions") or doc.get("materials"):
        parts.append("## 5. Вопросы и исходные данные")
        parts.append("")
        if doc.get("arch_questions"):
            parts.append("### 5.1. Влияют на архитектуру, стоимость и сроки")
            parts.append("")
            for i, q in enumerate(doc["arch_questions"], 1):
                parts.append(f"{i}. {q}")
            parts.append("")
        if doc.get("materials"):
            parts.append("### 5.2. Исходные материалы")
            parts.append("")
            parts.append(_bullets(doc["materials"]))
            parts.append("")

    disc = DISCLAIMER_COMPLEX if doc["mode"] == "complex_conditions" else DISCLAIMER_STANDARD
    parts.append(f"*{disc}*")
    parts.append("")
    parts.append(_footer_contacts(c))
    parts.append("")
    return "\n".join(parts)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: render_kp_text.py <kp.json> [out.txt]", file=sys.stderr)
        sys.exit(2)
    src = Path(sys.argv[1])
    doc = json.loads(src.read_text(encoding="utf-8"))
    text = render(doc)
    if len(sys.argv) >= 3:
        out = Path(sys.argv[2])
        out.write_text(text, encoding="utf-8")
        print(f"Wrote {out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
