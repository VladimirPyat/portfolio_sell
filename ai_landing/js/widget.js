/**
 * Chat widget shell (S0): PD warning, redact-before-send, session history.
 * Live API chat arrives in S1 — API_BASE is a placeholder.
 */
(function () {
  "use strict";

  // Placeholder until backend chat ships (S1). Do not put secrets here.
  const API_BASE = "http://127.0.0.1:8080";
  const STORAGE_KEY = "ps_widget_history_v1";

  function loadHistory() {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch (_e) {
      return [];
    }
  }

  function saveHistory(items) {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(-40)));
    } catch (_e) {
      /* ignore quota */
    }
  }

  function el(id) {
    return document.getElementById(id);
  }

  function appendMsg(container, role, text) {
    const node = document.createElement("div");
    node.className =
      "widget__msg " + (role === "user" ? "widget__msg--user" : "widget__msg--bot");
    node.textContent = text;
    container.appendChild(node);
    container.scrollTop = container.scrollHeight;
  }

  function init() {
    const root = el("site-widget");
    if (!root || !window.PdRedact) return;

    const toggle = el("widget-toggle");
    const form = el("widget-form");
    const input = el("widget-input");
    const messages = el("widget-messages");
    const notice = el("widget-redact-notice");

    const history = loadHistory();
    history.forEach(function (item) {
      appendMsg(messages, item.role, item.text);
    });

    if (history.length === 0) {
      appendMsg(
        messages,
        "bot",
        "Я помощник для вашего сайта: FAQ, ассортимент, путь к демо-КП. " +
          "Сейчас чат в режиме оболочки — живые ответы подключим на следующем этапе. " +
          "Для заявки — кнопка «Оставить заявку» ниже."
      );
    }

    toggle.addEventListener("click", function () {
      root.classList.toggle("widget--open");
    });

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      const raw = (input.value || "").trim();
      if (!raw) return;

      const result = window.PdRedact.redactText(raw);
      const redacted = result.text_redacted;
      const changed = redacted !== raw;

      appendMsg(messages, "user", redacted);
      history.push({ role: "user", text: redacted });

      if (changed) {
        notice.hidden = false;
        notice.textContent =
          "Персональные данные в сообщении заменены на плейсхолдеры перед отправкой.";
      } else {
        notice.hidden = true;
      }

      // S0: no live chat route. Keep redacted history only; API_BASE reserved for S1.
      appendMsg(
        messages,
        "bot",
        "Пока API чата не подключено (" +
          API_BASE +
          "). Для связи: Telegram или email на странице контактов. " +
          "Оффер: демо помощника под ваш сайт — можно набросать сценарий за вечер."
      );
      history.push({
        role: "bot",
        text: "shell-ack",
      });
      saveHistory(history);
      input.value = "";
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
