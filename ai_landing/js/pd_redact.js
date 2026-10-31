/**
 * Client-side PD redaction — placeholders must match guard (Python).
 * Shared vectors: tests/fixtures/pd_vectors.json
 */
(function (global) {
  "use strict";

  const PLACEHOLDERS = {
    PHONE: "[PHONE_REDACTED]",
    EMAIL: "[EMAIL_REDACTED]",
    TELEGRAM: "[TELEGRAM_REDACTED]",
    NUMERIC_ID: "[NUMERIC_ID_REDACTED]",
  };

  const EMAIL = /\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b/gi;
  const TELEGRAM_URL = /\b(?:https?:\/\/)?t\.me\/[a-z0-9_]{5,32}\b/gi;
  const TELEGRAM_AT = /(?<![a-zA-Z0-9_])@[a-zA-Z][a-zA-Z0-9_]{4,31}\b/g;
  const PHONE =
    /(?<!\d)(\+\d[\d\-\s()]{8,16}\d|(?:8|\+?7)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}|(?:8|\+?7)\d{10})(?!\d)/g;
  const NUMERIC_ID = /(?<!\d)\d{10,}(?!\d)/g;

  function apply(text, pattern, type, counts) {
    const placeholder = PLACEHOLDERS[type];
    return text.replace(pattern, function () {
      counts[type] = (counts[type] || 0) + 1;
      return placeholder;
    });
  }

  function redactText(text) {
    const counts = {};
    let out = String(text);
    out = apply(out, EMAIL, "EMAIL", counts);
    out = apply(out, TELEGRAM_URL, "TELEGRAM", counts);
    out = apply(out, TELEGRAM_AT, "TELEGRAM", counts);
    out = apply(out, PHONE, "PHONE", counts);
    out = apply(out, NUMERIC_ID, "NUMERIC_ID", counts);
    const redactions = Object.keys(counts)
      .sort()
      .map(function (k) {
        return { type: k, count: counts[k] };
      });
    return { text_redacted: out, redactions: redactions };
  }

  global.PdRedact = {
    PLACEHOLDERS: PLACEHOLDERS,
    redactText: redactText,
  };
})(typeof window !== "undefined" ? window : globalThis);
