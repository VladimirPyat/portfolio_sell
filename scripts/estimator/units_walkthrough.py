#!/usr/bin/env python3
"""Prototype: price the stack-walkthrough tasks with the work-unit model (no LLM).

Units and seed hours per `agent_docs/drafts/stage_2a_work_units_v1.md`. Seeds marked
`new` are guesses for units missing from `config/pricing/catalog.yaml`; the rest are
current catalog values at the unit default. Scalable units: base * sqrt(n / n_default).
`eval_set` uses the owner anchor (6 rules -> 20 h) and is not multiplied by k_agent;
it replaces the old test_share overhead.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

K_AGENT = 0.4
RATE = 1500
FIX_SHARE = 0.10
PRE_BASE, PRE_PER_BLOCK = 8, 2
BUFFER, HOURS_PER_WEEK, HOURS_PER_DAY = 1.2, 20, 3
EVAL_BASE, EVAL_DEFAULT = 20.0, 6


@dataclass(frozen=True)
class Unit:
    key: str
    base: float  # raw hours at the default volume (before k_agent)
    n: float | None = None
    n_default: float | None = None
    note: str = ""

    def hours(self) -> float:
        if self.n is None or self.n_default is None:
            return self.base
        return self.base * math.sqrt(self.n / self.n_default)


def common(deploy: float = 7.2, pd: float = 16.0) -> list[Unit]:
    return [
        Unit("project_skeleton", 8, note="new"),
        Unit("deploy", deploy),
        Unit("monitoring", 6),
        Unit("pd_measures", pd),
        Unit("handover", 4, note="new"),
    ]


TASKS: dict[str, dict] = {
    "A. Почта -> таблица + подсветка (documents_pipeline)": {
        "budget": 35_000, "days_max": 15, "blocks": 4, "eval_n": 4,
        "units": [
            Unit("source_email", 10.2),
            Unit("llm_classify", 8.1, n=4, n_default=1, note="4 класса из ТЗ"),
            Unit("llm_extract", 22.4, n=10, n_default=10, note="поля по умолчанию"),
            Unit("out_table (Sheets)", 10),
            Unit("batch_runner", 6, note="new"),
            *common(),
        ],
    },
    "B. Агент закупок (agent)": {
        "budget": 450_000, "days_max": 60, "blocks": 5, "eval_n": 5,
        "units": [
            Unit("trigger", 4, note="new"),
            Unit("orchestrator", 16, note="new"),
            Unit("tool_wrapper", 12, n=5, n_default=3, note="new; 5 инструментов"),
            Unit("state_store", 10, note="new"),
            Unit("approval_checkpoints", 6, note="new"),
            Unit("outbound_email", 6.5),
            Unit("mail_deliverability", 4, note="new"),
            Unit("action_audit_log", 4, note="new"),
            Unit("doc_convert", 6, n=2, n_default=1, note="new; pdf + xlsx"),
            Unit("llm_extract (счета)", 22.4, n=10, n_default=10),
            Unit("integration Megaplan", 10.1),
            *common(),
        ],
    },
    "C. Робот-колл-центр (voice_bot, outbound)": {
        "budget": 850_000, "days_max": 60, "blocks": 6, "eval_n": 5,
        "units": [
            Unit("telephony (voice_sip)", 59.1),
            Unit("outbound_dialer", 14, note="new"),
            Unit("stt_streaming", 9.4),
            Unit("tts", 37.7),
            Unit("turn_taking", 12, note="new"),
            Unit("scenario_branching", 18.4, n=5, n_default=3),
            Unit("kb_in_prompt", 8.5),
            Unit("action_booking", 8, note="new"),
            Unit("integration booking", 10.1),
            Unit("outbound_messengers", 8, note="new"),
            Unit("call_record_store", 6, note="new"),
            Unit("concurrency_scaling", 12, note="new; 10+ линий"),
            *common(),
        ],
    },
    "D1. Запись к врачу — API российских провайдеров": {
        "budget": None, "days_max": None, "blocks": 5, "eval_n": 4,
        "units": [
            Unit("telephony (voice_sip)", 59.1),
            Unit("stt_streaming", 9.4),
            Unit("tts", 37.7),
            Unit("turn_taking", 12, note="new"),
            Unit("scenario_form", 12.6, n=4, n_default=5),
            Unit("action_booking", 8, note="new"),
            Unit("integration МИС", 10.1),
            Unit("call_record_store", 6, note="new"),
            *common(pd=40),
        ],
    },
    "D2. Запись к врачу — локальный GPU": {
        "budget": None, "days_max": None, "blocks": 5, "eval_n": 4,
        "units": [
            Unit("telephony (voice_sip)", 59.1),
            Unit("stt_streaming local", 9.4),
            Unit("tts local", 37.7),
            Unit("turn_taking", 12, note="new"),
            Unit("scenario_form", 12.6, n=4, n_default=5),
            Unit("action_booking", 8, note="new"),
            Unit("integration МИС", 10.1),
            Unit("call_record_store", 6, note="new"),
            Unit("local_models_setup", 24, note="new; STT+LLM+TTS"),
            Unit("latency_tuning", 16, note="new"),
            *common(deploy=24, pd=40),
        ],
    },
}


def main() -> None:
    for name, t in TASKS.items():
        raw = sum(u.hours() for u in t["units"])
        coding = raw * K_AGENT
        eval_h = EVAL_BASE * math.sqrt(t["eval_n"] / EVAL_DEFAULT)
        dev = coding + eval_h
        fixes = dev * FIX_SHARE
        pre = PRE_BASE + PRE_PER_BLOCK * t["blocks"]
        total = dev + fixes + pre
        price = total * RATE
        days = dev * BUFFER / HOURS_PER_DAY
        weeks = dev * BUFFER / HOURS_PER_WEEK
        print(f"\n=== {name}")
        for u in t["units"]:
            print(f"  {u.key:28} raw {u.hours():6.1f}  x{K_AGENT} = {u.hours() * K_AGENT:5.1f}  {u.note}")
        print(f"  {'eval_set':28} n={t['eval_n']} -> {eval_h:5.1f} (owner anchor, no k)")
        print(
            f"  dev {dev:.1f} + fixes {fixes:.1f} + pre-contract {pre} = {total:.1f} h"
            f" -> {price:,.0f} ₽; {days:.0f} days ({weeks:.1f} wk)"
        )
        fixed_share = sum(
            u.hours() for u in t["units"]
            if u.key in {"project_skeleton", "deploy", "monitoring", "pd_measures", "handover"}
        ) * K_AGENT + pre
        print(f"  fixed overhead (skeleton/deploy/monitoring/PD/handover + pre): {fixed_share:.1f} h "
              f"= {fixed_share / total:.0%} of total")
        if t["budget"]:
            print(f"  budget_max {t['budget']:,} -> price ratio {price / t['budget']:.2f}; "
                  f"days_max {t['days_max']} -> days ratio {days / t['days_max']:.2f}")


if __name__ == "__main__":
    main()
