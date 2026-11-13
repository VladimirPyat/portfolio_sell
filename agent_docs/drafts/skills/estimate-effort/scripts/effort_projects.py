#!/usr/bin/env python3
"""Трудозатраты по всем проектам Cursor.

  scan     — обходит ~/.cursor/projects/*/agent-transcripts, восстанавливает корни, пишет projects.json.
             Повторный scan обновляет счётчики и корни, сохраняет skipped и прочие ручные поля.
  skip / unskip NAME — пометить проект (по name или slug), чтобы docs/time/split/summary его не трогали.
  docs     — копии architecture.md / system_design.md / README.md в <out>/<name>/docs/.
             ЗАПУСКАЕТ ВЛАДЕЛЕЦ: читает чужие репозитории.
  time     — effort_time.py по активным проектам. Пишет канон в <root>/.effort/ и зеркало в
             <out>/<name>/effort/ (components.json и effort_split.* не затирает).
             В чужие репозитории пишет только владелец; агент обновит только зеркало.
  split    — effort_split.py apply для активных проектов, у которых есть components.json
             (в каноне или в зеркале). Без агента, если правила уже есть.
  publish  — скопировать зеркало → <root>/.effort/ (владелец; сохраняет разбор в папке проекта).
  pull     — скопировать <root>/.effort/ → зеркало (чтобы агент читал без доступа к /work/*).
  rollup   — собрать <out>/components_catalog.json: по каждому активному проекту его модули
             (наборы разные → JSON, не общая таблица). Вызывается и в конце split.

Только стандартная библиотека Python >= 3.10.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from effort_time import iter_tools, merge, parse_ts, project_slug  # noqa: E402

PATH_KEYS = ("path", "target_directory", "working_directory", "target_notebook", "file_path")
DOC_NAMES = ("architecture.md", "system_design.md")
DOC_SKIP_DIRS = {".git", ".venv", "node_modules", ".cache", ".trash", "_migration", "__pycache__", ".worktrees"}
DOC_MAX_DEPTH = 3
EFFORT_DIRNAME = ".effort"
# Files that time regenerates; everything else in the effort dir is kept (components, split, …).
TIME_ARTIFACTS = ("effort.json", "effort_report.md")
# Files publish/pull sync both ways.
SYNC_ARTIFACTS = (
    "effort.json", "effort_report.md", "components.json",
    "effort_split.md", "effort_split.json", "paths.md",
)
# Fields scan must not overwrite (set by the user or by skip/unskip).
PRESERVE = ("skipped", "note")


def projects_path(out: str) -> str:
    return os.path.join(out, "projects.json")


def load_projects(out: str) -> list[dict]:
    path = projects_path(out)
    if not os.path.isfile(path):
        sys.exit(f"Нет {path}: сначала запустите scan.")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_projects(out: str, projects: list[dict]) -> None:
    os.makedirs(out, exist_ok=True)
    with open(projects_path(out), "w", encoding="utf-8") as fh:
        json.dump(projects, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def active(projects: list[dict]) -> list[dict]:
    return [p for p in projects if not p.get("skipped")]


def mirror_effort(out: str, name: str) -> str:
    return os.path.join(out, name, "effort")


def canon_effort(root: str | None) -> str | None:
    return os.path.join(root, EFFORT_DIRNAME) if root else None


def find_components(p: dict, out: str) -> str | None:
    for d in (canon_effort(p.get("root")), mirror_effort(out, p["name"])):
        if d and os.path.isfile(os.path.join(d, "components.json")):
            return os.path.join(d, "components.json")
    return None


def find_effort_json(p: dict, out: str) -> str | None:
    for d in (canon_effort(p.get("root")), mirror_effort(out, p["name"])):
        if d and os.path.isfile(os.path.join(d, "effort.json")):
            return os.path.join(d, "effort.json")
    return None


def copy_files(src_dir: str, dst_dir: str, names: tuple[str, ...]) -> list[str]:
    os.makedirs(dst_dir, exist_ok=True)
    done = []
    for n in names:
        s, d = os.path.join(src_dir, n), os.path.join(dst_dir, n)
        if os.path.isfile(s):
            shutil.copy2(s, d)
            done.append(n)
    return done


def scan_transcripts(tdir: str) -> tuple[Counter, int, list[float]]:
    paths: Counter = Counter()
    ts: list[float] = []
    chats = 0
    files = glob.glob(os.path.join(tdir, "*.jsonl")) + glob.glob(os.path.join(tdir, "*", "*.jsonl"))
    for f in files:
        chats += 1
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("role") == "user":
                    text = " ".join(c.get("text", "") for c in (rec.get("message") or {}).get("content") or []
                                    if isinstance(c, dict))
                    t = parse_ts(text)
                    if t is not None:
                        ts.append(t)
                elif rec.get("role") == "assistant":
                    for _, inp in iter_tools(rec):
                        for k in PATH_KEYS:
                            v = inp.get(k)
                            if isinstance(v, str) and v.startswith("/"):
                                paths[os.path.normpath(v)] += 1
    return paths, chats, ts


def find_root(slug: str, paths: Counter) -> str | None:
    votes: Counter = Counter()
    for p, n in paths.items():
        cur = p
        while cur not in ("/", ""):
            if project_slug(cur) == slug:
                votes[cur] += n
                break
            cur = os.path.dirname(cur)
    return votes.most_common(1)[0][0] if votes else None


def cmd_scan(base: str, out: str) -> None:
    old = {p["slug"]: p for p in (load_projects(out) if os.path.isfile(projects_path(out)) else [])}
    found: list[dict] = []
    names: Counter = Counter()
    seen_slugs: set[str] = set()

    for tdir in sorted(glob.glob(os.path.join(base, "*", "agent-transcripts"))):
        slug = os.path.basename(os.path.dirname(tdir))
        paths, chats, ts = scan_transcripts(tdir)
        if not ts:
            continue
        root = find_root(slug, paths)
        name = os.path.basename(root) if root else slug
        names[name] += 1
        prev = old.get(slug, {})
        entry = {
            "name": name, "slug": slug, "root": root, "transcripts": tdir,
            "chats": chats, "prompts": len(ts),
            "first": datetime.fromtimestamp(min(ts)).date().isoformat(),
            "last": datetime.fromtimestamp(max(ts)).date().isoformat(),
            "skipped": bool(prev.get("skipped", False)),
            "present": True,
        }
        for k in PRESERVE:
            if k in prev and k != "skipped":
                entry[k] = prev[k]
        found.append(entry)
        seen_slugs.add(slug)

    for p in found:
        if names[p["name"]] > 1:
            p["name"] = p["slug"]

    # Keep entries that disappeared from disk (e.g. deleted folder) so skipped/notes survive.
    for slug, prev in old.items():
        if slug in seen_slugs:
            continue
        kept = dict(prev)
        kept["present"] = False
        kept.setdefault("skipped", True)
        found.append(kept)

    found.sort(key=lambda p: p["name"])
    save_projects(out, found)
    print("| Проект | skipped | present | Корень | Промптов | Период |\n|---|---|---|---|---|---|")
    for p in found:
        print(f"| {p['name']} | {str(p.get('skipped', False)).lower()} | "
              f"{str(p.get('present', True)).lower()} | {p.get('root') or '—'} | "
              f"{p.get('prompts', '—')} | {p.get('first', '—')} — {p.get('last', '—')} |")
    print(f"\nСохранено: {projects_path(out)}")
    print("Новые проекты: skipped=false. Чтобы исключить: "
          "python3 …/effort_projects.py skip <name>")


def cmd_skip(out: str, names: list[str], value: bool) -> None:
    projects = load_projects(out)
    want = {n.lower() for n in names}
    hit = 0
    for p in projects:
        if p["name"].lower() in want or p["slug"].lower() in want:
            p["skipped"] = value
            hit += 1
            print(f"{p['name']}: skipped={value}")
    if hit != len(want):
        known = ", ".join(p["name"] for p in projects)
        sys.exit(f"Не все имена найдены. Известны: {known}")
    save_projects(out, projects)


def find_docs(root: str) -> list[str]:
    found = []
    readme = os.path.join(root, "README.md")
    if os.path.isfile(readme):
        found.append(readme)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = os.path.relpath(dirpath, root).count(os.sep) + (dirpath != root)
        dirnames[:] = [] if depth >= DOC_MAX_DEPTH else [d for d in dirnames if d not in DOC_SKIP_DIRS]
        found += [os.path.join(dirpath, f) for f in filenames if f in DOC_NAMES]
    return found


def cmd_docs(out: str) -> None:
    for p in active(load_projects(out)):
        if not p.get("root") or not os.path.isdir(p["root"]):
            print(f"{p['name']}: корень не найден, пропуск")
            continue
        dst = os.path.join(out, p["name"], "docs")
        if os.path.isdir(dst):
            for f in os.listdir(dst):
                os.remove(os.path.join(dst, f))
        os.makedirs(dst, exist_ok=True)
        docs = find_docs(p["root"])
        for src in docs:
            rel = os.path.relpath(src, p["root"]).replace(os.sep, "__")
            shutil.copyfile(src, os.path.join(dst, rel))
        print(f"{p['name']}: {', '.join(os.path.relpath(d, p['root']) for d in docs) or 'документов нет'}")


def write_time(p: dict, out: str, extra: list[str]) -> dict | None:
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "effort_time.py")
    if not p.get("root"):
        print(f"{p['name']}: корень не найден, пропуск")
        return None
    mirror = mirror_effort(out, p["name"])
    os.makedirs(mirror, exist_ok=True)
    cmd = [sys.executable, script, "--project", p["root"], "--transcripts", p["transcripts"],
           "--out", mirror, *extra]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603
    if r.returncode != 0:
        print(f"{p['name']}: {r.stderr.strip() or 'ошибка'}")
        return None
    canon = canon_effort(p["root"])
    assert canon is not None
    try:
        os.makedirs(canon, exist_ok=True)
        copy_files(mirror, canon, TIME_ARTIFACTS)
        # Prefer components already in the project over an older mirror copy.
        if os.path.isfile(os.path.join(canon, "components.json")):
            shutil.copy2(os.path.join(canon, "components.json"), os.path.join(mirror, "components.json"))
        where = f"{canon} + зеркало"
    except OSError as e:
        where = f"только зеркало ({e})"
    with open(os.path.join(mirror, "effort.json"), encoding="utf-8") as fh:
        eff = json.load(fh)
    print(f"{p['name']}: {eff['totals']['total_min'] / 60:.1f} ч → {where}")
    return eff


def write_summary(out: str, rows: list[dict], all_sessions: list) -> None:
    rows = sorted(rows, key=lambda x: -x["min"])
    total = sum(r["min"] for r in rows)
    union = sum(b - a for a, b in merge(all_sessions)) / 60
    lines = ["# Трудозатраты по проектам", "",
             f"Сумма по активным проектам: **{total / 60:.1f} ч**. Без двойного счёта одновременной "
             f"работы: **{union / 60:.1f} ч**.", "",
             "| Проект | Часы | Дней | Сессий | Промптов | Период |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['min'] / 60:.1f} | {r['days']} | {r['sessions']} | {r['prompts']} "
              f"| {r['period']} |" for r in rows]
    lines += ["", "Канон: `<корень_проекта>/.effort/`. Зеркало для агента: "
              f"`{out}/<имя>/effort/`.", "",
              "Проекты с `skipped: true` в сводку не входят."]
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


def cmd_time(out: str, extra: list[str]) -> None:
    rows, all_sessions = [], []
    for p in active(load_projects(out)):
        eff = write_time(p, out, extra)
        if not eff:
            continue
        days = eff["days"]
        rows.append({"name": p["name"], "min": eff["totals"]["total_min"], "days": len(days),
                     "sessions": len(eff["sessions"]), "prompts": eff["totals"]["prompts"],
                     "period": f"{days[0]['date']} — {days[-1]['date']}" if days else ""})
        all_sessions += [(datetime.fromisoformat(s["start"]).timestamp(),
                          datetime.fromisoformat(s["end"]).timestamp()) for s in eff["sessions"]]
    write_summary(out, rows, all_sessions)


def cmd_split(out: str) -> None:
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "effort_split.py")
    for p in active(load_projects(out)):
        cfg = find_components(p, out)
        ej = find_effort_json(p, out)
        if not cfg or not ej:
            print(f"{p['name']}: нет components.json или effort.json — нужен агент (команда 2 скилла)")
            continue
        # Apply into the mirror (writable from any context), then try to publish.
        mirror = mirror_effort(out, p["name"])
        os.makedirs(mirror, exist_ok=True)
        if os.path.dirname(cfg) != mirror:
            shutil.copy2(cfg, os.path.join(mirror, "components.json"))
        if os.path.dirname(ej) != mirror:
            shutil.copy2(ej, os.path.join(mirror, "effort.json"))
        r = subprocess.run(  # noqa: S603
            [sys.executable, script, "apply", os.path.join(mirror, "effort.json"),
             os.path.join(mirror, "components.json")],
            capture_output=True, text=True, check=False)
        if r.returncode != 0:
            print(f"{p['name']}: {r.stderr.strip() or r.stdout.strip() or 'ошибка'}")
            continue
        with open(os.path.join(mirror, "paths.md"), "w", encoding="utf-8") as pf:
            subprocess.run(  # noqa: S603
                [sys.executable, script, "paths", os.path.join(mirror, "effort.json")],
                check=False, stdout=pf)
        published = ""
        canon = canon_effort(p.get("root"))
        if canon:
            try:
                done = copy_files(mirror, canon, SYNC_ARTIFACTS)
                published = f" → {canon} ({', '.join(done)})"
            except OSError as e:
                published = f" (канон недоступен: {e})"
        print(f"{p['name']}: split ok{published}")
        for line in (r.stdout or "").splitlines():
            if line.startswith("|") or line.startswith("Итого"):
                print(f"  {line}")
    cmd_rollup(out)


def bundle_extras(mirror: str, canon: str) -> None:
    """Copy components.json into the project and rewrite extra.effort paths to local copies
    under .effort/extra/, so the split stays self-contained after publish."""
    src = os.path.join(mirror, "components.json")
    if not os.path.isfile(src):
        return
    with open(src, encoding="utf-8") as fh:
        cfg = json.load(fh)
    extras = cfg.get("extra") or []
    if not extras:
        shutil.copy2(src, os.path.join(canon, "components.json"))
        return
    extra_dir = os.path.join(canon, "extra")
    os.makedirs(extra_dir, exist_ok=True)
    base = os.path.dirname(src)
    new_extras = []
    for x in extras:
        x = dict(x)
        if "effort" in x:
            abs_src = x["effort"] if os.path.isabs(x["effort"]) else os.path.normpath(os.path.join(base, x["effort"]))
            dst_name = os.path.basename(os.path.dirname(abs_src)) + "_effort.json"
            if not os.path.isfile(abs_src):
                print(f"  warning: extra not found: {abs_src}")
            else:
                shutil.copy2(abs_src, os.path.join(extra_dir, dst_name))
                x["effort"] = os.path.join("extra", dst_name)
        new_extras.append(x)
    cfg["extra"] = new_extras
    with open(os.path.join(canon, "components.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def cmd_publish(out: str) -> None:
    for p in active(load_projects(out)):
        mirror = mirror_effort(out, p["name"])
        canon = canon_effort(p.get("root"))
        if not canon or not os.path.isdir(mirror):
            print(f"{p['name']}: нечего публиковать")
            continue
        try:
            done = copy_files(mirror, canon, tuple(n for n in SYNC_ARTIFACTS if n != "components.json"))
            bundle_extras(mirror, canon)
            if os.path.isfile(os.path.join(mirror, "components.json")):
                done = list(done) + ["components.json"]
            print(f"{p['name']}: {', '.join(done) or 'пусто'} → {canon}")
        except OSError as e:
            print(f"{p['name']}: не удалось записать {canon}: {e}")


def cmd_pull(out: str) -> None:
    for p in active(load_projects(out)):
        canon = canon_effort(p.get("root"))
        if not canon or not os.path.isdir(canon):
            print(f"{p['name']}: нет {EFFORT_DIRNAME}/")
            continue
        done = copy_files(canon, mirror_effort(out, p["name"]), SYNC_ARTIFACTS)
        print(f"{p['name']}: {', '.join(done) or 'пусто'} → зеркало")


def cmd_rollup(out: str) -> None:
    """Final catalog for the estimator: heterogeneous components per project → one JSON."""
    projects_out = []
    missing = []
    for p in active(load_projects(out)):
        split_path = None
        effort_path = None
        for d in (mirror_effort(out, p["name"]), canon_effort(p.get("root"))):
            if not d:
                continue
            if split_path is None and os.path.isfile(os.path.join(d, "effort_split.json")):
                split_path = os.path.join(d, "effort_split.json")
            if effort_path is None and os.path.isfile(os.path.join(d, "effort.json")):
                effort_path = os.path.join(d, "effort.json")
        if not split_path:
            missing.append(p["name"])
            continue
        with open(split_path, encoding="utf-8") as fh:
            split = json.load(fh)
        period = ""
        prompts = None
        if effort_path:
            with open(effort_path, encoding="utf-8") as fh:
                eff = json.load(fh)
            days = eff.get("days") or []
            if days:
                period = f"{days[0]['date']} — {days[-1]['date']}"
            prompts = eff.get("totals", {}).get("prompts")
        components = []
        total_min = 0.0
        for row in split.get("rows") or []:
            m = float(row.get("min") or 0)
            total_min += m
            components.append({
                "name": row["component"],
                "min": round(m, 1),
                "h": round(m / 60, 2),
                "share": row.get("share"),
                "prompts": row.get("prompts"),
                "first_day": row.get("first_day") or "",
                "last_day": row.get("last_day") or "",
            })
        projects_out.append({
            "name": p["name"],
            "root": p.get("root"),
            "period": period,
            "prompts": prompts,
            "total_min": round(total_min, 1),
            "total_h": round(total_min / 60, 2),
            "components": components,
        })
    projects_out.sort(key=lambda x: -x["total_min"])
    grand = sum(x["total_min"] for x in projects_out)
    catalog = {
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_min": round(grand, 1),
        "total_h": round(grand / 60, 2),
        "project_count": len(projects_out),
        "projects": projects_out,
        "missing_split": missing,
    }
    path = os.path.join(out, "components_catalog.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"Итого {catalog['total_h']} ч по {catalog['project_count']} проектам → {path}")
    if missing:
        print("Нет effort_split.json (нужен split): " + ", ".join(missing))


def main() -> int:
    ap = argparse.ArgumentParser(description="Трудозатраты по всем проектам Cursor.")
    ap.add_argument("--out", default="agent_docs/drafts/proj_data",
                    help="каталог зеркала + projects.json (по умолчанию agent_docs/drafts/proj_data)")
    ap.add_argument("--base", default=os.path.expanduser("~/.cursor/projects"),
                    help="каталог проектов Cursor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", help="найти/обновить проекты; сохранить skipped")
    sk = sub.add_parser("skip", help="исключить проект из docs/time/split/summary")
    sk.add_argument("names", nargs="+")
    uk = sub.add_parser("unskip", help="вернуть проект в обработку")
    uk.add_argument("names", nargs="+")
    sub.add_parser("docs", help="копии docs в зеркало (владелец)")
    sub.add_parser("time", help="пересчёт времени; лишние флаги → effort_time.py")
    sub.add_parser("split", help="применить components.json без агента")
    sub.add_parser("publish", help="зеркало → <root>/.effort/ (владелец)")
    sub.add_parser("pull", help="<root>/.effort/ → зеркало")
    sub.add_parser("rollup", help="собрать components_catalog.json по модулям всех проектов")
    a, extra = ap.parse_known_args()
    if a.cmd == "scan":
        cmd_scan(a.base, a.out)
    elif a.cmd == "skip":
        cmd_skip(a.out, a.names, True)
    elif a.cmd == "unskip":
        cmd_skip(a.out, a.names, False)
    elif a.cmd == "docs":
        cmd_docs(a.out)
    elif a.cmd == "time":
        cmd_time(a.out, extra)
    elif a.cmd == "split":
        cmd_split(a.out)
    elif a.cmd == "publish":
        cmd_publish(a.out)
    elif a.cmd == "pull":
        cmd_pull(a.out)
    else:
        cmd_rollup(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
