/*
  انتخاب عکس از کتابخانهٔ رسانه برای فیلدهای تنظیمات (مثل عکس هدر).
  هر فیلد: <div data-media-field> با input مخفی، <img data-mf-preview>، <p data-mf-empty> و دکمه‌های
  [data-mf-pick] و [data-mf-remove]. به window.BlogMediaPicker (blog-editor.js) نیاز دارد.
*/
(function () {
  "use strict";
  function init(root) {
    var input = root.querySelector("input[type=hidden]");
    var prev = root.querySelector("[data-mf-preview]");
    var empty = root.querySelector("[data-mf-empty]");
    var pick = root.querySelector("[data-mf-pick]");
    var rm = root.querySelector("[data-mf-remove]");
    if (!input || !pick) return;
    function show(url) {
      var has = !!url;
      if (has) prev.setAttribute("src", url); else prev.removeAttribute("src");
      prev.style.display = has ? "" : "none";
      empty.style.display = has ? "none" : "";
      if (rm) rm.style.display = has ? "" : "none";
      pick.textContent = has ? "تغییر عکس" : "انتخاب عکس";
    }
    pick.addEventListener("click", function () {
      if (!window.BlogMediaPicker) return;
      window.BlogMediaPicker.open({ kind: "image", onSelect: function (item) { input.value = item.id; show(item.url); } });
    });
    if (rm) rm.addEventListener("click", function () { input.value = ""; show(""); });
  }
  Array.prototype.forEach.call(document.querySelectorAll("[data-media-field]"), init);
})();
