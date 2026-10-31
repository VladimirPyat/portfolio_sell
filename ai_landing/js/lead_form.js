/**
 * Lead form (lead.html): sets form_ts, posts same-origin with Accept: application/json,
 * shows the lead ID on success and error texts by code. Without JS the form posts
 * normally and the handler redirects to thanks.html.
 * Texts: content/site/lead_form.md. No secrets, no third-party scripts.
 */
(function () {
  "use strict";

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
