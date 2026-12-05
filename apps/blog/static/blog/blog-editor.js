/*
  صفحهٔ ویرایش نوشته: ویرایشگر TinyMCE (self-hosted)، انتخاب‌گر کتابخانهٔ رسانه، دکمهٔ ویدیو (با توضیح)،
  تصویر شاخص، افزودن سریع دسته، اسلاگ خودکار و شمارندهٔ نویسه. بدون وابستگی به build.
*/
(function () {
  "use strict";

  var cfgEl = document.getElementById("blog-editor-config");
  if (!cfgEl) return;
  var cfg = cfgEl.dataset;
  var csrfInput = document.querySelector("input[name=csrfmiddlewaretoken]");
  var csrf = csrfInput ? csrfInput.value : "";

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function el(tag, attrs, children) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  function getJSON(url) { return fetch(url, { credentials: "same-origin" }).then(function (r) { return r.json(); }); }

  /* ------------------------------------------------------------------ انتخاب‌گر رسانه */
  var Picker = {
    open: function (opts) {
      var kind = opts.kind || "", page = 1, selected = null, loading = false;
      var msg = el("span", { class: "bm-msg" });
      var grid = el("div", { class: "bm-grid", role: "listbox" });
      var more = el("button", { type: "button", class: "bm-btn", text: "نمایش بیشتر", style: "display:none" });
      var search = el("input", { type: "search", placeholder: "جستجو در کتابخانه" });
      var fileInput = el("input", { type: "file", style: "display:none", accept: kind === "video" ? "video/*" : kind === "image" ? "image/*" : "image/*,video/*" });
      var uploadBtn = el("button", { type: "button", class: "bm-btn bm-btn--primary", text: "آپلود فایل جدید" });
      var choose = el("button", { type: "button", class: "bm-btn bm-btn--primary", text: "انتخاب", disabled: "disabled" });
      var close = function () { overlay.remove(); document.removeEventListener("keydown", onKey); };
      var onKey = function (e) { if (e.key === "Escape") close(); };

      var overlay = el("div", { class: "bm-overlay" }, [
        el("div", { class: "bm-dialog", role: "dialog", "aria-modal": "true", "aria-label": "کتابخانهٔ رسانه" }, [
          el("div", { class: "bm-head" }, [el("h2", { text: kind === "video" ? "انتخاب فیلم" : kind === "image" ? "انتخاب عکس" : "کتابخانهٔ رسانه" }),
            el("button", { type: "button", class: "bm-btn", text: "بستن", onclick: close })]),
          el("div", { class: "bm-body" }, [el("div", { class: "bm-tools" }, [search, uploadBtn, fileInput]), grid, el("div", { style: "text-align:center;margin-top:.8rem" }, [more])]),
          el("div", { class: "bm-foot" }, [msg, choose]),
        ]),
      ]);
      overlay.addEventListener("mousedown", function (e) { if (e.target === overlay) close(); });
      document.addEventListener("keydown", onKey);
      document.body.appendChild(overlay);
      search.focus();

      function card(item) {
        var thumb = item.kind === "image" && item.url ? el("img", { src: item.url, alt: item.alt || "", loading: "lazy" }) : null;
        var b = el("button", { type: "button", class: "bm-item", role: "option", "aria-selected": "false", title: item.name || "" }, [
          el("div", { class: "bm-thumb" }, [thumb || el("span", { text: item.kind === "video" ? "▶" : "؟" })]),
          el("div", { class: "bm-name", text: item.title || item.name || ("#" + item.id) }),
        ]);
        b.addEventListener("click", function () {
          Array.prototype.forEach.call(grid.children, function (c) { c.classList.remove("is-selected"); c.setAttribute("aria-selected", "false"); });
          b.classList.add("is-selected"); b.setAttribute("aria-selected", "true");
          selected = item; choose.removeAttribute("disabled");
        });
        b.addEventListener("dblclick", function () { selected = item; pick(); });
        return b;
      }
      function load(reset) {
        if (loading) return; loading = true;
        if (reset) { page = 1; grid.textContent = ""; selected = null; choose.setAttribute("disabled", "disabled"); }
        var url = cfg.browse + "?page=" + page + (kind ? "&kind=" + kind : "") + (search.value ? "&q=" + encodeURIComponent(search.value) : "");
        getJSON(url).then(function (data) {
          data.items.forEach(function (it) { grid.appendChild(card(it)); });
          more.style.display = data.has_next ? "" : "none";
          if (!grid.children.length) grid.appendChild(el("div", { class: "bm-empty", text: "موردی نیست؛ یک فایل آپلود کنید." }));
          else { var e = grid.querySelector(".bm-empty"); if (e) e.remove(); }
          msg.textContent = data.total + " مورد"; msg.className = "bm-msg";
        }).catch(function () { msg.textContent = "خطا در دریافت کتابخانه."; msg.className = "bm-msg is-error"; })
          .then(function () { loading = false; });
      }
      function pick() { if (selected) { var s = selected; close(); opts.onSelect(s); } }
      var timer;
      search.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(function () { load(true); }, 300); });
      more.addEventListener("click", function () { page += 1; load(false); });
      choose.addEventListener("click", pick);
      uploadBtn.addEventListener("click", function () { fileInput.click(); });
      fileInput.addEventListener("change", function () {
        if (!fileInput.files.length) return;
        msg.textContent = "در حال آپلود…"; msg.className = "bm-msg";
        Picker.upload(fileInput.files[0]).then(function (item) { selected = item; pick(); })
          .catch(function (err) { msg.textContent = err.message || "آپلود ناموفق بود."; msg.className = "bm-msg is-error"; });
      });
      load(true);
    },
    upload: function (file, onProgress) {
      return new Promise(function (resolve, reject) {
        var fd = new FormData(); fd.append("file", file);
        var xhr = new XMLHttpRequest();
        xhr.open("POST", cfg.upload);
        xhr.setRequestHeader("X-CSRFToken", csrf);
        if (onProgress) xhr.upload.onprogress = function (e) { if (e.lengthComputable) onProgress(Math.round(e.loaded / e.total * 100)); };
        xhr.onload = function () {
          var data = {}; try { data = JSON.parse(xhr.responseText); } catch (e) {}
          if (xhr.status >= 200 && xhr.status < 300) resolve(data); else reject(new Error(data.error || "آپلود ناموفق بود."));
        };
        xhr.onerror = function () { reject(new Error("خطای شبکه در آپلود.")); };
        xhr.send(fd);
      });
    },
  };
  window.BlogMediaPicker = Picker;

  /* ------------------------------------------------------------------ دکمهٔ ویدیو */
  function videoHtml(kind, src, mediaId, caption) {
    var inner = kind === "iframe"
      ? '<iframe src="' + esc(src) + '" title="' + esc(caption || "ویدیو") + '" allowfullscreen loading="lazy"></iframe>'
      : '<video controls preload="metadata"' + (mediaId ? ' data-media-id="' + esc(mediaId) + '"' : "") + ' src="' + esc(src) + '"></video>';
    return '<figure class="blog-video"><div class="blog-video__frame" contenteditable="false">' + inner + "</div>" +
      (caption ? "<figcaption>" + esc(caption) + "</figcaption>" : "") + "</figure><p><br></p>";
  }

  function openVideoDialog(editor) {
    var fig = editor.dom.getParent(editor.selection.getNode(), "figure.blog-video");
    var data = { url: "", caption: "" }, mediaId = "";
    if (fig) {
      var v = fig.querySelector("video"), f = fig.querySelector("iframe"), c = fig.querySelector("figcaption");
      data.url = (v && v.getAttribute("src")) || (f && f.getAttribute("src")) || "";
      mediaId = (v && v.getAttribute("data-media-id")) || "";
      data.caption = c ? c.textContent : "";
    }
    editor.windowManager.open({
      title: fig ? "ویرایش ویدیو" : "درج ویدیو",
      size: "normal",
      body: { type: "panel", items: [
        { type: "input", name: "url", label: "لینک فیلم (یوتیوب، آپارات، ویمئو یا فایل mp4)" },
        { type: "button", name: "library", text: "انتخاب یا آپلود از کتابخانه" },
        { type: "textarea", name: "caption", label: "توضیح زیر فیلم (اختیاری)" },
      ] },
      buttons: [{ type: "cancel", text: "انصراف" }, { type: "submit", text: fig ? "ذخیره" : "درج", buttonType: "primary" }],
      initialData: data,
      onChange: function (api, details) { if (details.name === "url") mediaId = ""; },
      onAction: function (api, details) {
        if (details.name !== "library") return;
        Picker.open({ kind: "video", onSelect: function (item) { mediaId = String(item.id); api.setData({ url: item.url }); } });
      },
      onSubmit: function (api) {
        var d = api.getData(), url = (d.url || "").trim(), caption = (d.caption || "").trim();
        if (!url) { editor.notificationManager.open({ text: "لینک یا فایل فیلم را وارد کنید.", type: "error" }); return; }
        function insert(kind, src) {
          var html = videoHtml(kind, src, mediaId, caption);
          if (fig) { editor.dom.setOuterHTML(fig, html); editor.nodeChanged(); } else editor.insertContent(html);
          api.close();
        }
        if (mediaId) return insert("video", url);
        api.block("در حال بررسی لینک…");
        getJSON(cfg.embed + "?url=" + encodeURIComponent(url)).then(function (r) {
          api.unblock();
          if (r.kind === "iframe" || r.kind === "video") insert(r.kind, r.src);
          else editor.notificationManager.open({ text: "این لینک قابل پخش در صفحه نیست. لینک یوتیوب، آپارات، ویمئو یا فایل mp4/webm بدهید، یا فیلم را آپلود کنید.", type: "error" });
        }).catch(function () { api.unblock(); editor.notificationManager.open({ text: "بررسی لینک ناموفق بود.", type: "error" }); });
      },
    });
  }

  /* ------------------------------------------------------------------ TinyMCE */
  var textarea = document.getElementById(cfg.target || "id_content"); // صفحهٔ قوانین: data-target="id_rules_html"
  if (textarea && window.tinymce) {
    var align = function (cls) { return { selector: "p,h2,h3,h4,h5,h6,li,td,th,figure,pre,div,blockquote", classes: cls }; };
    window.tinymce.init({
      target: textarea,
      license_key: "gpl",
      base_url: cfg.tinymceBase, suffix: ".min",
      language: "fa", language_url: cfg.tinymceBase + "/langs/fa.js",
      directionality: "rtl",
      height: 620, resize: true, branding: false, promotion: false, statusbar: true,
      menubar: "edit insert format table tools",
      plugins: "advlist autolink lists link image table code directionality fullscreen searchreplace wordcount visualblocks charmap",
      toolbar: "undo redo | blocks | bold italic underline strikethrough | alignright aligncenter alignleft | bullist numlist outdent indent | blockquote link image blogvideo table | hr charmap | ltr rtl | removeformat | visualblocks code fullscreen",
      block_formats: "پاراگراف=p; عنوان بزرگ=h2; عنوان متوسط=h3; عنوان کوچک=h4; نقل‌قول=blockquote; کد=pre",
      // چینش با کلاس (نه style) تا قالب در سایت ثابت بماند
      formats: { alignleft: align("align-left"), aligncenter: align("align-center"), alignright: align("align-right"), alignjustify: align("align-justify") },
      content_css: cfg.contentCss, body_class: "blog-content", content_style: "body{padding:14px;max-width:none}",
      image_caption: true, image_advtab: false, image_dimensions: true,
      image_class_list: [{ title: "پیش‌فرض", value: "" }, { title: "تمام‌عرض", value: "img-full" }],
      images_upload_handler: function (blobInfo, progress) {
        return Picker.upload(blobInfo.blob(), progress).then(function (item) { return item.url; });
      },
      automatic_uploads: true, paste_data_images: true,
      file_picker_types: "image",
      file_picker_callback: function (callback, value, meta) {
        Picker.open({ kind: "image", onSelect: function (item) { callback(item.url, { alt: item.alt || item.title || "", title: "" }); } });
      },
      table_default_attributes: { class: "blog-table" }, table_default_styles: {},
      table_class_list: [{ title: "راه‌راه (پیش‌فرض)", value: "blog-table" }, { title: "ساده", value: "blog-table table-plain" }],
      table_advtab: false, table_cell_advtab: false, table_row_advtab: false, table_resize_bars: false,
      object_resizing: "img",
      link_default_target: "_blank", link_assume_external_targets: "https", link_title: false, link_class_list: false,
      convert_urls: false, relative_urls: false, remove_script_host: false, entity_encoding: "raw",
      sandbox_iframes: false, convert_unsafe_embeds: false,
      extended_valid_elements: "iframe[src|title|allowfullscreen|loading|width|height],video[src|controls|preload|poster|width|height|playsinline|data-media-id],source[src|type|data-media-id],img[src|alt|title|width|height|loading|data-media-id|class]",
      paste_preprocess: function (plugin, args) { args.content = args.content.replace(/\s(style|class|face|size|color|lang)="[^"]*"/gi, ""); },
      setup: function (editor) {
        editor.ui.registry.addButton("blogvideo", { icon: "embed", text: "ویدیو", tooltip: "درج ویدیو با توضیح", onAction: function () { openVideoDialog(editor); } });
        editor.on("dblclick", function (e) { if (editor.dom.getParent(e.target, "figure.blog-video")) openVideoDialog(editor); });
        window.addEventListener("beforeunload", function (e) { if (editor.isDirty() && !document.body.dataset.saving) { e.preventDefault(); e.returnValue = ""; } });
      },
    });
  } else if (textarea) {
    var warn = el("p", { class: "text-sm", text: "ویرایشگر بارگذاری نشد؛ بعد از `python manage.py tailwind install` دوباره صفحه را باز کنید. فعلاً می‌توانید HTML بنویسید." });
    textarea.parentNode.insertBefore(warn, textarea);
  }
  var form = textarea && textarea.closest("form");
  if (form) form.addEventListener("submit", function () { document.body.dataset.saving = "1"; });

  /* ------------------------------------------------------------------ تصویر شاخص */
  var coverInput = document.getElementById("id_cover");
  if (coverInput) {
    var pickBtn = document.getElementById("cover-pick"), rmBtn = document.getElementById("cover-remove");
    var prev = document.getElementById("cover-preview"), empty = document.getElementById("cover-empty");
    var showCover = function (url) {
      if (url) { prev.src = url; prev.style.display = ""; empty.style.display = "none"; rmBtn.style.display = ""; pickBtn.textContent = "تغییر تصویر"; }
      else { prev.removeAttribute("src"); prev.style.display = "none"; empty.style.display = ""; rmBtn.style.display = "none"; pickBtn.textContent = "انتخاب تصویر شاخص"; }
    };
    pickBtn.addEventListener("click", function () { Picker.open({ kind: "image", onSelect: function (item) { coverInput.value = item.id; showCover(item.url); } }); });
    rmBtn.addEventListener("click", function () { coverInput.value = ""; showCover(""); });
  }

  /* ------------------------------------------------------------------ افزودن سریع دسته */
  var catBtn = document.getElementById("cat-add-btn");
  if (catBtn) {
    var catName = document.getElementById("cat-add-name"), catList = document.getElementById("cat-list"), catMsg = document.getElementById("cat-add-msg");
    var addCat = function () {
      var name = catName.value.trim(); if (!name) return;
      var fd = new FormData(); fd.append("name", name);
      fetch(cfg.category, { method: "POST", body: fd, headers: { "X-CSRFToken": csrf }, credentials: "same-origin" })
        .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
        .then(function (res) {
          if (!res.ok) { catMsg.textContent = res.d.error || "خطا"; return; }
          catMsg.textContent = "";
          var existing = catList.querySelector('input[value="' + res.d.id + '"]');
          if (existing) { existing.checked = true; }
          else {
            var cb = el("input", { type: "checkbox", name: "categories", value: res.d.id, checked: "checked" });
            catList.appendChild(el("label", { class: "flex items-center gap-2 text-sm" }, [cb, document.createTextNode(" " + res.d.name)]));
          }
          catName.value = "";
        }).catch(function () { catMsg.textContent = "خطای شبکه"; });
    };
    catBtn.addEventListener("click", addCat);
    catName.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); addCat(); } });
  }

  /* ------------------------------------------------------------------ اسلاگ خودکار و شمارنده‌ها */
  var title = document.getElementById("id_title"), slug = document.getElementById("id_slug");
  function slugify(s) {
    return s.normalize("NFKC").trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]+/gu, "").replace(/[\s_]+/g, "-").replace(/-+/g, "-").replace(/^-|-$/g, "");
  }
  if (title && slug) {
    var auto = !slug.value;
    slug.addEventListener("input", function () { auto = false; });
    title.addEventListener("input", function () { if (auto) slug.value = slugify(title.value).slice(0, 200); });
  }
  document.querySelectorAll("[data-counter]").forEach(function (input) {
    var out = document.getElementById(input.dataset.counter);
    if (!out) return;
    var max = input.getAttribute("maxlength") || input.dataset.max || "";
    var upd = function () { out.textContent = input.value.length + (max ? " / " + max : ""); };
    input.addEventListener("input", upd); upd();
  });
})();
