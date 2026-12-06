/* پارالکس سکشن «معرفی ما»: لایهٔ بکگراند ([data-parallax-bg]) با سرعت کمتری از صفحه جابه‌جا می‌شود.
   لایه باید از سکشن بلندتر باشد تا لبه‌هایش دیده نشود؛ مقدار اضافه از روی سرعت و ارتفاع پنجره حساب می‌شود.
   بدون جاوااسکریپت یا با prefers-reduced-motion، بکگراند ثابت و همان‌اندازهٔ سکشن می‌ماند. */
(function () {
  var layers = document.querySelectorAll('[data-parallax-bg]');
  if (!layers.length) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  var ticking = false;

  function speedOf(el) {
    var s = parseFloat(el.getAttribute('data-speed'));
    return isNaN(s) ? 0.4 : Math.min(Math.max(s, 0), 0.9);
  }

  function update() {
    var vh = window.innerHeight;
    layers.forEach(function (el) {
      var rect = el.parentElement.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > vh) return;
      var offset = rect.top + rect.height / 2 - vh / 2;
      el.style.transform = 'translate3d(0,' + (-offset * speedOf(el)) + 'px,0)';
    });
    ticking = false;
  }

  function layout() {
    layers.forEach(function (el) {
      var pad = (speedOf(el) * (window.innerHeight + el.parentElement.offsetHeight)) / 2 + 2;
      el.style.top = -pad + 'px';
      el.style.bottom = -pad + 'px';
    });
    update();
  }

  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; window.requestAnimationFrame(update); }
  }, { passive: true });
  window.addEventListener('resize', layout);
  window.addEventListener('load', layout);
  layout();
})();
