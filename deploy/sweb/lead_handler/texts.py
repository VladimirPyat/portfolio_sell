"""Русские тексты ответов без JS. Источник формулировок — `content/site/lead_form.md`."""

from __future__ import annotations

FORM_PATH = "/lead.html"
THANKS_PATH = "/thanks.html"

ERROR_TEXTS = {
    "invalid": (
        "Проверьте поля формы: телефон — от 10 до 15 цифр, email — в формате name@example.ru."
    ),
    "consent_required": (
        "Отметьте согласие на обработку персональных данных — без него заявку отправить нельзя."
    ),
    "forbidden": "Форму не удалось отправить с этой страницы. Откройте форму заново и повторите.",
    "limit": (
        "С вашего адреса сегодня уже отправлено несколько заявок. "
        "Попробуйте завтра или напишите напрямую."
    ),
    "unavailable": "Форма временно недоступна. Напишите напрямую — отвечу как можно скорее.",
    "method_not_allowed": "Заявка отправляется только со страницы формы.",
}

FALLBACK_CONTACTS_HTML = (
    '<a href="mailto:vpyatnitsky@yandex.ru">vpyatnitsky@yandex.ru</a> · '
    '<a href="https://t.me/v_pyatnitsky">Telegram @v_pyatnitsky</a>'
)

ERROR_PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex">
<title>Заявка не отправлена — Agents Lab</title>
</head>
<body>
<h1>Заявка не отправлена</h1>
<p>{text}</p>
<p>Контакты: {contacts}</p>
<p><a href="{form_path}">Вернуться к форме заявки</a></p>
</body>
</html>
"""


def error_page(code: str) -> str:
    """HTML-страница ошибки для клиента без JS (ссылка обратно на форму)."""
    text = ERROR_TEXTS.get(code, ERROR_TEXTS["unavailable"])
    return ERROR_PAGE.format(text=text, contacts=FALLBACK_CONTACTS_HTML, form_path=FORM_PATH)
