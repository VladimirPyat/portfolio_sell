/**
 * Lead form (lead.html): sets form_ts, posts same-origin with Accept: application/json,
 * shows the lead ID on success and error texts by code. Without JS the form posts
 * normally and the handler redirects to thanks.html.
 * Chat hand-off (S1): a pending KB miss from widget.js prefills #lead-message; after a
 * successful submit the EU API gets POST /chat/miss/{miss_id}/form_sent with session_id only —
 * never form values.
 * Texts: content/site/lead_form.md, hand-off note: content/site/widget.md.
 * No secrets, no third-party scripts.
 */
(function () {
  "use strict";

  var KEY_MISS = "ps_chat_miss_v1";
  var PREFILL_NOTE = "Вопрос из чата подставлен — можно отредактировать.";

  var ERROR_TEXTS = {
    invalid:
      "Проверьте поля формы: телефон — от 10 до 15 цифр, email — в формате name@example.ru.",
    consent_required:
      "Отметьте согласие на обработку персональных данных — без него заявку отправить нельзя.",
    forbidden:
      "Форму не удалось отправить с этой страницы. Откройте форму заново и повторите.",
    limit:
      "С вашего адреса сегодня уже отправлено несколько заявок. Попробуйте завтра или напишите напрямую.",
    unavailable: "Форма временно недоступна. Напишите напрямую — отвечу как можно скорее.",
    network: "Не удалось связаться с сервером. Проверьте подключение или напишите напрямую."
  };
  var SHOW_CONTACTS = { limit: true, unavailable: true, network: true };
  var FIELD_LABELS = {
    phone: "Телефон",
    email: "Email",
    telegram: "Telegram",
    max: "MAX",
    name: "Как к вам обращаться",
    message: "Коротко о задаче"
  };

  function el(id) {
    return document.getElementById(id);
  }

  function clearInvalid(form) {
    var marked = form.querySelectorAll('[aria-invalid="true"]');
    for (var i = 0; i < marked.length; i += 1) {
      marked[i].removeAttribute("aria-invalid");
    }
  }

  function showError(code, fields, form, status, fallback) {
    var text = ERROR_TEXTS[code] || ERROR_TEXTS.unavailable;
    if (code === "invalid" && fields && fields.length) {
      var names = [];
      fields.forEach(function (name) {
        var input = form.elements.namedItem(name);
        if (input && input.setAttribute) input.setAttribute("aria-invalid", "true");
        names.push(FIELD_LABELS[name] || name);
      });
      text = "Проверьте поля: " + names.join(", ") + ". " + text;
    }
    status.textContent = text;
    status.hidden = false;
    fallback.hidden = !SHOW_CONTACTS[code];
  }

  function readMiss() {
    try {
      var miss = JSON.parse(sessionStorage.getItem(KEY_MISS) || "null");
      if (
        miss &&
        typeof miss.miss_id === "string" &&
        miss.miss_id &&
        typeof miss.session_id === "string" &&
        miss.session_id
      ) {
        return miss;
      }
    } catch (_e) {
      /* storage disabled or corrupt value: no hand-off */
    }
    return null;
  }

  function clearMiss() {
    try {
      sessionStorage.removeItem(KEY_MISS);
    } catch (_e) {
      /* storage disabled */
    }
  }

  function prefillFromChat(miss) {
    var message = el("lead-message");
    if (!miss || !message || message.value || typeof miss.question !== "string") return;
    var limit = message.maxLength > 0 ? message.maxLength : miss.question.length;
    var question = miss.question.trim().slice(0, limit);
    if (!question) return;
    message.value = question;
    var note = document.createElement("p");
    note.className = "lead-form__prefill-note";
    note.textContent = PREFILL_NOTE;
    message.parentNode.insertBefore(note, message.nextSibling);
  }

  function markFormSent() {
    var miss = readMiss();
    var cfg = window.AgentsLabConfig || {};
    var apiBase = String(cfg.apiBase || "").replace(/\/+$/, "");
    if (!miss || !apiBase) {
      clearMiss();
      return;
    }
    fetch(apiBase + "/chat/miss/" + encodeURIComponent(miss.miss_id) + "/form_sent", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: miss.session_id }),
      keepalive: true
    })
      .catch(function () {
        /* marker is best effort: the lead itself is already sent */
      })
      .then(clearMiss);
  }

  function init() {
    var form = el("lead-form");
    if (!form) return;
    var ts = el("lead-form-ts");
    var status = el("lead-status");
    var submit = el("lead-submit");
    var success = el("lead-success");
    var successId = el("lead-success-id");
    var fallback = el("lead-fallback");

    if (ts) ts.value = String(Date.now());

    if (!window.fetch || !window.URLSearchParams || !window.FormData) return;

    prefillFromChat(readMiss());

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      clearInvalid(form);
      status.hidden = true;
      fallback.hidden = true;
      submit.disabled = true;

      fetch(form.getAttribute("action"), {
        method: "POST",
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"
        },
        body: new URLSearchParams(new FormData(form)).toString()
      })
        .then(function (resp) {
          return resp.json().catch(function () {
            return { ok: false, error: "unavailable" };
          });
        })
        .then(function (data) {
          if (data && data.ok) {
            form.hidden = true;
            successId.textContent = "#" + (data.lead_id || "");
            success.hidden = false;
            success.scrollIntoView({ behavior: "smooth", block: "start" });
            markFormSent();
            return;
          }
          showError((data && data.error) || "unavailable", data && data.fields, form, status, fallback);
        })
        .catch(function () {
          showError("network", null, form, status, fallback);
        })
        .then(function () {
          submit.disabled = false;
        });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
