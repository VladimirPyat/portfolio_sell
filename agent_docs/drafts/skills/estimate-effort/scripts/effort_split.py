#!/usr/bin/env python3
"""Распределение времени из effort.json по компонентам проекта.

  paths  — сводка изменённых путей по каталогам (вход для агента, который пишет components.json);
  apply  — раскладка времени по правилам components.json, отчёт effort_split.md.

Время каждого промпта делится между его файлами пропорционально числу правок.
Прочитанные файлы учитываются (с весом read_weight), только если правок в ответе не было.
Только стандартная библиотека Python >= 3.10.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from collections import defaultdict

DEFAULTS = {
    "read_weight": 0.2,
    "no_files_component": "Анализ и обсуждение (без правок файлов)",
    "terminal_component": "Работа вне чатов (терминал)",
    "unmatched_component": "Прочее (не сопоставлено)",
}
EXTERNAL = "<external>/"


def turn_weights(turn: dict, read_weight: float) -> dict[str, float]:
    """Paths outside the project (terminal dumps, images, other repos) carry no weight."""
    written = {p: float(n) for p, n in turn["written"].items() if not p.startswith(EXTERNAL)}
    if written:
        return written
    return {p: n * read_weight for p, n in turn["read"].items() if not p.startswith(EXTERNAL)}


def split_turn(turn: dict, read_weight: float) -> list[tuple[str | None, float]]:
    """(path or None, minutes) shares of one turn."""
    w = turn_weights(turn, read_weight)
    total = sum(w.values())
    if total <= 0:
        return [(None, turn["attributed_min"])]
    return [(p, turn["attributed_min"] * x / total) for p, x in w.items()]


def cmd_paths(effort: dict, depth: int, read_weight: float) -> None:
    mins: dict[str, float] = defaultdict(float)
    files: dict[str, set] = defaultdict(set)
    no_files = 0.0
    for t in effort["turns"]:
        for p, m in split_turn(t, read_weight):
            if p is None:
                no_files += m
                continue
            key = "/".join(p.split("/")[:depth]) if "/" in p else p
            mins[key] += m
            files[key].add(p)
    print(f"# Изменённые пути (глубина {depth}), всего {effort['totals']['total_min'] / 60:.1f} ч\n")
    print("| Путь | Часы | Файлов |\n|---|---|---|")
    for k, m in sorted(mins.items(), key=lambda x: -x[1]):
        print(f"| `{k}` | {m / 60:.2f} | {len(files[k])} |")
    print(f"\nОтветы без файлов: {no_files / 60:.2f} ч; "
          f"без привязки к промпту: {effort['totals']['unattributed_min'] / 60:.2f} ч.")


def match(path: str, rules: list[dict]) -> str | None:
    for r in rules:
        if any(fnmatch.fnmatchcase(path, g) for g in r["globs"]):
            return r["name"]
    return None


def extra_minutes(x: dict, base_dir: str) -> float:
    """Extra component: fixed "min" or the total of another project's effort.json ("effort" path,
    relative to components.json)."""
    if "effort" in x:
        with open(os.path.join(base_dir, x["effort"]), encoding="utf-8") as fh:
            return float(json.load(fh)["totals"]["total_min"])
    return float(x.get("min", 0))


def cmd_apply(effort: dict, cfg: dict, out_dir: str, base_dir: str) -> None:
    c = {**DEFAULTS, **cfg}
    rules = c["components"]
    mins: dict[str, float] = defaultdict(float)
    turns: dict[str, set] = defaultdict(set)
    days: dict[str, set] = defaultdict(set)
    unmatched: dict[str, float] = defaultdict(float)
    for t in effort["turns"]:
        for p, m in split_turn(t, c["read_weight"]):
            name = c["no_files_component"] if p is None else (match(p, rules) or c["unmatched_component"])
            if p is not None and name == c["unmatched_component"]:
                unmatched[p] += m
            mins[name] += m
            turns[name].add(t["id"])
            if t.get("day"):
                days[name].add(t["day"])
    term = effort["totals"]["unattributed_min"]
    if term > 0:
        mins[c["terminal_component"]] += term
    for x in c.get("extra", []):
        mins[x["name"]] += extra_minutes(x, base_dir)

    order = [r["name"] for r in rules] + [x["name"] for x in c.get("extra", [])] + [
        c["no_files_component"], c["terminal_component"], c["unmatched_component"]]
    order = list(dict.fromkeys(order))
    total = sum(mins.values()) or 1.0
    rows = []
    for name in order:
        if mins.get(name, 0) < 3:
            continue
        d = sorted(days.get(name, ()))
        rows.append({"component": name, "min": round(mins[name], 1), "share": round(mins[name] / total, 3),
                     "prompts": len(turns.get(name, ())), "first_day": d[0] if d else "",
                     "last_day": d[-1] if d else ""})

    lines = [f"# Трудозатраты по компонентам: {os.path.basename(effort['project'])}", "",
             f"Итого {total / 60:.1f} ч. Параметры расчёта времени — в effort_report.md.", "",
             "| Компонент | Часы | % | Промптов | Период |", "|---|---|---|---|---|"]
    for r in rows:
        period = f"{r['first_day']} — {r['last_day']}" if r["first_day"] else ""
        lines.append(f"| {r['component']} | {r['min'] / 60:.1f} | {r['share'] * 100:.0f} | {r['prompts']} "
                     f"| {period} |")
    if unmatched:
        lines += ["", f"## Не сопоставлено ({sum(unmatched.values()) / 60:.1f} ч), топ путей", "",
                  "| Путь | Часы |", "|---|---|"]
        for p, m in sorted(unmatched.items(), key=lambda x: -x[1])[:20]:
            lines.append(f"| `{p}` | {m / 60:.2f} |")
    md = os.path.join(out_dir, "effort_split.md")
    with open(md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out_dir, "effort_split.json"), "w", encoding="utf-8") as fh:
        json.dump({"rows": rows, "unmatched": dict(sorted(unmatched.items(), key=lambda x: -x[1]))},
                  fh, ensure_ascii=False, indent=1)
    print("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser(description="Распределение трудозатрат по компонентам.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("paths", help="сводка изменённых путей по каталогам")
    p1.add_argument("effort", help="путь к effort.json")
    p1.add_argument("--depth", type=int, default=2)
    p1.add_argument("--read-weight", type=float, default=DEFAULTS["read_weight"])
    p2 = sub.add_parser("apply", help="применить components.json")
    p2.add_argument("effort", help="путь к effort.json")
    p2.add_argument("components", help="путь к components.json")
    a = ap.parse_args()

    with open(a.effort, encoding="utf-8") as fh:
        effort = json.load(fh)
    if a.cmd == "paths":
        cmd_paths(effort, a.depth, a.read_weight)
    else:
        with open(a.components, encoding="utf-8") as fh:
            cfg = json.load(fh)
        cmd_apply(effort, cfg, os.path.dirname(os.path.abspath(a.effort)),
                  os.path.dirname(os.path.abspath(a.components)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
