"""Проверка полей формы и нормализация телефона. Чистые функции; значения полей не логируются."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from lead_handler.config import LeadConfig

FIELD_PHONE = "phone"
FIELD_EMAIL = "email"
FIELD_TELEGRAM = "telegram"
FIELD_MAX = "max"
FIELD_NAME = "name"
FIELD_MESSAGE = "message"
FIELD_CONSENT = "consent"
FIELD_HONEYPOT = "website"
FIELD_FORM_TS = "form_ts"
LEAD_FIELDS = (FIELD_PHONE, FIELD_EMAIL, FIELD_TELEGRAM, FIELD_MAX, FIELD_NAME, FIELD_MESSAGE)

RU_COUNTRY_CODE = "7"
RU_TRUNK_PREFIX = "8"
RU_NATIONAL_DIGITS = 10
RU_FULL_DIGITS = 11

_NON_DIGIT = re.compile(r"\D")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s.]+$")
# Control characters; multi-line text (message) may keep \t \n \r.
_CONTROL_SINGLE_LINE = re.compile(r"[\x00-\x1f\x7f]")
_CONTROL_MULTI_LINE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class Lead:
    """Принятая заявка (телефон уже нормализован `+<digits>`; пустая строка — поле не заполнено)."""

    phone: str
    email: str = ""
    telegram: str = ""
    max: str = ""
    name: str = ""
    message: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> Lead:
        values = {key: str(data.get(key) or "") for key in LEAD_FIELDS}
        return cls(**values)


@dataclass(frozen=True)
class ValidationResult:
    """`lead` при успехе; иначе `invalid_fields` — только имена полей."""

    lead: Lead | None
    invalid_fields: tuple[str, ...] = ()


def normalize_phone(raw: str, digits_min: int, digits_max: int) -> str | None:
    """Нормализовать телефон: только цифры; 11 цифр с ведущей 8 → 7; 10 цифр → префикс 7.

    Длина в `[digits_min, digits_max]` → `+<digits>`, иначе None.
    """
    digits = _NON_DIGIT.sub("", raw)
    if len(digits) == RU_FULL_DIGITS and digits.startswith(RU_TRUNK_PREFIX):
        digits = RU_COUNTRY_CODE + digits[1:]
    elif len(digits) == RU_NATIONAL_DIGITS:
        digits = RU_COUNTRY_CODE + digits
    if not digits_min <= len(digits) <= digits_max:
        return None
    return "+" + digits


def is_valid_email(value: str, max_length: int) -> bool:
    """Простая синтаксическая проверка email (без пробелов и переводов строк)."""
    return len(value) <= max_length and bool(_EMAIL.match(value))


def consent_given(form: Mapping[str, str]) -> bool:
    """Галочка согласия отмечена (любое непустое значение чекбокса)."""
    return bool(form.get(FIELD_CONSENT, "").strip())


def _single_line_ok(value: str, max_length: int) -> bool:
    return len(value) <= max_length and not _CONTROL_SINGLE_LINE.search(value)


def validate_lead(form: Mapping[str, str], cfg: LeadConfig) -> ValidationResult:
    """Проверить поля заявки; согласие проверяется отдельно (`consent_given`)."""
    invalid: list[str] = []
    values = {key: form.get(key, "").strip() for key in LEAD_FIELDS}

    raw_phone = values[FIELD_PHONE]
    phone = None
    if raw_phone and _single_line_ok(raw_phone, cfg.contact_max):
        phone = normalize_phone(raw_phone, cfg.phone_digits_min, cfg.phone_digits_max)
    if phone is None:
        invalid.append(FIELD_PHONE)

    email = values[FIELD_EMAIL]
    if email and not is_valid_email(email, cfg.email_max):
        invalid.append(FIELD_EMAIL)
    for key in (FIELD_TELEGRAM, FIELD_MAX):
        if values[key] and not _single_line_ok(values[key], cfg.contact_max):
            invalid.append(key)
    if values[FIELD_NAME] and not _single_line_ok(values[FIELD_NAME], cfg.name_max):
        invalid.append(FIELD_NAME)
    # Browsers submit textarea newlines as CRLF; maxlength counts them as one character.
    message = values[FIELD_MESSAGE].replace("\r\n", "\n")
    if message and (len(message) > cfg.message_max or _CONTROL_MULTI_LINE.search(message)):
        invalid.append(FIELD_MESSAGE)

    if invalid or phone is None:
        return ValidationResult(lead=None, invalid_fields=tuple(invalid))
    return ValidationResult(
        lead=Lead(
            phone=phone,
            email=email,
            telegram=values[FIELD_TELEGRAM],
            max=values[FIELD_MAX],
            name=values[FIELD_NAME],
            message=message,
        )
    )
