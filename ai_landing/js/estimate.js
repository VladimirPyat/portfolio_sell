/**
 * Estimate page: redacts TZ text, POSTs {mode:"mock", tz_text} to the estimate
 * API, and renders the server response as text. No canned success copy lives
 * in this file. Config: js/config.js (estimateBase, else apiBase).
 */
(function () {
  "use strict";

  var CFG = window.AgentsLabConfig || {};
  var API_BASE = String(CFG.estimateBase || CFG.apiBase || "").replace(/\/+$/, "");
  var MAX_TZ = 4000;
  var KEY_SESSION = "ps_chat_session_v1";

  var TEXTS = {
    busy: "Отправляю запрос на сервер…",
    empty: "Вставьте текст ТЗ — пустую форму не отправляем.",
    tooLong: "Текст длиннее 4000 символов — сократите его, пожалуйста.",
    redacted: "Персональные данные в тексте заменены на метки перед отправкой.",
    noResponse: "Сервис не доступен",
    serverError: "Ошибка сервера",
    limit: "Превышен лимит"
  };

  var LIMIT_CODES = { limit: true, limit_estimate: true, limit_chat: true, too_many: true };
  var SERVER_CODES = { internal: true, server_error: true, provider_unavailable: true };

  function readSession() {
    try {
      var raw = sessionStorage.getItem(KEY_SESSION);
      var sid = raw ? JSON.parse(raw) : null;
      return typeof sid === "string" && sid ? sid : null;
    } catch (_e) {
      return null;
    }
  }

  function serverText(data) {
    if (!data || typeof data !== "object") return "";
    if (typeof data.message === "string" && data.message) return data.message;
    return "";
  }

  function errorText(status, data) {
    var code = data && typeof data.error === "string" ? data.error : "";
    var message = serverText(data);
    if (status === 429 || LIMIT_CODES[code]) return TEXTS.limit;
    if (status >= 500 || SERVER_CODES[code]) return message || TEXTS.serverError;
    if (message) return message;
    if (code === "too_long") return TEXTS.tooLong;
    return TEXTS.serverError;
  }

  function init() {
    var form = document.getElementById("estimate-form");
    var input = document.getElementById("estimate-tz");
    var submit = document.getElementById("estimate-submit");
    var status = document.getElementById("estimate-status");
    var notice = document.getElementById("estimate-notice");
    var result = document.getElementById("estimate-result");
    var resultText = document.getElementById("estimate-result-text");
    if (!form || !input || !submit || !status || !result || !resultText) return;

    function setStatus(text) {
      status.textContent = text || "";
      status.hidden = !text;
    }

    function showResult(message) {
      resultText.textContent = message;
      result.hidden = false;
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var raw = (input.value || "").trim();
      if (!raw) {
        setStatus(TEXTS.empty);
        return;
      }
      if (raw.length > MAX_TZ) {
        setStatus(TEXTS.tooLong);
        return;
      }

      var tz = raw;
      if (window.PdRedact && window.PdRedact.redactText) {
        tz = window.PdRedact.redactText(raw).text_redacted;
      }
      if (notice) {
        if (tz !== raw) {
          notice.textContent = TEXTS.redacted;
          notice.hidden = false;
          input.value = tz;
        } else {
          notice.hidden = true;
        }
      }

      setStatus("");
      submit.disabled = true;
      result.hidden = true;

      function finishNoResponse() {
        submit.disabled = false;
        setStatus(TEXTS.noResponse);
        showResult(TEXTS.noResponse);
      }

      function finishServer(httpStatus, data) {
        submit.disabled = false;
        if (httpStatus >= 200 && httpStatus < 300) {
          var okText = serverText(data);
          setStatus("");
          if (okText) {
            showResult(okText);
            return;
          }
          setStatus(TEXTS.serverError);
          showResult(TEXTS.serverError);
          return;
        }
        var err = errorText(httpStatus, data);
        setStatus(err);
        showResult(err);
      }

      if (!window.fetch || !API_BASE) {
        finishNoResponse();
        return;
      }

      var payload = { mode: "mock", tz_text: tz };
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
              return { status: resp.status, data: data };
            },
            function () {
              return { status: resp.status, data: null };
            }
          );
        })
        .then(
          function (res) {
            finishServer(res.status, res.data);
          },
          function () {
            finishNoResponse();
          }
        );
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
