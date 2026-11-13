#!/usr/bin/env python3
"""Оценка «грязного» времени работы над проектом по истории чатов Cursor.

Источники: промпты пользователя (метка <timestamp> в тексте), вызовы инструментов
агента и подагентов (оценка длительности ответа, изменённые файлы), даты изменения
файлов транскриптов, необязательный журнал терминала (время + каталог).

Только стандартная библиотека Python >= 3.10. Тексты промптов в результат не попадают.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

TS_RE = re.compile(
    r"<timestamp>[^<]*?(?P<mon>[A-Z][a-z]{2}) (?P<day>\d{1,2}), (?P<year>\d{4}), "
    r"(?P<h>\d{1,2}):(?P<m>\d{2}) (?P<ap>AM|PM)"
    r"(?: \(UTC(?P<off>[+-]\d{1,2})?(?::?(?P<offm>\d{2}))?\))?\s*</timestamp>"
)
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
WRITE_TOOLS = {"Write", "StrReplace", "Delete", "EditNotebook", "Edit", "MultiEdit"}
READ_TOOLS = {"Read"}
SHELL_TOOLS = {"Shell"}

# Plausibility limits for file-mtime based end times (a chat reopened later moves mtime).
MTIME_MAX_SEC = 180 * 60
CALIB_MIN_SEC, CALIB_MAX_SEC, CALIB_MIN_CALLS = 60, 120 * 60, 5
DEFAULT_PER_CALL_SEC, BASE_SEC = 10.0, 30.0


@dataclass
class Turn:
    chat: str
    idx: int
    t: float
    calls: int = 0
    shell: int = 0
    tasks: int = 0
    written: Counter = field(default_factory=Counter)
    read: Counter = field(default_factory=Counter)
    end: float = 0.0
    end_src: str = ""
    attributed: float = 0.0
    day: str = ""
    host: Turn | None = None

    @property
    def tid(self) -> str:
        return f"{self.chat[:8]}#{self.idx}"


def parse_ts(text: str) -> float | None:
    m = TS_RE.search(text)
    if not m:
        return None
    h = int(m["h"]) % 12 + (12 if m["ap"] == "PM" else 0)
    off_h = int(m["off"]) if m["off"] else 0
    off_m = int(m["offm"]) if m["offm"] else 0
    tz = timezone(timedelta(hours=off_h, minutes=off_m if off_h >= 0 else -off_m))
    dt = datetime(int(m["year"]), MONTHS[m["mon"]], int(m["day"]), h, int(m["m"]), tzinfo=tz)
    return dt.timestamp()


def iter_tools(rec: dict):
    for c in (rec.get("message") or {}).get("content") or []:
        if not isinstance(c, dict) or c.get("type") != "tool_use":
            continue
        name, inp = str(c.get("name", "")), c.get("input") or {}
        if name == "CallDynamicTool" and isinstance(inp, dict):
            name = str(inp.get("toolName", ""))
            args = inp.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            inp = args
        yield name, inp if isinstance(inp, dict) else {}


def rel_path(p: str, root: str) -> str:
    p = os.path.normpath(p if os.path.isabs(p) else os.path.join(root, p))
    if p == root or p.startswith(root + os.sep):
        return os.path.relpath(p, root)
    return "<external>/" + os.path.basename(p)


def parse_transcript(path: str, chat: str, root: str) -> list[Turn]:
    turns: list[Turn] = []
    cur: Turn | None = None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            role = rec.get("role")
            if role == "user":
                text = " ".join(c.get("text", "") for c in (rec.get("message") or {}).get("content") or []
                                if isinstance(c, dict))
                t = parse_ts(text)
                if t is not None:
                    cur = Turn(chat=chat, idx=len(turns) + 1, t=t)
                    turns.append(cur)
            elif role == "assistant" and cur is not None:
                for name, inp in iter_tools(rec):
                    cur.calls += 1
                    p = inp.get("path") or inp.get("target_notebook") or inp.get("file_path")
                    if name in WRITE_TOOLS and isinstance(p, str):
                        cur.written[rel_path(p, root)] += 1
                    elif name in READ_TOOLS and isinstance(p, str):
                        cur.read[rel_path(p, root)] += 1
                    elif name in SHELL_TOOLS:
                        cur.shell += 1
                    elif name == "Task":
                        cur.tasks += 1
    return turns


def project_slug(root: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", root).strip("-")


def discover(tdir: str) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    tops: dict[str, str] = {}
    subs: dict[str, tuple[str, str]] = {}
    for f in glob.glob(os.path.join(tdir, "*.jsonl")):
        tops[os.path.basename(f)[:-6]] = f
    for d in glob.glob(os.path.join(tdir, "*", "")):
        cid = os.path.basename(os.path.normpath(d))
        f = os.path.join(d, cid + ".jsonl")
        if os.path.isfile(f):
            tops[cid] = f
        for s in glob.glob(os.path.join(d, "subagents", "*.jsonl")):
            subs[os.path.basename(s)[:-6]] = (s, cid)
    return tops, subs


def read_activity(pattern: str, root: str) -> tuple[list[float], list[str]]:
    files = sorted(glob.glob(os.path.expanduser(pattern)))
    events: list[float] = []
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) < 3:
                        continue
                    cwd = parts[2]
                    if cwd == root or cwd.startswith(root + os.sep):
                        try:
                            events.append(float(parts[0]))
                        except ValueError:
                            pass
        except OSError:
            continue
    return sorted(events), files


def merge(iv):
    out: list[list[float]] = []
    for a, b in sorted((a, b) for a, b in iv if b > a):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def measure(iv) -> float:
    return sum(b - a for a, b in iv)


def overlap(a: float, b: float, iv) -> float:
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in iv)


def local(ts: float) -> datetime:
    return datetime.fromtimestamp(ts).astimezone()


def estimate_ends(chats: dict[str, list[Turn]], mtimes: dict[str, float], per_call: float) -> None:
    """Agent end per turn: file mtime for the last turn when plausible, else calls-based estimate;
    never later than the next prompt of the same chat."""
    for cid, turns in chats.items():
        for i, tr in enumerate(turns):
            est = tr.t + BASE_SEC + per_call * tr.calls
            nxt = turns[i + 1].t if i + 1 < len(turns) else None
            if nxt is None and 0 <= mtimes[cid] - tr.t <= MTIME_MAX_SEC:
                tr.end, tr.end_src = max(mtimes[cid], tr.t + BASE_SEC), "mtime"
            else:
                tr.end, tr.end_src = est, "estimate"
            if nxt is not None and tr.end > nxt:
                tr.end, tr.end_src = max(nxt, tr.t), "clamp"


def calibrate(sub_chats: dict[str, list[Turn]], mtimes: dict[str, float]) -> tuple[float, int]:
    ratios = []
    for sid, segs in sub_chats.items():
        if not segs:
            continue
        last = segs[-1]
        dur = mtimes[sid] - last.t
        if CALIB_MIN_SEC <= dur <= CALIB_MAX_SEC and last.calls >= CALIB_MIN_CALLS:
            ratios.append(dur / last.calls)
    if len(ratios) >= 3:
        return statistics.median(ratios), len(ratios)
    return DEFAULT_PER_CALL_SEC, len(ratios)


def attribute_segments(segs: list[Turn], a: float, b: float, cap: float) -> float:
    """Give [a, b] ∩ subagent work to each segment's host turn; return the attributed seconds."""
    done, cursor = 0.0, a
    for s in sorted(segs, key=lambda x: x.t):
        if s.host is None:
            continue
        lo, hi = max(s.t, cursor), min(s.t + min(s.end - s.t, cap), b)
        if hi > lo:
            s.host.attributed += hi - lo
            done += hi - lo
            cursor = hi
    return done


