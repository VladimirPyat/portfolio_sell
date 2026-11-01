"""Builds an `Assistant` on the fixture KB with fake LLM clients and a temp traces dir."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from assistant import Assistant, MissLog, MissRegistry, SessionStore, Templates
from core.settings import ChatConfig
from kb import KnowledgeBase
from tests.chat_support import KB_FIXTURE, Clock, FakeLLM

LEAD = "/lead.html"
MSK = ZoneInfo("Europe/Moscow")


@dataclass
class Rig:
    assistant: Assistant
    cls: FakeLLM
    ans: FakeLLM
    clock: Clock
    traces: Path


def build_rig(tmp_path: Path, *, enabled: bool = True, chat: ChatConfig | None = None,
              clock: Clock | None = None) -> Rig:
    clock = clock or Clock()
    cfg = chat or ChatConfig()
    cls, ans = FakeLLM(model="fake-cls"), FakeLLM(model="fake-ans")
    traces = tmp_path / "traces"
    assistant = Assistant(
        KnowledgeBase.load(KB_FIXTURE, LEAD),
        Templates.load(KB_FIXTURE / "site" / "assistant.md", LEAD),
        SessionStore(max_messages=cfg.history_max_messages,
                     ttl=timedelta(minutes=cfg.session_ttl_minutes),
                     max_sessions=cfg.max_sessions, clock=clock),
        MissRegistry(ttl=timedelta(minutes=cfg.miss_registry_ttl_minutes), clock=clock),
        MissLog(traces_dir=traces, tz=MSK, enabled=enabled, clock=clock),
        cls, ans, cfg, lead_form_path=LEAD, clock=clock,
    )
    return Rig(assistant, cls, ans, clock, traces)


@pytest.fixture()
def rig(tmp_path: Path) -> Rig:
    return build_rig(tmp_path)
