/*
  Sponsors strip: makes the CSS loop truly endless.
  - Both halves hold the same logos. We clone the logo set (in both halves) until one half is at least as
    wide as the viewport, then publish the exact distance between the halves as --sp-half (px). The keyframes
    translate by exactly that distance, linear and infinite, so there is no blank gap and no restart.
  - The duration is set from the distance to keep a constant speed (SPEED px per second).
  - Recomputed on resize. No JS / reduced motion: the CSS fallback in home.html stays.
*/
(function () {
  "use strict";

  var SPEED = 60; // px per second
  var wrap = document.querySelector("[data-sponsors]");
  if (!wrap) return;
  var track = wrap.querySelector("[data-sp-track]");
  var halves = track ? track.querySelectorAll("[data-sp-half]") : [];
  if (halves.length !== 2) return;
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var count = halves[0].children.length; // logos in one half as rendered by the server
  if (!count) return;
  var imgs = Array.prototype.slice.call(track.querySelectorAll("img"));
  imgs.forEach(function (img) { img.loading = "eager"; }); // lazy images have no width until loaded

  function ready(img) {
    if (img.complete && img.naturalWidth) return img.decode ? img.decode().catch(function () {}) : Promise.resolve();
    return new Promise(function (resolve) {
      img.addEventListener("load", resolve, { once: true });
      img.addEventListener("error", resolve, { once: true });
    }).then(function () { return img.decode ? img.decode().catch(function () {}) : null; });
  }

  function measure() {
    var a = halves[0], b = halves[1];
    [a, b].forEach(function (h) { while (h.children.length > count) h.removeChild(h.lastChild); });
    var originals = Array.prototype.slice.call(a.children, 0, count);
    var view = document.documentElement.clientWidth || window.innerWidth;
    var guard = 0;
    while (a.getBoundingClientRect().width < view && guard++ < 50) {
      originals.forEach(function (item) {
        [a, b].forEach(function (h) {
          var copy = item.cloneNode(true);
          copy.setAttribute("aria-hidden", "true");
          h.appendChild(copy);
        });
      });
    }
    var distance = b.getBoundingClientRect().left - a.getBoundingClientRect().left;
    if (distance <= 0) return;
    track.style.setProperty("--sp-half", distance + "px");
    track.style.setProperty("--sp-seconds", Math.max(10, distance / SPEED) + "s");
    track.setAttribute("data-sp-ready", "1");
  }

  Promise.all(imgs.map(ready)).then(function () {
    measure();
    var timer;
    window.addEventListener("resize", function () {
      clearTimeout(timer);
      timer = setTimeout(measure, 150);
    });
  });
})();
