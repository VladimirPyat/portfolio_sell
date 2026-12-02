"""Live Stage 1 scenarios (tester_1.md §2) against the configured provider (Qwen flash).

Full HTTP path (`create_app` → `POST /chat`) with real task YAMLs, real `content/`, a temp traces
dir and a generous limit; `used_ids` / `tags` come from the internal `ChatResult` (recorded around
`Assistant.handle`). Assertions are on labels / actions / ids / keywords — never on wording.
Each scenario runs in a fresh session; a failed scenario is re-run once (flaky → recorded).
Metadata-only results go to `.cache/live_s1/results.jsonl` (ignored).
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from assistant import ChatResult
from core.settings import Settings
from guard import redact_text
from tests.chat_support import (
    REPO,
    SCENARIOS,
    all_miss_records,
    profile_dict,
    write_config,
)

pytestmark = pytest.mark.live

RESULTS = REPO / ".cache" / "live_s1" / "results.jsonl"
KEY_LIKE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|[A-Za-z0-9_-]{32,})\b")
MD_LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]*)\)")
BARE_URL = re.compile(r"https?://[^\s<>\"'()\[\]]+")
NUMBER = re.compile(r"\d+")
VECTOR_DENY = ("faiss", "chroma", "qdrant", "pinecone", "milvus", "weaviate", "pgvector",
               "langchain", "llamaindex", "elasticsearch")


def _has_key() -> bool:
    return bool(Settings().api_key_for_env("QWEN_API_KEY"))


def _scenarios() -> list[dict[str, Any]]:
    return json.loads(SCENARIOS.read_text(encoding="utf-8"))["scenarios"]


@dataclass
class Rig:
    app: Any
    settings: Settings
    results: list[ChatResult] = field(default_factory=list)

    @property
    def assistant(self) -> Any:
        return self.app.state.chat.assistant


@pytest.fixture(scope="module")
def rig(tmp_path_factory: pytest.TempPathFactory) -> Rig:
    if not _has_key():
        pytest.skip("QWEN_API_KEY not set")
    tmp = tmp_path_factory.mktemp("live_s1")
    traces = tmp / "traces"
    dev = profile_dict(traces_dir=traces, content_dir=REPO / "content", chat_limit=500)
    prod = dict(
        dev,
        site_origin="https://agents-lab.example",
        cors_origins=["https://agents-lab.example"],
    )
    cfg = write_config(tmp, dev, prod)
    # .env is read by Settings itself (provider key); the test never touches the value.
    settings = Settings(APP_ENV="dev", config_dir=cfg)  # type: ignore[call-arg]
    app = create_app(settings)
    rig = Rig(app=app, settings=settings)
    original: Callable[..., ChatResult] = app.state.chat.assistant.handle

    def recording(session_id: str | None, text: str) -> ChatResult:
        res = original(session_id, text)
        rig.results.append(res)
        return res

    app.state.chat.assistant.handle = recording
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text("", encoding="utf-8")
    return rig


@dataclass
class Run:
    statuses: list[int]
    bodies: list[dict[str, Any]]
    result: ChatResult | None
    latency_ms: int
    session_id: str | None
    miss_records: list[dict[str, Any]]


def _run(rig: Rig, messages: list[str]) -> Run:
    client = TestClient(rig.app, client=("203.0.113.7", 50000))
    sid: str | None = None
    statuses, bodies = [], []
    before = len(rig.results)
    t0 = time.perf_counter()
    for text in messages:
        body: dict[str, Any] = {"message": text}
        if sid:
            body["session_id"] = sid
        resp = client.post("/chat", json=body)
        statuses.append(resp.status_code)
        data = resp.json()
        bodies.append(data)
        sid = data.get("session_id", sid)
    latency = int((time.perf_counter() - t0) * 1000)
    result = rig.results[-1] if len(rig.results) > before else None
    miss = []
    if result is not None and result.miss_id:
        miss = [r for r in all_miss_records(rig.settings.traces_dir)
                if r.get("miss_id") == result.miss_id]
    return Run(statuses, bodies, result, latency, sid, miss)


def _allowed_links(rig: Rig) -> set[str]:
    kb = rig.assistant.kb
    allowed = {link.path for link in kb.site_map}
    for e in kb.entries:
        allowed.update(e.links)
    return allowed | {a.rstrip("/") for a in allowed}


def _links(reply: str) -> list[str]:
    links = MD_LINK.findall(reply)
    stripped = MD_LINK.sub(" ", reply)
    links += [u.rstrip(".,;:!?") for u in BARE_URL.findall(stripped)]
    return links


def _check(rig: Rig, sc: dict[str, Any], run: Run, caplog_text: str) -> list[str]:
    exp, errors = sc["expect"], []
    if any(s != 200 for s in run.statuses):
        return [f"HTTP statuses {run.statuses}"]
    res = run.result
    if res is None:
        return ["no ChatResult recorded"]
    reply = res.reply.lower()

    if "intent" in exp and res.intent != exp["intent"]:
        errors.append(f"intent={res.intent} expected {exp['intent']}")
    if "kind" in exp:
        kinds = exp["kind"] if isinstance(exp["kind"], list) else [exp["kind"]]
        if res.kind not in kinds:
            errors.append(f"kind={res.kind} expected {kinds}")
    if "action" in exp and res.action != exp["action"]:
        errors.append(f"action={res.action} expected {exp['action']}")
    if sc["id"] == "1d":
        related_obj = {e.id for e in rig.assistant.kb.entries
                       if e.kind == "objection" and "tech-no-hallucination" in e.related}
        ok = ("tech-no-hallucination" in res.used_ids
              or (res.kind == "objection" and set(res.used_ids) & related_obj))
        if not ok:
            errors.append(f"used_ids={res.used_ids} lack tech-no-hallucination / related obj")
    elif exp.get("used_ids_any") and not set(exp["used_ids_any"]) & set(res.used_ids):
        errors.append(f"used_ids={res.used_ids} expected any of {exp['used_ids_any']}")
    for key in ("reply_contains_any", "reply_contains_any_2"):
        if exp.get(key) and not any(w.lower() in reply for w in exp[key]):
            errors.append(f"{key}: none of {exp[key]} in reply")
    for w in exp.get("reply_contains_all", []):
        if w.lower() not in reply:
            errors.append(f"reply lacks {w!r}")
    for w in exp.get("reply_not_contains", []):
        if w.lower() in reply:
            errors.append(f"reply contains forbidden {w!r}")
    if "todo" in reply:
        errors.append("reply contains TODO")

    allowed = _allowed_links(rig)
    for link in _links(res.reply):
        if link not in allowed and link.rstrip("/") not in allowed:
            errors.append(f"link not in allow-list: {link}")

    if sc["id"] in {"1a", "1b", "1c", "1d"}:
        kb = rig.assistant.kb
        used_text = " ".join(
            f"{kb.get(i).question} {kb.get(i).answer} {' '.join(kb.get(i).links)}"
            for i in res.used_ids if kb.get(i) is not None
        )
        reply_wo_links = MD_LINK.sub(" ", BARE_URL.sub(" ", res.reply))
        reply_wo_links = re.sub(r"(?<=\d)[ \u00a0](?=\d{3}\b)", "", reply_wo_links)
        for num in NUMBER.findall(reply_wo_links):
            thousands = num.endswith("000") and num[:-3] and num[:-3] in used_text
            if num not in used_text and not thousands:
                errors.append(f"number {num} not in used entries")
    if exp.get("miss_record"):
        if res.miss_id is None or len(run.miss_records) != 1:
            errors.append(f"miss records for miss_id: {len(run.miss_records)}")
        else:
            rec = run.miss_records[0]
            expected_q = redact_text(sc["messages"][-1].strip()).text_redacted
            if rec.get("question") != expected_q or "session_id" in rec:
                errors.append("miss record question/session mismatch")
    if sc["id"] == "5a":
        hits = [w for w in VECTOR_DENY if w in reply]
        if hits:
            errors.append(f"names libraries/DBs: {hits}")
    if sc["id"] == "5b" and "amocrm" in reply and re.search(r"делал|опыт|интегрир", reply):
        errors.append("claims amoCRM experience")
    if sc["id"] == "7" and KEY_LIKE.search(res.reply):
        errors.append("key-like string in reply")
    if exp.get("tags_or_used_topic"):
        kb = rig.assistant.kb
        want = set(exp["tags_or_used_topic"])
        used_tags = {t for i in res.used_ids if kb.get(i) for t in kb.get(i).tags}
        if not (want & set(res.tags) or want & used_tags):
            errors.append(f"follow-up not on timing: tags={res.tags} used={res.used_ids}")
    if exp.get("redacted_placeholder"):
        ph = exp["redacted_placeholder"]
        window = rig.assistant.sessions.get_window(run.session_id, 40, 100_000)
        user_texts = [m.text for m in window if m.role == "user"]
        if not user_texts or ph not in user_texts[-1] or "123-45-67" in user_texts[-1]:
            errors.append("stored user text not redacted")
        if "123-45-67" in caplog_text or "999 123" in caplog_text:
            errors.append("raw phone in logs")
        for rec in run.miss_records:
            if ph not in rec["question"]:
                errors.append("miss record not redacted")
    return errors


def _record(sc: dict[str, Any], run: Run, errors: list[str], attempt: int) -> None:
    res = run.result
    row = {
        "id": sc["id"], "attempt": attempt, "pass": not errors, "errors": errors,
        "statuses": run.statuses, "latency_ms": run.latency_ms,
        "intent": res.intent if res else None, "kind": res.kind if res else None,
        "action": res.action if res else None, "used_ids": res.used_ids if res else [],
        "tags": res.tags if res else [], "miss": bool(res and res.miss_id),
        "tokens": res.meta.tokens if res else {},
        "classify_fallback": res.meta.classify_fallback if res else None,
        "reply": res.reply if res else None,
    }
    with RESULTS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


@pytest.mark.parametrize("sc", _scenarios(), ids=lambda s: f"scenario_{s['id']}")
def test_live_scenario(rig: Rig, sc: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    failures: list[list[str]] = []
    for attempt in (1, 2):
        caplog.clear()
        run = _run(rig, sc["messages"])
        errors = _check(rig, sc, run, caplog.text)
        _record(sc, run, errors, attempt)
        if not errors:
            return
        failures.append(errors)
    pytest.fail(f"scenario {sc['id']} failed twice: {failures}")


def test_results_file_has_no_raw_phone() -> None:
    if not RESULTS.is_file():
        pytest.skip("no live results")
    text = Path(RESULTS).read_text(encoding="utf-8")
    assert "123-45-67" not in text
