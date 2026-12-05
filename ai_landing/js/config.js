/**
 * Landing runtime config (tracked and public: never put credentials here).
 * Loaded before pd_redact.js and widget.js on every page.
 * apiBase: EU chat API host. estimateBase: mock /estimate (local :8081);
 *   prod path-split uses the same public host for both.
 *   prod upload MUST pass:
 *   scripts/deploy/build_sweb_bundle.sh --api-base https://api.agents-lab.ru
 *   (rewrites bundle config.js only; this tracked file stays localhost for local dev)
 * maxMessageChars: hand-synced with config/app.yaml chat.max_message_chars.
 */
window.AgentsLabConfig = {
  apiBase: "http://127.0.0.1:8082",
  estimateBase: "http://127.0.0.1:8081",
  maxMessageChars: 1000
};
