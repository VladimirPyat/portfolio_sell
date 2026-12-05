/**
 * Shared header/footer for the static landing (no templating on RU hosting).
 * Pages keep empty #site-header / #site-footer slots; this script fetches
 * /partials/header.html and /partials/footer.html (same origin) and inserts
 * the parsed nodes. Model text never goes through this file.
 */
(function () {
  "use strict";

  var HEADER_URL = "/partials/header.html";
  var FOOTER_URL = "/partials/footer.html";

  function currentPath() {
    var path = window.location.pathname || "/";
    if (path === "/" || path === "/index.html") return "/index.html";
    if (path === "/cases" || path === "/cases/") return "/cases/";
    return path;
  }

  function markCurrent(root) {
    var path = currentPath();
    var links = root.querySelectorAll("a.site-nav__link");
    for (var i = 0; i < links.length; i += 1) {
      var href = links[i].getAttribute("href") || "";
      if (href.indexOf("#") !== -1) continue;
      if (href === path) {
        links[i].setAttribute("aria-current", "page");
      }
    }
  }

  function insertPartial(slot, html, tagName) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    var node = doc.querySelector(tagName);
    if (!node || !slot || !slot.parentNode) return;
    slot.parentNode.replaceChild(node, slot);
    markCurrent(node);
  }

  function load(url, slotId, tagName) {
    var slot = document.getElementById(slotId);
    if (!slot || !window.fetch) return;
    fetch(url, { credentials: "same-origin" })
      .then(function (resp) {
        if (!resp.ok) throw new Error("partial");
        return resp.text();
      })
      .then(function (html) {
        insertPartial(slot, html, tagName);
      })
      .catch(function () {
        /* keep the <noscript> fallback already in the slot */
      });
  }

  function init() {
    load(HEADER_URL, "site-header", "header");
    load(FOOTER_URL, "site-footer", "footer");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
