/*
  حلقهٔ سه‌بعدی خدمات (صفحهٔ اصلی) — بدون وابستگی.

  - کارت‌ها روی یک حلقه چیده می‌شوند و فقط نیمهٔ جلویی دیده می‌شود (نیمهٔ پشتی با backface-visibility پنهان است).
  - اسکرول: وقتی صفحه به بخش خدمات می‌رسد، بخش زیر هدر می‌چسبد (position: sticky) و اسکرول کاربر حلقه را
    می‌چرخاند. هر کارت اصلی فقط یک بار نمایش داده می‌شود؛ با رسیدن به آخرین کارت بخش آزاد می‌شود و صفحه
    ادامه پیدا می‌کند. (اسکرول معمولی مرورگر است؛ قفل نمی‌شود.)
  - فقط کارت جلویی pointer-events دارد (در render، با هر چرخش به‌روز می‌شود)؛ پس دکمهٔ کارت با ماوس و لمس کلیک‌پذیر است.
  - کشیدن (ماوس یا لمس)، دکمه‌های قبلی/بعدی، نقطه‌ها و کلید چپ/راست هم کار می‌کنند و روی همان چرخش اثر می‌گذارند.
  - بدون جاوااسکریپت یا با prefers-reduced-motion: کارت‌ها شبکهٔ ساده‌اند / بدون چسبیدن اسکرول.
  تعداد کارت‌های کم (کمتر از ۸) برای پر شدن حلقه تکرار می‌شوند؛ نسخه‌های تکراری aria-hidden هستند.

  تنظیم‌ها: SCROLL_PER_CARD (چقدر اسکرول برای رفتن به کارت بعدی)، SCROLL_MIN / SCROLL_MAX (به‌اندازهٔ ارتفاع صفحه).
*/
(function () {
  "use strict";

  var MIN_SLOTS = 8;
  var SCROLL_PER_CARD = 0.6;  // ارتفاع صفحه به‌ازای رفتن از یک کارت به کارت بعدی
  var SCROLL_MIN = 1.2;       // حداقل/حداکثر طول اسکرول کل بخش (برحسب ارتفاع صفحه)
  var SCROLL_MAX = 4;
  var STAGE_PAD = 12;         // فضای خالی بالا و پایین حلقه (پیکسل، جمعاً)

  function mod(n, m) { return ((n % m) + m) % m; }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

  function init(root) {
    var stage = root.querySelector("[data-ring-stage]");
    var track = root.querySelector("[data-ring-track]");
    if (!stage || !track) return;
    var pin = root.querySelector("[data-ring-pin]");
    var sticky = root.querySelector("[data-ring-sticky]");
    var head = root.querySelector("[data-ring-head]");
    var foot = root.querySelector("[data-ring-foot]");
    var originals = Array.prototype.slice.call(track.querySelectorAll("[data-ring-item]"));
    var real = originals.length;
    if (!real) return;

    // پر کردن حلقه
    var items = originals.slice();
    if (real < MIN_SLOTS) {
      var rounds = Math.ceil(MIN_SLOTS / real);
      for (var r = 1; r < rounds; r++) {
        originals.forEach(function (el) {
          var c = el.cloneNode(true);
          c.setAttribute("aria-hidden", "true");
          c.removeAttribute("data-ring-item");
          c.querySelectorAll("a").forEach(function (link) { link.setAttribute("tabindex", "-1"); });
          track.appendChild(c);
          items.push(c);
        });
      }
    }
    var slots = items.length;
    var step = 360 / slots;
    var dots = Array.prototype.slice.call(root.querySelectorAll("[data-ring-dot]"));
    var reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    var EASE = reduce ? "transform .01s linear" : "transform .7s cubic-bezier(.2,.8,.2,1)";
    var canPin = !!(pin && sticky) && !reduce && real > 1;

    var angle = 0;        // چرخش دستی (کشیدن، دکمه‌ها): همیشه مضرب گام بعد از رها کردن
    var scrollAngle = 0;  // چرخش ناشی از اسکرول: از 0 تا -(real-1)*step (آخرین کارت اصلی)
    var radius = 0;
    var pxPerStep = 240;  // چند پیکسل کشیدن = یک کارت
    var pinTop = 0;       // فاصلهٔ چسبیدن از بالا (ارتفاع هدر)
    var scrollLen = 0;    // طول اسکرول برای یک دور
    var dragging = false, lastX = 0, samples = [], ticking = false;
    var lastW = 0, lastH = 0;

    function cur() { return angle + scrollAngle; }

    track.style.transformStyle = "preserve-3d";
    track.className = "relative";
    items.forEach(function (el) {
      el.style.position = "absolute";
      el.style.top = el.style.left = el.style.right = el.style.bottom = "0";
      el.style.aspectRatio = "auto";
      el.style.backfaceVisibility = "hidden";
      el.style.webkitBackfaceVisibility = "hidden";
      var shade = el.querySelector("[data-ring-shade]");
      if (shade) shade.style.transition = reduce ? "none" : "opacity .5s ease";
    });
    stage.classList.add("is-ring");
    stage.style.cursor = "grab";

    function headerHeight() {
      var h = document.querySelector("header");
      return h ? h.offsetHeight : 0;
    }

    function layout() {
      var vw = window.innerWidth || stage.clientWidth || 360;
      var vh = window.innerHeight || 800;
      lastW = vw; lastH = vh;
      var w = stage.clientWidth || vw;

      pinTop = canPin ? headerHeight() : 0;
      var pinH = Math.max(320, vh - pinTop);

      // بخشی که چسبیده می‌شود دقیقاً به اندازهٔ صفحهٔ دیدنی است و محتوایش وسط آن می‌نشیند
      if (canPin) {
        sticky.style.top = pinTop + "px";
        sticky.style.height = pinH + "px";
        sticky.style.display = "flex";
        sticky.style.flexDirection = "column";
        sticky.style.justifyContent = "center";
      }

      // اندازهٔ کارت: تا جای ممکن بزرگ. ارتفاعش صفحهٔ دیدنی (زیر هدر) را تقریباً پر می‌کند و عرضش با عرض صفحه
      // محدود می‌شود؛ در گوشی کارت بلندتر می‌شود تا بالا و پایینش خالی نماند.
      var narrow = w < 640;
      var portrait = vh > vw * 1.1; // گوشی و تبلت عمودی: عرض کارت از روی عرض صفحه، ارتفاع تا پر شدن صفحه
      var usedH = (head ? head.offsetHeight : 0) + (foot ? foot.offsetHeight : 0);
      var maxCardH = Math.max(200, pinH - usedH - STAGE_PAD - 8);
      var widthCap = narrow ? w * 0.92 : (portrait ? w * 0.62 : Math.min(760, w * 0.4));
      var cardW = Math.min(widthCap, maxCardH / 1.35);
      var cardH = narrow ? maxCardH : Math.min(maxCardH, cardW * 1.85); // موبایل: کل ارتفاع زیر هدر
      cardW = Math.round(cardW);
      cardH = Math.round(cardH);
      var gap = cardW * (narrow ? 0.12 : 0.3);
      track.style.width = cardW + "px";
      track.style.height = cardH + "px";
      stage.style.height = cardH + STAGE_PAD + "px";
      stage.style.perspective = Math.max(1200, cardW * 3.4) + "px";
      radius = (cardW + gap) / 2 / Math.tan(Math.PI / slots);
      pxPerStep = cardW * 0.9;
      items.forEach(function (el, i) {
        el.style.transform = "rotateY(" + i * step + "deg) translateZ(" + radius + "px)";
      });

      if (canPin) {
        scrollLen = vh * clamp((real - 1) * SCROLL_PER_CARD, SCROLL_MIN, SCROLL_MAX);
        pin.style.height = pinH + scrollLen + "px";
      }
      updateScroll();
      render();
    }

    function activeIndex() { return mod(Math.round(-cur() / step), slots); }

    function render() {
      var a = cur();
      track.style.transform = "translateZ(" + -radius + "px) rotateY(" + a + "deg)";
      items.forEach(function (el, i) {
        var rel = mod(i * step + a + 180, 360) - 180; // -180..180، صفر = جلو
        // پشت حلقه را خود مرورگر پنهان می‌کند؛ کارت‌های کناری فقط تیره‌تر می‌شوند
        var shade = el.querySelector("[data-ring-shade]");
        if (shade) shade.style.opacity = String(0.62 * (1 - Math.max(0, Math.cos(rel * Math.PI / 180))));
      });
      // Only the front card takes pointer events. In a preserve-3d ring the hit test would otherwise return a
      // neighbour's image at the front button's position, so the button could never be clicked.
      var front = activeIndex();
      items.forEach(function (el, i) { el.style.pointerEvents = i === front ? "auto" : "none"; });
      var act = activeIndex() % real;
      dots.forEach(function (d, i) {
        d.setAttribute("aria-current", i === act ? "true" : "false");
        d.style.opacity = i === act ? "1" : "0.4";
      });
    }

    // ---------- اسکرول ----------
    function updateScroll() {
      if (!canPin || !scrollLen) return;
      var top = pin.getBoundingClientRect().top;
      var p = clamp((pinTop - top) / scrollLen, 0, 1); // 0 = هنوز نرسیده، 1 = آخرین کارت جلو آمد
      scrollAngle = -p * (real - 1) * step; // هر کارت اصلی فقط یک بار (کپی‌ها دیده نمی‌شوند)
    }
    function onScroll() {
      if (!canPin || ticking) return;
      ticking = true;
      window.requestAnimationFrame(function () {
        ticking = false;
        updateScroll();
        track.style.transition = "none"; // چرخش اسکرول مستقیم و بدون تأخیر است
        render();
      });
    }

    // ---------- چرخش دستی ----------
    function snapTo(target) { // target = زاویهٔ نهایی کل حلقه
      track.style.transition = EASE;
      angle = Math.round(target / step) * step - scrollAngle;
      render();
    }
    function go(delta) { snapTo(cur() - delta * step); }
    function goToReal(j) {
      // کوتاه‌ترین مسیر تا نزدیک‌ترین کارتی که همان شمارهٔ j را دارد
      var base = Math.round(-cur() / step);
      var best = null;
      for (var k = -slots; k <= slots; k++) {
        var idx = base + k;
        if (mod(idx, slots) % real === j && (best === null || Math.abs(k) < Math.abs(best - base))) best = idx;
      }
      if (best !== null) snapTo(-best * step);
    }

    stage.addEventListener("pointerdown", function (e) {
      if (e.target.closest && e.target.closest("a")) return;  // دکمهٔ کارت: کلیک نباید توسط کشیدن بلعیده شود
      if (e.pointerType === "mouse" && e.button !== 0) return;
      dragging = true; lastX = e.clientX; samples = [{ t: Date.now(), x: e.clientX }];
      track.style.transition = "none";
      if (stage.setPointerCapture && e.pointerId !== undefined) {
        try { stage.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      }
      stage.style.cursor = "grabbing";
    });
    stage.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      var dx = e.clientX - lastX;
      lastX = e.clientX;
      angle += dx / pxPerStep * step; // کشیدن به راست = حلقه به راست می‌چرخد
      samples.push({ t: Date.now(), x: e.clientX });
      if (samples.length > 6) samples.shift();
      render();
    });
    function endDrag() {
      if (!dragging) return;
      dragging = false;
      stage.style.cursor = "grab";
      var flick = 0;
      var first = samples[0], last = samples[samples.length - 1];
      if (first && last && Date.now() - last.t < 120 && last.t > first.t) {
        flick = (last.x - first.x) / (last.t - first.t) * 220; // پیکسل اضافه از سرعت پرتاب
      }
      flick = clamp(flick, -pxPerStep * 2, pxPerStep * 2);
      snapTo(cur() + flick / pxPerStep * step);
    }
    stage.addEventListener("pointerup", endDrag);
    stage.addEventListener("pointercancel", endDrag);
    stage.addEventListener("lostpointercapture", endDrag);
    stage.addEventListener("dragstart", function (e) { e.preventDefault(); });

    stage.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") { go(1); e.preventDefault(); }       // سایت راست‌چین: چپ = بعدی
      else if (e.key === "ArrowRight") { go(-1); e.preventDefault(); }
    });
    var prev = root.querySelector("[data-ring-prev]");
    var next = root.querySelector("[data-ring-next]");
    if (prev) prev.addEventListener("click", function () { go(-1); });
    if (next) next.addEventListener("click", function () { go(1); });
    dots.forEach(function (d, i) { d.addEventListener("click", function () { goToReal(i); }); });

    window.addEventListener("scroll", onScroll, { passive: true });
    function onResize() {
      // نوار آدرس موبایل ارتفاع را کمی تغییر می‌دهد؛ برای تغییرهای کوچک دوباره چیدمان نمی‌کنیم
      if (window.innerWidth !== lastW || Math.abs((window.innerHeight || 0) - lastH) > 120) layout();
    }
    window.addEventListener("resize", onResize);
    window.addEventListener("orientationchange", layout);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);

    layout();
    root.setAttribute("data-ring-ready", "true");
  }

  function boot() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-ring]"), init);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
