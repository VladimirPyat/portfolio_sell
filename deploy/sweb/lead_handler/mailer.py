"""Письмо владельцу: тема «Заявка #<id> с сайта» без ПД, тело — поля заявки (UTF-8, plain text)."""

from __future__ import annotations

import smtplib
import ssl
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Protocol

from lead_handler.config import MAIL_TO_VAR, SMTP_PASSWORD_VAR, SMTP_USER_VAR, LeadConfig
from lead_handler.validate import Lead

# Yandex: 465 = implicit TLS (default); 587 = STARTTLS (fallback if the host blocks 465).
STARTTLS_PORT = 587
MSK = timezone(timedelta(hours=3), "МСК")
TIME_FORMAT = "%Y-%m-%d %H:%M"

SEND_ERRORS: tuple[type[BaseException], ...] = (smtplib.SMTPException, OSError)

FIELD_LABELS = (
    ("phone", "Телефон"),
    ("email", "Email"),
    ("telegram", "Telegram"),
    ("max", "MAX"),
    ("name", "Имя"),
    ("message", "Сообщение"),
)


class Sender(Protocol):
    """Отправитель писем (в тестах подменяется фейком)."""

    def send(self, message: EmailMessage) -> None: ...


class SmtpSender:
    """SMTP с TLS (`SMTP_SSL`, на порту 587 — STARTTLS) и таймаутом из конфига."""

    def __init__(self, host: str, port: int, timeout_s: int, user: str, password: str) -> None:
        self.host = host
        self.port = port
        self.timeout_s = timeout_s
        self.user = user
        self._password = password

    def send(self, message: EmailMessage) -> None:
        context = ssl.create_default_context()
        if self.port == STARTTLS_PORT:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout_s) as client:
                client.starttls(context=context)
                client.login(self.user, self._password)
                client.send_message(message)
            return
        with smtplib.SMTP_SSL(
            self.host, self.port, timeout=self.timeout_s, context=context
        ) as client:
            client.login(self.user, self._password)
            client.send_message(message)


def smtp_sender(cfg: LeadConfig, env: Mapping[str, str]) -> Sender:
    """Отправитель из конфига + env (логин/пароль приложения Яндекса)."""
    return SmtpSender(
        host=cfg.smtp_host,
        port=cfg.smtp_port,
        timeout_s=cfg.smtp_timeout_s,
        user=env.get(SMTP_USER_VAR, "").strip(),
        password=env.get(SMTP_PASSWORD_VAR, "").strip(),
    )


def format_received(received_at: datetime) -> str:
    """Время получения: МСК и UTC."""
    msk = received_at.astimezone(MSK).strftime(TIME_FORMAT)
    utc = received_at.astimezone(UTC).strftime(TIME_FORMAT)
    return f"{msk} МСК ({utc} UTC)"


def _base_message(subject: str, env: Mapping[str, str]) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = env.get(SMTP_USER_VAR, "").strip()
    message["To"] = env.get(MAIL_TO_VAR, "").strip()
    return message


def build_lead_message(
    lead_id: str, lead: Lead, received_at: datetime, env: Mapping[str, str]
) -> EmailMessage:
    """Письмо о заявке; Reply-To = email клиента, если указан."""
    message = _base_message(f"Заявка #{lead_id} с сайта", env)
    if lead.email:
        message["Reply-To"] = lead.email
    values = lead.to_dict()
    lines = [f"Заявка #{lead_id}", ""]
    for key, label in FIELD_LABELS:
        value = values.get(key, "")
        if not value:
            continue
        if "\n" in value:
            lines.extend([f"{label}:", value])
        else:
            lines.append(f"{label}: {value}")
    lines.extend(["", f"Получено: {format_received(received_at)}"])
    message.set_content("\n".join(lines) + "\n", charset="utf-8")
    return message


def build_test_message(lead_id: str, now: datetime, env: Mapping[str, str]) -> EmailMessage:
    """Проверочное письмо без ПД (`selftest --send`, live-тест)."""
    message = _base_message(f"Проверка доставки #{lead_id}", env)
    message.set_content(
        f"Проверка доставки #{lead_id}\n\n"
        "Тестовое письмо обработчика формы заявки. Персональных данных нет.\n"
        f"Отправлено: {format_received(now)}\n",
        charset="utf-8",
    )
    return message
