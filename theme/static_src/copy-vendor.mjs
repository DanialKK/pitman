// کپی فایل‌های لازمِ ویرایشگر TinyMCE (و زبان فارسی) از node_modules به static (self-hosted، بدون CDN).
// با `npm install` (postinstall) و `npm run build` اجرا می‌شود. خروجی در theme/static/vendor/tinymce است
// و در git نیست.
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync, statSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "node_modules", "tinymce");
const langPack = join(here, "node_modules", "tinymce-i18n", "langs8", "fa.js");
const out = join(here, "..", "static", "vendor", "tinymce");

if (!existsSync(src)) {
  console.warn("[copy-vendor] tinymce نصب نیست؛ رد شد (npm install بزنید).");
  process.exit(0);
}

const PLUGINS = new Set([
  "advlist", "anchor", "autolink", "charmap", "code", "directionality", "fullscreen", "image",
  "link", "lists", "searchreplace", "table", "visualblocks", "wordcount", "autoresize",
]);

rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

function keep(path) {
  const rel = relative(src, path).split(sep);
  if (rel[0] === "") return true;
  if (statSync(path).isDirectory()) {
    if (rel[0] === "plugins" && rel.length === 2) return PLUGINS.has(rel[1]);
    return ["plugins", "skins", "themes", "models", "icons"].includes(rel[0]) || rel.length > 1;
  }
  const name = rel[rel.length - 1];
  if (rel.length === 1) return name === "tinymce.min.js" || name === "license.md";
  if (name.endsWith(".js") && !name.endsWith(".min.js")) return false; // فقط نسخهٔ min
  if (name.endsWith(".map") || name.endsWith(".d.ts")) return false;
  if (rel[0] === "skins" && !["ui", "content"].includes(rel[1])) return false;
  return true;
}

cpSync(src, out, { recursive: true, filter: keep });

if (existsSync(langPack)) {
  mkdirSync(join(out, "langs"), { recursive: true });
  cpSync(langPack, join(out, "langs", "fa.js"));
} else {
  console.warn("[copy-vendor] بستهٔ زبان فارسی پیدا نشد؛ ویرایشگر انگلیسی می‌شود.");
}
console.log("[copy-vendor] TinyMCE →", relative(here, out));

const singleVendors = [
  {
    src: join(here, "node_modules", "alpinejs", "dist", "cdn.min.js"),
    dest: join(here, "..", "static", "vendor", "alpinejs", "alpine.min.js"),
    label: "Alpine.js",
  },
  {
    src: join(here, "node_modules", "htmx.org", "dist", "htmx.min.js"),
    dest: join(here, "..", "static", "vendor", "htmx", "htmx.min.js"),
    label: "HTMX",
  },
];

for (const item of singleVendors) {
  if (!existsSync(item.src)) {
    console.warn(`[copy-vendor] ${item.label} not found; run npm install.`);
    continue;
  }
  mkdirSync(dirname(item.dest), { recursive: true });
  cpSync(item.src, item.dest);
  console.log(`[copy-vendor] ${item.label} →`, relative(here, item.dest));
}