def compute(turns: list[Turn], segs: list[Turn], term: list[float], idle: float, cap: float,
            lead: float, tail: float, apply_to_turns: bool) -> list[dict]:
    agent_iv, anchors = [], [tr.t for tr in turns] + list(term)
    anchor_set = set(anchors)
    for x in turns + segs:
        dur = x.end - x.t
        agent_iv.append((x.t, x.t + min(dur, cap)))
        if dur <= cap:
            anchors.append(x.end)
            anchor_set.add(x.end)
    anchors.sort()
    fills = [(a, b) for a, b in zip(anchors, anchors[1:], strict=False) if b - a <= idle]
    raw = merge(agent_iv + fills)

    prompt_ts = sorted(tr.t for tr in turns)
    sessions = []
    for a, b in raw:
        has_prompt = any(a <= t <= b for t in prompt_ts)
        if has_prompt:
            a -= lead
            if b in anchor_set:
                b += tail
        sessions.append((a, b))
    sessions = merge(sessions)
    agent_m = merge(agent_iv)

    by_t = sorted(turns, key=lambda x: x.t)
    sess_out = []
    for a, b in sessions:
        inside = [tr for tr in by_t if a <= tr.t <= b]
        unattributed = 0.0
        if apply_to_turns:
            if not inside:
                unattributed = b - a
            else:
                first = inside[0]
                pre = first.t - a
                first.attributed += min(lead, pre)
                rest = max(0.0, pre - lead)
                if rest > 0:
                    # Before the first prompt only subagent work (e.g. a subagent chat the user typed
                    # into directly) can be owned: it goes to the turn that launched that subagent.
                    rest -= attribute_segments(segs, a, a + rest, cap)
                unattributed = rest
                for j, tr in enumerate(inside):
                    stop = inside[j + 1].t if j + 1 < len(inside) else b
                    tr.attributed += stop - tr.t
                day = local(a).date().isoformat()
                for tr in inside:
                    tr.day = day
        sess_out.append({
            "start": local(a).isoformat(timespec="minutes"),
            "end": local(b).isoformat(timespec="minutes"),
            "date": local(a).date().isoformat(),
            "min": round((b - a) / 60, 2),
            "agent_min": round(overlap(a, b, agent_m) / 60, 2),
            "unattributed_min": round(unattributed / 60, 2),
            "prompts": len(inside),
            "terminal_events": sum(1 for t in term if a <= t <= b),
        })
    return sess_out


