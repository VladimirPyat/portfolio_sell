/**
 * Yandex Metrica counter 114902559 for agents-lab.ru.
 * Webvisor stays off until the owner enables it. Chat, lead and estimate
 * fields are already marked ym-disable-keys / ym-hide-content.
 * No secrets: the counter id is public.
 */
(function (m, e, t, r, i, k, a) {
  "use strict";

  m[i] = m[i] || function () {
    (m[i].a = m[i].a || []).push(arguments);
  };
  m[i].l = 1 * new Date();
  for (var j = 0; j < e.scripts.length; j += 1) {
    if (e.scripts[j].src === r) return;
  }
  k = e.createElement(t);
  a = e.getElementsByTagName(t)[0];
  k.async = 1;
  k.src = r;
  a.parentNode.insertBefore(k, a);
})(window, document, "script", "https://mc.yandex.ru/metrika/tag.js?id=114902559", "ym");

window.ym(114902559, "init", {
  ssr: true,
  webvisor: false,
  clickmap: true,
  referrer: document.referrer,
  url: location.href,
  accurateTrackBounce: true,
  trackLinks: true
});
