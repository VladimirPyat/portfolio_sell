/**
 * Site chat widget (S1): builds its own markup on every page, shows the PD note,
 * redacts before send (PdRedact), talks to POST /chat with a server-side session,
 * renders replies as text (anchors only for [text](/path) and [text](http(s)://…)),
 * hands KB misses over to /lead.html. The widget never collects contacts.
 * Config: js/config.js (window.AgentsLabConfig). Texts: content/site/widget.md (hand-synced);
 * contacts: content/site/contacts.md. No secrets, no third-party scripts.
 */
(function () {
  "use strict";

  var CFG = window.AgentsLabConfig || {};
  var API_BASE = String(CFG.apiBase || "").replace(/\/+$/, "");
  var MAX_CHARS = Number(CFG.maxMessageChars) > 0 ? Number(CFG.maxMessageChars) : 1000;

  var KEY_SESSION = "ps_chat_session_v1";
  var KEY_HISTORY = "ps_widget_history_v1";
  var KEY_MISS = "ps_chat_miss_v1";
  var HISTORY_MAX = 40;

  var LEAD_PATH = "/lead.html";
  var POLICY_PATH = "/policy.html";
  var TELEGRAM_URL = "https://t.me/v_pyatnitsky";
  var EMAIL_URL = "mailto:vpyatnitsky@yandex.ru";

  // Source: content/site/widget.md — keep in sync by hand.
  var TEXTS = {
    title: "Помощник по сайту и разработке",
    subtitle: "Кейсы · FAQ · заказ разработки",
    greeting:
      "Здравствуйте! Отвечу на вопросы о кейсах, сроках, стоимости и заказе разработки " +
      "ИИ-помощника. Демо за вечер: набросаем рабочий сценарий помощника под ваш сайт.",
    warning:
      "Сообщения маскируются автоматически: телефоны, email и Telegram заменяются метками. " +
      "Имена и адреса маскировка может не распознать — пожалуйста, не вводите в чат " +
      "персональные данные. Контакты — только через «Оставить заявку».",
    policyLink: "Как мы обрабатываем данные",
    redacted: "Персональные данные в сообщении заменены на метки перед отправкой.",
    placeholder: "Вопрос без персональных данных",
    send: "Отправить",
    toggle: "Чат",
    typing: "Печатаю…",
    estimate: "Оценить ТЗ",
    lead: "Оставить заявку",
    telegram: "Telegram",
    email: "Email",
    feedback: "Отправить вопрос владельцу",
    estimateHint: "Опишите задачу через кнопку „Оценить ТЗ“",
    estimateBusy: "Готовлю оценку…",
    estimateUnavailable:
      "Сейчас оценка недоступна. Опишите задачу в форме заявки — обсудим сроки и бюджет.",
    chatLeft: "Осталось сообщений на сегодня: ",
    errEmpty: "Напишите вопрос — пустое сообщение не отправляется.",
    errTooLong: "Сообщение длиннее {max} символов — сократите его, пожалуйста.",
    errLimit:
      "Лимит сообщений на сегодня исчерпан. Задайте вопрос через форму заявки — отвечу лично.",
    errUnavailable:
      "Сейчас не получается ответить. Попробуйте позже или оставьте заявку — отвечу лично. " +
      "Можно написать напрямую в Telegram или на email."
  };

  // [text](/path) or [text](http(s)://…); everything else stays plain text.
  var LINK_RE = /\[([^\]\n]{1,200})\]\((\/[^\s()]*|https?:\/\/[^\s()]+)\)/g;

  function readJson(key) {
    try {
      var raw = sessionStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (_e) {
      return null;
    }
  }

  function writeJson(key, value) {
    try {
      sessionStorage.setItem(key, JSON.stringify(value));
    } catch (_e) {
      /* storage full or disabled: the chat still works without persistence */
    }
  }

  function readSession() {
    var sid = readJson(KEY_SESSION);
    return typeof sid === "string" && sid ? sid : null;
  }

  function loadHistory() {
    var items = readJson(KEY_HISTORY);
    if (!items || !items.forEach) return [];
    return items.filter(function (item) {
      return item && (item.role === "user" || item.role === "bot") && typeof item.text === "string";
    });
  }

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function makeLink(className, href, text, external) {
    var a = make("a", className, text);
    a.setAttribute("href", href);
    if (external) {
      a.setAttribute("target", "_blank");
      a.setAttribute("rel", "noopener");
    }
    return a;
  }

  function appendRich(parent, text) {
    var last = 0;
    var match;
    LINK_RE.lastIndex = 0;
    while ((match = LINK_RE.exec(text)) !== null) {
      var href = match[2];
      if (href.indexOf("//") === 0) continue;
      if (match.index > last) {
        parent.appendChild(document.createTextNode(text.slice(last, match.index)));
      }
      var external = href.charAt(0) !== "/";
      parent.appendChild(makeLink("widget__link", href, match[1], external));
      last = match.index + match[0].length;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }

  function buildUi() {
    var root = document.getElementById("site-widget");
    if (!root) {
      root = make("div", "widget");
      root.id = "site-widget";
      document.body.appendChild(root);
    }
    while (root.firstChild) root.removeChild(root.firstChild);

    var panel = make("div", "widget__panel");
    panel.id = "widget-panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", TEXTS.title);

    var header = make("div", "widget__header");
    header.appendChild(make("h2", "widget__title", TEXTS.title));
    header.appendChild(make("p", "widget__subtitle", TEXTS.subtitle));

    var messages = make("div", "widget__messages");
    messages.id = "widget-messages";
    messages.setAttribute("aria-live", "polite");

    var notice = make("p", "widget__notice");
    notice.id = "widget-redact-notice";
    notice.hidden = true;

    var hint = make("p", "widget__hint");
    hint.setAttribute("role", "status");
    hint.hidden = true;

    var warning = make("p", "widget__warning", TEXTS.warning + " ");
    warning.appendChild(makeLink("widget__link", POLICY_PATH, TEXTS.policyLink, false));

    var form = make("form", "widget__form");
    form.id = "widget-form";
    var input = make("input", "widget__input ym-disable-keys");
    input.id = "widget-input";
    input.type = "text";
    input.name = "message";
    input.autocomplete = "off";
    input.maxLength = MAX_CHARS;
    input.placeholder = TEXTS.placeholder;
    input.setAttribute("aria-label", TEXTS.placeholder);
    var send = make("button", "btn btn--primary widget__send", TEXTS.send);
    send.type = "submit";
    form.appendChild(input);
    form.appendChild(send);

    var left = make("p", "widget__left");
    left.hidden = true;

    var actions = make("div", "widget__contacts");
    var estimate = make("button", "btn btn--ghost widget__estimate", TEXTS.estimate);
    estimate.type = "button";
    actions.appendChild(estimate);
    actions.appendChild(makeLink("btn btn--primary", LEAD_PATH, TEXTS.lead, false));
    actions.appendChild(makeLink("btn btn--ghost", TELEGRAM_URL, TEXTS.telegram, true));
    actions.appendChild(makeLink("btn btn--ghost", EMAIL_URL, TEXTS.email, false));

    panel.appendChild(header);
    panel.appendChild(messages);
    panel.appendChild(notice);
    panel.appendChild(hint);
    panel.appendChild(warning);
    panel.appendChild(form);
    panel.appendChild(left);
    panel.appendChild(actions);

    var toggle = make("button", "btn btn--primary widget__toggle", TEXTS.toggle);
    toggle.type = "button";
    toggle.id = "widget-toggle";
    toggle.setAttribute("aria-controls", panel.id);
    toggle.setAttribute("aria-expanded", "false");

    root.appendChild(panel);
    root.appendChild(toggle);

    return {
      root: root,
      messages: messages,
      notice: notice,
      hint: hint,
      form: form,
      input: input,
      send: send,
      left: left,
      estimate: estimate,
      toggle: toggle
    };
  }

  function init() {
    if (!window.PdRedact) return;
    var ui = buildUi();
    var history = loadHistory();
    var busy = false;

    function scrollDown() {
      ui.messages.scrollTop = ui.messages.scrollHeight;
    }

    function addMessage(role, text) {
      var node = make(
        "div",
        "widget__msg " + (role === "user" ? "widget__msg--user" : "widget__msg--bot")
      );
      if (role === "user") {
        node.textContent = text;
      } else {
        appendRich(node, text);
      }
      ui.messages.appendChild(node);
      scrollDown();
      return node;
    }

    function addBlock(node) {
      ui.messages.appendChild(node);
      scrollDown();
    }

    function remember(role, text) {
      history.push({ role: role, text: text });
      history = history.slice(-HISTORY_MAX);
      writeJson(KEY_HISTORY, history);
    }

    function showHint(text) {
      ui.hint.textContent = text;
      ui.hint.hidden = false;
    }

    function hideHint() {
      ui.hint.hidden = true;
      ui.hint.textContent = "";
    }

    function setLeft(value) {
      if (typeof value === "number" && value >= 0) {
        ui.left.textContent = TEXTS.chatLeft + value;
        ui.left.hidden = false;
      }
    }

    function setBusy(value) {
      busy = value;
      ui.input.disabled = value;
      ui.send.disabled = value;
      ui.estimate.disabled = value;
    }

    function addLeadCta(path, label) {
      var row = make("div", "widget__cta");
      var href = typeof path === "string" && path.charAt(0) === "/" ? path : LEAD_PATH;
      var text = typeof label === "string" && label ? label : TEXTS.lead;
      row.appendChild(makeLink("btn btn--primary", href, text, false));
      addBlock(row);
    }

    function requestEstimate() {
      if (busy) return;
      setBusy(true);
      var typing = make("div", "widget__msg widget__msg--bot widget__typing", TEXTS.estimateBusy);
      addBlock(typing);

      function finish(ok, data) {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        if (ok && data && typeof data.message === "string" && data.message) {
          addMessage("bot", data.message);
          remember("bot", data.message);
          var cta = data.cta;
          if (cta && typeof cta.path === "string" && cta.path.charAt(0) === "/") {
            addLeadCta(cta.path, typeof cta.label === "string" ? cta.label : TEXTS.lead);
          }
        } else {
          addMessage("bot", TEXTS.estimateUnavailable);
          remember("bot", TEXTS.estimateUnavailable);
          addLeadCta(LEAD_PATH, TEXTS.lead);
        }
        setBusy(false);
      }

      if (!window.fetch || !API_BASE) {
        finish(false, null);
        return;
      }
      var payload = { mode: "mock" };
      var sid = readSession();
      if (sid) payload.session_id = sid;

      fetch(API_BASE + "/estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      })
        .then(function (resp) {
          return resp.json().then(
            function (data) {
              return { ok: resp.ok, data: data };
            },
            function () {
              return { ok: false, data: null };
            }
          );
        })
        .then(
          function (res) {
            finish(res.ok, res.data);
          },
          function () {
            finish(false, null);
          }
        );
    }

    function addCta(withContacts) {
      var row = make("div", "widget__cta");
      row.appendChild(makeLink("btn btn--primary", LEAD_PATH, TEXTS.lead, false));
      if (withContacts) {
        row.appendChild(makeLink("btn btn--ghost", TELEGRAM_URL, TEXTS.telegram, true));
        row.appendChild(makeLink("btn btn--ghost", EMAIL_URL, TEXTS.email, false));
      }
      addBlock(row);
    }

    function addFeedbackButton(missId, sessionId, question) {
      var row = make("div", "widget__cta");
      var button = make("button", "btn btn--primary widget__feedback", TEXTS.feedback);
      button.type = "button";
      button.addEventListener("click", function () {
        writeJson(KEY_MISS, { miss_id: missId, session_id: sessionId, question: question });
        window.location.href = LEAD_PATH;
      });
      row.appendChild(button);
      addBlock(row);
    }

    function highlightEstimator() {
      ui.estimate.classList.add("widget__estimate--highlight");
      addBlock(make("p", "widget__msg-hint", TEXTS.estimateHint));
    }

    function handleResponse(ok, data, question) {
      var body = data || {};
      if (typeof body.session_id === "string" && body.session_id) {
        writeJson(KEY_SESSION, body.session_id);
      }
      setLeft(body.chat_left);
      if (ok && typeof body.reply === "string") {
        addMessage("bot", body.reply);
        remember("bot", body.reply);
        if (body.action === "feedback_form" && typeof body.miss_id === "string" && body.miss_id) {
          addFeedbackButton(body.miss_id, readSession(), question);
        } else if (body.action === "estimator") {
          highlightEstimator();
        }
        return;
      }
      var code = typeof body.error === "string" ? body.error : "internal";
      if (code === "empty") {
        showHint(TEXTS.errEmpty);
      } else if (code === "too_long") {
        showHint(TEXTS.errTooLong.replace("{max}", String(MAX_CHARS)));
      } else if (code === "limit_chat") {
        addMessage("bot", TEXTS.errLimit);
        addCta(false);
      } else {
        addMessage("bot", TEXTS.errUnavailable);
        addCta(true);
      }
    }

    function sendChat(message) {
      setBusy(true);
      var typing = make("div", "widget__msg widget__msg--bot widget__typing", TEXTS.typing);
      addBlock(typing);

      var payload = { message: message };
      var sid = readSession();
      if (sid) payload.session_id = sid;

      function finish(ok, data) {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        handleResponse(ok, data, message);
        setBusy(false);
        ui.input.focus();
      }

      if (!window.fetch || !API_BASE) {
        finish(false, null);
        return;
      }
      fetch(API_BASE + "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      })
        .then(function (resp) {
          return resp.json().then(
            function (data) {
              return { ok: resp.ok, data: data };
            },
            function () {
              return { ok: false, data: null };
            }
          );
        })
        .then(
          function (res) {
            finish(res.ok, res.data);
          },
          function () {
            finish(false, null);
          }
        );
    }

    history.forEach(function (item) {
      addMessage(item.role, item.text);
    });
    if (history.length === 0) addMessage("bot", TEXTS.greeting);

    ui.toggle.addEventListener("click", function () {
      var open = ui.root.classList.toggle("widget--open");
      ui.toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        scrollDown();
        ui.input.focus();
      }
    });

    ui.estimate.addEventListener("click", function () {
      requestEstimate();
    });

    ui.form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (busy) return;
      var raw = (ui.input.value || "").trim();
      if (!raw) {
        showHint(TEXTS.errEmpty);
        return;
      }
      if (raw.length > MAX_CHARS) {
        showHint(TEXTS.errTooLong.replace("{max}", String(MAX_CHARS)));
        return;
      }
      hideHint();

      var message = window.PdRedact.redactText(raw).text_redacted;
      if (message !== raw) {
        ui.notice.textContent = TEXTS.redacted;
        ui.notice.hidden = false;
      } else {
        ui.notice.hidden = true;
      }

      addMessage("user", message);
      remember("user", message);
      ui.input.value = "";
      sendChat(message);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