def fmt_h(minutes: float) -> str:
    return f"{minutes / 60:.1f}"


def write_report(path: str, res: dict) -> None:
    p, tot = res["params"], res["totals"]
    days = res["days"]
    lines = [
        f"# Трудозатраты: {os.path.basename(res['project'])}",
        "",
        f"Период: {days[0]['date']} — {days[-1]['date']}" if days else "Период: нет данных",
        "",
        f"**Итого: {fmt_h(tot['total_min'])} ч** за {len(days)} дн., {len(res['sessions'])} сессий, "
        f"{tot['prompts']} промптов.",
        f"Из них агент работал {fmt_h(tot['agent_min'])} ч, остальное — чтение, проверка, "
        f"размышления и ожидание между ответами ({fmt_h(tot['total_min'] - tot['agent_min'])} ч).",
        f"Без привязки к промпту (терминал вне чатов): {fmt_h(tot['unattributed_min'])} ч.",
        "",
        f"Параметры: простой ≤ {p['idle_min']} мин считается работой; работа агента засчитывается "
        f"не больше {p['agent_cap_min']} мин за ответ; +{p['lead_min']} мин перед первым промптом "
        f"сессии, +{p['tail_min']} мин после последнего события.",
        "",
        "## По дням",
        "",
        "| Дата | Часы | Агент, ч | Сессий | Промптов | Интервалы |",
        "|---|---|---|---|---|---|",
    ]
    for d in days:
        spans = ", ".join(f"{s['start'][11:16]}–{s['end'][11:16]}" for s in d["sessions"])
        lines.append(f"| {d['date']} | {fmt_h(d['min'])} | {fmt_h(d['agent_min'])} | {len(d['sessions'])} "
                     f"| {d['prompts']} | {spans} |")
    caps = sorted({c for _, c in res["sensitivity"]})
    lines += ["", "## Чувствительность к параметрам (часы)", "",
              "| Порог простоя \\ лимит агента | " + " | ".join(f"{c} мин" for c in caps) + " |",
              "|---|" + "---|" * len(caps)]
    for idle in sorted({i for i, _ in res["sensitivity"]}):
        row = [fmt_h(res["sensitivity"][(idle, c)]) for c in caps]
        lines.append(f"| {idle} мин | " + " | ".join(row) + " |")
    src = res["sources"]
    lines += [
        "", "## Источники", "",
        f"- Чатов: {src['chats']} (дубликатов подагентов исключено: {src['duplicate_chats_skipped']}), "
        f"сегментов подагентов: {src['subagent_segments']}.",
        f"- Длительность ответа агента: {src['per_call_sec']:.1f} с на вызов инструмента "
        f"({src['calibration']}); конец ответа определён так: {src['end_sources']}.",
        f"- Журнал терминала: {src['activity']}.",
        "",
        "Не учитывается: ручные правки в редакторе, работа в браузере и других программах, "
        "если она не сопровождалась промптами или командами в терминале.",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="Грязное время работы над проектом по истории Cursor.")
    ap.add_argument("--project", default=os.getcwd(), help="корень проекта (по умолчанию текущий каталог)")
    ap.add_argument("--transcripts", help="каталог agent-transcripts (по умолчанию из пути проекта)")
    ap.add_argument("--activity", default="~/.local/state/cursor-effort/activity*.tsv",
                    help="glob журнала терминала")
    ap.add_argument("--out", help="каталог результатов (по умолчанию data/tmp/effort или .effort)")
    ap.add_argument("--idle-min", type=float, default=30)
    ap.add_argument("--agent-cap-min", type=float, default=30)
    ap.add_argument("--lead-min", type=float, default=5)
    ap.add_argument("--tail-min", type=float, default=10)
    ap.add_argument("--per-call-sec", type=float, help="фиксированная длительность вызова (без калибровки)")
    ap.add_argument("--since", type=date.fromisoformat)
    ap.add_argument("--until", type=date.fromisoformat)
    a = ap.parse_args()

    root = os.path.realpath(a.project)
    tdir = a.transcripts or os.path.expanduser(f"~/.cursor/projects/{project_slug(root)}/agent-transcripts")
    if not os.path.isdir(tdir):
        print(f"Нет каталога транскриптов: {tdir}\nУкажите --transcripts.", file=sys.stderr)
        return 2
    out = a.out or os.path.join(root, ".effort")
    os.makedirs(out, exist_ok=True)

    tops, subs = discover(tdir)
    dup = sum(1 for k in tops if k in subs)
    tops = {k: v for k, v in tops.items() if k not in subs}
    mtimes = {k: os.path.getmtime(v) for k, v in tops.items()}
    mtimes.update({k: os.path.getmtime(v[0]) for k, v in subs.items()})

    chats = {cid: parse_transcript(f, cid, root) for cid, f in tops.items()}
    sub_chats = {sid: parse_transcript(f, sid, root) for sid, (f, _) in subs.items()}

    if a.per_call_sec is not None:
        per_call, calib = a.per_call_sec, "задано вручную"
    else:
        per_call, n = calibrate(sub_chats, mtimes)
        calib = (f"калибровка по {n} подагентам" if n >= 3
                 else f"значение по умолчанию: для калибровки мало подагентов ({n})")
    estimate_ends(chats, mtimes, per_call)
    estimate_ends(sub_chats, mtimes, per_call)

    turns = turns_all = [tr for ts in chats.values() for tr in ts]
    segs = [s for ss in sub_chats.values() for s in ss]
    by_chat = {cid: sorted(ts, key=lambda x: x.t) for cid, ts in chats.items()}
    for sid, ss in sub_chats.items():
        parent = by_chat.get(subs[sid][1]) or []
        for s in ss:
            host = [tr for tr in parent if tr.t <= s.t + 60]
            target = host[-1] if host else (parent[0] if parent else None)
            s.host = target
            if target is not None:
                target.written.update(s.written)
                target.read.update(s.read)
                target.shell += s.shell

    term, act_files = read_activity(a.activity, root)
    if not turns:
        print("Не найдено ни одного промпта с меткой времени.", file=sys.stderr)
        return 1

    # The whole history is computed; --since/--until select sessions by their start date,
    # so sessions crossing midnight are never cut.
    def keep(s: dict) -> bool:
        d = date.fromisoformat(s["date"])
        return (a.since is None or d >= a.since) and (a.until is None or d <= a.until)

    S = 60.0
    sessions = [s for s in compute(turns, segs, term, a.idle_min * S, a.agent_cap_min * S,
                                   a.lead_min * S, a.tail_min * S, apply_to_turns=True) if keep(s)]
    kept_days = {s["date"] for s in sessions}
    turns = [tr for tr in turns if tr.day in kept_days]
    term_n = sum(s["terminal_events"] for s in sessions)
    sens = {}
    for idle in sorted({15, 30, 45, 60, int(a.idle_min)}):
        for cap in sorted({30, 60, int(a.agent_cap_min)}):
            r = compute(turns_all, segs, term, idle * S, cap * S, a.lead_min * S, a.tail_min * S, False)
            sens[(idle, cap)] = round(sum(s["min"] for s in r if keep(s)), 1)

    days: dict[str, dict] = {}
    for s in sessions:
        d = days.setdefault(s["date"], {"date": s["date"], "min": 0.0, "agent_min": 0.0, "prompts": 0,
                                        "sessions": []})
        d["min"] += s["min"]
        d["agent_min"] += s["agent_min"]
        d["prompts"] += s["prompts"]
        d["sessions"].append(s)

    end_src = Counter(tr.end_src for tr in turns)
    res = {
        "project": root,
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "params": {"idle_min": a.idle_min, "agent_cap_min": a.agent_cap_min, "lead_min": a.lead_min,
                   "tail_min": a.tail_min, "since": str(a.since or ""), "until": str(a.until or "")},
        "totals": {"total_min": round(sum(s["min"] for s in sessions), 1),
                   "agent_min": round(sum(s["agent_min"] for s in sessions), 1),
                   "unattributed_min": round(sum(s["unattributed_min"] for s in sessions), 1),
                   "prompts": len(turns)},
        "sources": {
            "transcripts": tdir, "chats": len(tops), "duplicate_chats_skipped": dup,
            "subagent_segments": len(segs), "per_call_sec": per_call, "calibration": calib,
            "end_sources": ", ".join(f"{k} — {v}" for k, v in end_src.most_common()),
            "activity": (f"{term_n} событий в каталоге проекта из {len(act_files)} файлов" if act_files
                         else "не найден (время считается только по промптам)"),
        },
        "days": [days[k] for k in sorted(days)],
        "sessions": sessions,
        "sensitivity": sens,
        "turns": [{
            "id": tr.tid, "chat": tr.chat, "t": local(tr.t).isoformat(timespec="minutes"), "day": tr.day,
            "agent_end": local(tr.end).isoformat(timespec="minutes"), "agent_end_src": tr.end_src,
            "tool_calls": tr.calls, "shell_calls": tr.shell, "subagents": tr.tasks,
            "attributed_min": round(tr.attributed / 60, 2),
            "written": dict(tr.written.most_common()), "read": dict(tr.read.most_common()),
        } for tr in sorted(turns, key=lambda x: x.t)],
    }
    write_report(os.path.join(out, "effort_report.md"), res)
    res["sensitivity"] = [{"idle_min": i, "agent_cap_min": c, "total_min": v} for (i, c), v in sens.items()]
    with open(os.path.join(out, "effort.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(f"Итого {fmt_h(res['totals']['total_min'])} ч за {len(res['days'])} дн. "
          f"Отчёт: {os.path.join(out, 'effort_report.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
