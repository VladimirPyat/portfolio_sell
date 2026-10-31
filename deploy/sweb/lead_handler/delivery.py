"""Повторная отправка спула: истечение по сроку, пакетная отправка, остановка на первом сбое."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from lead_handler.config import LeadConfig
from lead_handler.fsutil import file_lock
from lead_handler.log import MetaLog
from lead_handler.mailer import SEND_ERRORS, Sender, build_lead_message
from lead_handler.spool import Spool


@dataclass(frozen=True)
class FlushResult:
    """Итог прохода по спулу; `error_class` — класс первой ошибки SMTP (если была)."""

    sent: int = 0
    expired: int = 0
    remaining: int = 0
    error_class: str | None = None
    skipped_locked: bool = False

    @property
    def smtp_failed(self) -> bool:
        return self.error_class is not None


def expire_spool(spool: Spool, cfg: LeadConfig, now: datetime, log: MetaLog) -> int:
    """Удалить заявки старше `spool_retention_days` (событие `expired`)."""
    cutoff = now - timedelta(days=cfg.spool_retention_days)
    expired = 0
    for path in spool.paths():
        try:
            entry = spool.load(path)
            received = entry.received_at
            lead_id = entry.lead_id
        except (OSError, ValueError, KeyError):
            received = datetime.fromtimestamp(path.stat().st_mtime, tz=now.tzinfo)
            lead_id = path.stem
        if received < cutoff:
            spool.remove(path)
            log.event("expired", lead_id=lead_id)
            expired += 1
    return expired


def flush_spool(
    spool: Spool,
    cfg: LeadConfig,
    env: Mapping[str, str],
    sender: Sender,
    now: datetime,
    log: MetaLog,
    batch: int | None,
) -> FlushResult:
    """Отправить до `batch` заявок (None — все); на первой ошибке SMTP остановиться.

    Параллельный проход (другой CGI-процесс, cron) держит блокировку → этот пропускается.
    """
    if not spool.directory.is_dir():
        return FlushResult()
    with file_lock(spool.lock_path, blocking=False) as acquired:
        if not acquired:
            return FlushResult(skipped_locked=True)
        expired = expire_spool(spool, cfg, now, log)
        paths = spool.paths()
        todo = paths if batch is None else paths[:batch]
        sent = 0
        for path in todo:
            try:
                entry = spool.load(path)
            except (OSError, ValueError, KeyError) as exc:
                log.event("spool_unreadable", level="WARNING", error=type(exc).__name__)
                continue
            message = build_lead_message(entry.lead_id, entry.lead, entry.received_at, env)
            try:
                sender.send(message)
            except SEND_ERRORS as exc:
                error = type(exc).__name__
                log.event("retry_failed", lead_id=entry.lead_id, smtp_error=error)
                return FlushResult(sent, expired, len(paths) - sent, error)
            spool.remove(path)
            log.event("retry_sent", lead_id=entry.lead_id)
            sent += 1
        return FlushResult(sent=sent, expired=expired, remaining=len(paths) - sent)
