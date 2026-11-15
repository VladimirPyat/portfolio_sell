#!/usr/bin/env python3
"""Prototype: stage-based pricing with a rate per complexity class (no LLM).

Hours = effective hours per work unit, from `agent_docs/drafts/stage_2a_cost_breakdown_v1.md`
and `stage_2a_cost_breakdown_v2.md`. Rates are seeds for discussion, not final prices.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

DEV_RATE = {"R1": 1000, "R2": 1500, "R3": 2000, "R4": 2500}
ORG_RATE = {"S": 1000, "M": 1200, "L": 1500}
EVAL_RATE = DEV_RATE["R3"]
PILOT_RATE = DEV_RATE["R2"]
PILOT_H_PER_WEEK = {"S": 6, "M": 10, "L": 15}
PILOT_WEEKS = 4
EVAL_BASE_H, EVAL_DEFAULT_N = 20.0, 6
FIX_SHARE = 0.10
BUFFER, HOURS_PER_DAY = 1.2, 3


@dataclass(frozen=True)
class U:
    name: str
    hours: float
    cls: str  # "org" or R1..R4
    pre: bool = False  # pre-contract: outside the calendar term


def org(pre: float, setup: float, deploy: float, handover: float) -> list[U]:
    return [
        U("подготовка / согласование ТЗ", pre, "org", pre=True),
        U("настройка, доступы", setup, "org"),
        U("развёртывание", deploy, "org"),
        U("передача, инструкция", handover, "org"),
    ]


PROJECTS: dict[str, dict] = {
    "S1 Почта → таблица": {
        "tier": "S", "budget": 35_000, "days_max": 15, "n_rules": 4,
        "units": [*org(6, 3, 3, 3),
                  U("IMAP-приём, разбор, дедупликация", 4, "R2"),
                  U("маскирование ПДн", 2, "R2"),
                  U("LLM: класс + поля", 5, "R2"),
                  U("запись в таблицу, подсветка", 3, "R1"),
                  U("базовые проверки", 4, "R2")],
    },
    "S2 Договоры по шаблонам": {
        "tier": "S", "budget": 40_000, "days_max": 14, "n_rules": 4,
        "units": [*org(6, 3, 2, 4),
                  U("разметка шаблонов", 4, "R1"),
                  U("LLM: запрос → поля", 4, "R2"),
                  U("модуль расчётов", 5, "R2"),
                  U("отчёты Excel", 3, "R1"),
                  U("Telegram-интерфейс", 4, "R1"),
                  U("базовые проверки", 3, "R2")],
    },
    "N1 Бот-анкета + запись (no_ai)": {
        "tier": "S", "budget": 320_000, "days_max": 30, "n_rules": 3,
        "units": [*org(6, 3, 3, 3),
                  U("бот-анкета (FSM)", 5, "R1"),
                  U("видео + описание", 1, "R1"),
                  U("запись в Sheets", 3, "R1"),
                  U("слоты Google Calendar + запись", 6, "R2"),
                  U("уведомления", 1, "R1"),
                  U("базовые проверки", 2, "R1")],
    },
    "M1 Консультант по косметике": {
        "tier": "M", "budget": 150_000, "days_max": 35, "n_rules": 8,
        "units": [*org(8, 3, 3, 4),
                  U("бот + диалог + история", 6, "R2"),
                  U("импорт каталога + атрибуты", 8, "R3"),
                  U("загрузка FAQ", 2, "R1"),
                  U("гибридный поиск", 6, "R3"),
                  U("логика подбора", 4, "R2"),
                  U("стиль ответов, ограничения", 3, "R2"),
                  U("ежедневная синхронизация", 2, "R1"),
                  U("базовые проверки", 5, "R2")],
    },
    "N2 Контроль звонков менеджеров": {
        "tier": "M", "budget": 500_000, "days_max": 60, "n_rules": 10,
        "units": [*org(10, 4, 4, 4),
                  U("выгрузка записей (amo / телефония)", 6, "R2"),
                  U("распознавание + разделение по говорящим", 6, "R2"),
                  U("оценка по чек-листу аргументов", 8, "R3"),
                  U("саммари звонка, следующие шаги", 3, "R2"),
                  U("запись в amoCRM: заметки, задачи", 6, "R2"),
                  U("бот опроса менеджеров, напоминания", 8, "R3"),
                  U("сводка руководителю", 5, "R1"),
                  U("базовые проверки (20 звонков)", 6, "R2")],
    },
    "N5 Металлоконструкции: расчёт по эскизу": {
        "tier": "M", "budget": 500_000, "days_max": 30, "n_rules": 6,
        "units": [*org(12, 3, 3, 4),
                  U("бот / форма: размеры + фото", 5, "R2"),
                  U("VLM: эскиз / фото → параметры", 10, "R3"),
                  U("параметрические модели (3 изделия)", 18, "R3"),
                  U("импорт прайса материалов", 4, "R1"),
                  U("вес + раскрой", 8, "R3"),
                  U("ведомость Excel + техкарта", 6, "R1"),
                  U("схема изделия (SVG)", 6, "R2"),
                  U("базовые проверки (10–15 заказов)", 6, "R2")],
    },
    "L1 Агент закупок (MVP)": {
        "tier": "L", "budget": 450_000, "days_max": 60, "n_rules": 6,
        "units": [*org(10, 4, 4, 4),
                  U("состояние процесса + напоминания", 8, "R3"),
                  U("оркестратор", 8, "R3"),
                  U("поиск поставщиков", 6, "R2"),
                  U("отправка писем + домен", 4, "R2"),
                  U("входящие + привязка к запросу", 6, "R3"),
                  U("разбор счетов", 8, "R2"),
                  U("сравнение, топ-3", 5, "R2"),
                  U("Мегаплан", 6, "R2"),
                  U("подтверждение в Telegram", 5, "R1"),
                  U("письма-уточнения", 3, "R2"),
                  U("журнал действий", 3, "R1"),
                  U("базовые проверки", 8, "R2")],
    },
    "N4 Смета по проектной документации (MVP)": {
        "tier": "L", "budget": 950_000, "days_max": 60, "n_rules": 10,
        "units": [*org(14, 4, 4, 5),
                  U("приём PDF / DOCX / XLSX / изображений", 6, "R2"),
                  U("VLM: чтение планов и чертежей", 12, "R4"),
                  U("LLM: параметры + перекрёстная проверка", 8, "R3"),
                  U("экран проверки параметров", 8, "R2"),
                  U("расчётный модуль (5 разделов)", 20, "R3"),
                  U("база цен + коэффициенты", 6, "R2"),
                  U("отчёт Excel по шаблону", 6, "R1"),
                  U("базовые проверки (5–10 проектов)", 10, "R3")],
    },
    "N3 Лица по видеоархиву (СКУД)": {
        "tier": "L", "budget": 600_000, "days_max": 30, "n_rules": 6,
        "units": [*org(10, 4, 0, 4),
                  U("GPU-окружение", 6, "R3"),
                  U("приём архива, декодирование, выборка кадров", 8, "R3"),
                  U("детекция лиц + эмбеддинги", 10, "R4"),
                  U("кластеризация / сверка с галереей", 10, "R4"),
                  U("склейка между камерами", 8, "R4"),
                  U("таймлайн по персоне и дню", 4, "R2"),
                  U("отчёт с фото лиц", 5, "R1"),
                  U("сверка со СКУД, аномалии", 5, "R2"),
                  U("инструмент ручной проверки кластеров", 8, "R3"),
                  U("прогон 3 месяцев архива", 6, "R3"),
                  U("базовые проверки (2–3 размеченных дня)", 8, "R3")],
    },
    "XL1 Робот-колл-центр (MVP)": {
        "tier": "L", "budget": 850_000, "days_max": 60, "n_rules": 8,
        "units": [*org(12, 8, 5, 5),
                  U("приём заявок, обзвон, повторы, часовые пояса", 10, "R3"),
                  U("обработка голоса: VAD, перебивание, автоответчик", 20, "R4"),
                  U("сценарий LLM + состояние + возражения", 16, "R3"),
                  U("нормализация дат / имён / телефонов", 6, "R3"),
                  U("услуги и точки", 4, "R2"),
                  U("система записи, несколько точек", 10, "R2"),
                  U("мессенджер", 6, "R2"),
                  U("записи, расшифровки, статусы в CRM", 6, "R2"),
                  U("задержка + тесты на реальных звонках", 16, "R4"),
                  U("базовые проверки (30–50 звонков)", 10, "R2")],
    },
}


def rate(u: U, tier: str) -> int:
    return ORG_RATE[tier] if u.cls == "org" else DEV_RATE[u.cls]


def main() -> None:
    rows = []
    for name, p in PROJECTS.items():
        tier = p["tier"]
        units: list[U] = p["units"]
        dev = [u for u in units if u.cls != "org"]
        dev_h = sum(u.hours for u in dev)
        dev_cost = sum(u.hours * rate(u, tier) for u in dev)
        fix_h = dev_h * FIX_SHARE
        fix_cost = fix_h * (dev_cost / dev_h)
        org_h = sum(u.hours for u in units if u.cls == "org")
        org_cost = org_h * ORG_RATE[tier]
        total_h = dev_h + fix_h + org_h
        mvp = dev_cost + fix_cost + org_cost
        pre_h = sum(u.hours for u in units if u.pre)
        days = (total_h - pre_h - fix_h) * BUFFER / HOURS_PER_DAY
        eval_h = EVAL_BASE_H * math.sqrt(p["n_rules"] / EVAL_DEFAULT_N)
        eval_cost = eval_h * EVAL_RATE
        pilot_h = PILOT_H_PER_WEEK[tier] * PILOT_WEEKS
        pilot_cost = pilot_h * PILOT_RATE

        print(f"\n=== {name}  (tier {tier})")
        for u in units:
            r = rate(u, tier)
            print(f"  {u.name:48} {u.hours:5.1f} h  {u.cls:3} {r:5} ₽/h = {u.hours * r:8,.0f}")
        print(f"  {'правки 10 %':48} {fix_h:5.1f} h  avg {dev_cost / dev_h:5.0f} ₽/h = {fix_cost:8,.0f}")
        print(f"  MVP: {total_h:.0f} h -> {mvp:,.0f} ₽ (effective {mvp / total_h:.0f} ₽/h), {days:.0f} days")
        print(f"  + расширенная проверка: {eval_h:.0f} h -> {eval_cost:,.0f} ₽ (n_rules={p['n_rules']})")
        print(f"  + пробная эксплуатация: {pilot_h} h -> {pilot_cost:,.0f} ₽ ({PILOT_WEEKS} wk)")
        rows.append((name, tier, total_h, mvp, mvp + eval_cost, days, p["budget"], p["days_max"]))

    print("\n=== SUMMARY")
    print(f"{'project':42} {'tier':4} {'h':>4} {'MVP':>9} {'MVP+eval':>9} {'r_MVP':>6} {'r_+eval':>7} {'days':>5} {'r_days':>6}")
    for name, tier, h, mvp, mvp_eval, days, budget, days_max in rows:
        print(f"{name:42} {tier:4} {h:4.0f} {mvp:9,.0f} {mvp_eval:9,.0f} "
              f"{mvp / budget:6.2f} {mvp_eval / budget:7.2f} {days:5.0f} {days / days_max:6.2f}")


if __name__ == "__main__":
    main()
