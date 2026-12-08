# AGENTS.md — guide for coding agents

This file is for AI coding agents (and humans) working on this repository. Read it fully before changing code.

## What this project is

A Django 5.2 project for a dog breeding kennel ("پیت من"): a staff-only admin panel **and** the public visitor site (`apps/site`) in one codebase. Persian (RTL) UI, Jalali dates in views, Tailwind CSS via django-tailwind, SQLite in dev and PostgreSQL in prod.

Domain: dogs (with pedigree up to 8 generations), breeds (`Breed`) and subtypes (`Variety`), breeding (`Mating`), litters (`Litter`), health (diseases, tests, medical events, weight), temperament, sale and contact-button flags, owners (`Person`, `DogOwnership`), media (uploaded to S3 or local), blog, FAQs, and comments.

## Status at a glance (read this first)

State of `main` at commit `a09e6cd` (2026-12-05). Everything below was read from the repository and its commit history; the test suite and the running site were **not** re-run when this section was written, so run the tests before relying on it.

- **Panel:** complete (dogs, pedigree, matings and litters, health, owners and sales, blog, FAQs, comments, contact inbox, settings, dashboard). Not touched by agents unless a task says so.
- **Public site:** built and merged into `main` (`apps/site`): home with 3D ring of service cards, about, contact form, breed and subtype pages, public dog profile, blog list and post pages with comments, dog lookup `/track/` and QR addresses. See "Public site (built)".
- **Dog code and QR:** built (unique `Dog.code`, `/track/<code>/`, printable QR in the panel). Printed QRs depend on it; see the business rules.
- **Panel and public site coexist** without URL collisions; the compatibility rules are in "Panel and public site compatibility".
- **What a previous agent already debugged** (do not redo it): see "Change history and debugging notes". Check there before investigating overflow, sticky, honeypot, comment-redirect or rate-limit problems.
- **Open work:** see "Not built yet".

## Stack and environment

- Python 3.12/3.13, Django 5.2, django-environ, django-tailwind (Node 22 needed to build CSS), django-storages[s3], jdatetime, nh3 (HTML sanitizer), whitenoise. QR generation dependencies were added to `requirements/base.txt` and `dev.txt` with the dog-code work (see those files). The public site uses HTMX and Alpine.js as **local static files**: `theme/static_src/copy-vendor.mjs` copies them from `node_modules` to `theme/static/vendor/{htmx,alpinejs}/` during `tailwind install` / `build`, next to TinyMCE. No CDN.
- Public pages show Persian digits: `apps.core.middleware.PersianDigitsMiddleware` turns 0-9 into ۰-۹ in the HTML text of `site` responses. Put `data-keep-latin` on an element (and `dir="ltr"`) to keep Latin digits inside it (the dog code does). Attributes, URLs and script/style/textarea/pre/code are never touched, so tests must assert on attributes, hrefs and digit-free text, not on digit form. Counter JS uses `toLocaleString("fa-IR")`.
- Settings: `config/settings/{base,dev,prod,test}.py`. `base.py` reads `.env`. `manage.py` defaults to `config.settings.dev`. **Tests use `--settings=config.settings.test`.**
- Install: see README.md. Run tests: `python manage.py test apps --settings=config.settings.test`. The suite was about 260 tests before the public site was added and is larger now (new files under `apps/site/tests/`, `apps/pedigree/tests/test_public_selectors.py`, `test_codes_qr.py`). It must stay green. S3 tests need `moto[s3]` and skip without it.
- Never commit `.env`, `db.sqlite3`, `media/`, `.venv/`, `theme/static/vendor/`, `theme/static/css/dist/`, or `node_modules/`. They are in `.gitignore`.

## Layout and ownership

Each app owns its models, services, views, templates and tests. Keep it that way.

| App | Owns |
|---|---|
| `core` | `KennelSettings` (singleton, `KennelSettings.load()`), `HomeCard` (image, title, text, optional `button_label` + `button_url`, both or none), `HomeCounter`, `HomeFAQ`, `Sponsor` (logo `image`, `hover_text`, `sort_order`, `is_active`; admin-only panel CRUD under `settings/sponsors/`), `FAQItem` (abstract base), `middleware.py` (`PersianDigitsMiddleware`), `slugs.py` (English slug field and helpers), navigation registry, dashboard registry, mixins, shared forms, template tags (`core_tags`: `jalali`, `icon`, `commas`). `KennelSettings.title_graphic` (optional `blog.Media`, `title_graphic_src`: the image shown above the short description in the home hero; empty = nothing is shown) and `KennelSettings.qr_label` (Latin text in the QR center, edited in Django admin only).  There is no panel home view: `/` is `site:home` only. |
| `accounts` | `User` (custom, has `role`), `Role` (`viewer` < `editor` < `admin`, `Role.at_least`). |
| `pedigree` | `Dog`, `Breed`, `Variety`, `Litter`, `Person`, `DogOwnership`, `DogRegistration`, `DogTitle`, `DogDisease`, `HealthRecord`, `MedicalEvent`, `WeightLog`, `TemperamentProfile`, `TemperamentTest`, `DogMedia`, `VarietyFAQ`, lookups (`Bloodline`, `CoatColor`, `Registry`, `HealthTestType`, `PersonalityTag`, `Interest`, `Disease`). Services: `services/tree.py` (ancestors, cycles, `build_pedigree(..., with_media=False)`), `services/inbreeding.py` (COI), `services/media.py`, `services/codes.py` (dog code), `services/qr.py` + `services/qr_font.py` (QR). Selectors in `selectors.py` (including the public ones: `public_dogs`, `public_dog_by_code`, `public_offspring`, `split_dogs_by_role`, `group_dogs_by_variety`, `breeding_summary`). `public_profile.py` is the whitelist for the public dog page. Seeds in `seed_data.py`; demo commands `seed_demo` and `seed_public_demo`. |
| `breeding` | `Mating` (+ `gestation_days`, expected due date, status). Services: `services.py` (dog summary, warnings, litter linking). |
| `blog` | `Post`, `PostRevision`, `PostSlugHistory`, `Category` (tree, max 4 levels), `Tag`, `Media` (library), `PostFAQ`. Services, selectors (public-safe queries), sanitizer, renderer, video resolver, JSON API for the editor. |
| `comments` | `Comment` (generic FK to Dog or Post), `BlockedKeyword`. Anti-spam in `spam.py` (`check_rate` takes `prefix`, `windows`, `message`, so other forms reuse it), business logic in `services.py`, public template tag `comments_block` (library `comment_tags`). |
| `contact` | `ContactMessage` from the "تماس با ما" form. Panel inbox only. |
| `filestore` | `StorageConfig` (S3 servers, one active), `StoredFileMixin`, `ConfigurableStorage` (the `FileField` storage), `services.storage_for(config)`. |
| `tutorials` | Legacy model only, kept for the data migration into `blog`. Do not add features here. |
| `site` | Public visitor-facing app (no models): `urls.py`, `views.py`, `forms.py` (`PublicContactForm`), `templates/site/`, `static/site/ring-carousel.js`, `tests/`. URL list and rules are in "Public site (built)". |
| `events`, `reports`, `api` | Empty skeletons for future phases. |

## Conventions (follow these)

- **Logic lives in `services.py` / `selectors.py`**, not in views or templates. Views parse the request, call a service, and redirect with `messages`.
- **Permissions:** use `RoleRequiredMixin`, `EditorRequiredMixin`, `AdminRequiredMixin` from `apps.core.mixins`. Viewers can read, editors write, admins delete and manage settings and lookups. Check the role in templates with `{% if user.is_editor %}` and `{% if user.is_panel_admin %}`.
- **Navigation and dashboard are registries.** To add a menu item call `register_nav(NavItem(...))` in the app's `AppConfig.ready()`. For dashboard cards register a provider with `register_dashboard_provider`. For dashboard buttons use `register_quick_action`. A stat card uses `core/widgets/stat.html` with `{label, value, url, hint}`. Do not edit `base.html` for new menu items.
- **Forms:** subclass `StyledForm` / `StyledModelForm` from `apps.core.forms` so Tailwind classes apply. Render fields with `{% include "partials/field.html" with field=form.x %}`.
- **Persian labels** (`verbose_name`, `help_text`). Dates in templates: `{{ value|jalali }}`.
- **Optional users in templates:** never chain `|default:` after a possibly-None user. Use `{% firstof a.b c.d "—" %}`.
- **Files:** models with uploads use `StoredFileMixin` (blog `Media`, core `HomeCard`) or the same pattern as `DogMedia`. Store the storage config on upload (`storage_config`), resolve URLs with `storage_for(config).url(name)` at display time, and delete the stored file on replace or delete (signals). Validate uploads by content (`sniff_media`), not just by extension.
- **Upload rule (one for every upload):** a new file goes to the active S3 `StorageConfig` if there is one, else to the server (`MEDIA_ROOT`, URL under `MEDIA_URL`); display URLs always come from the backend that holds the file (`stored_url` / `storage_for(config).url`, never `.file.url`). Upload screens show `active_label()` («سرور اصلی (محلی)» or «S3: name»). Allowed image extensions live once in `apps/filestore/validation.py` (`IMAGE_EXT`, including `.svg`; `RASTER_IMAGE_EXT` without it) with `check_image_upload` and `validate_svg`; never keep another copy.
- **SVG policy:** accepted for the logo, title graphic, hero, about image, sponsors, card images and blog media (all go through `<img>` or CSS `background-image`, never inline; stored with the `.svg` name so it is served as `image/svg+xml`). Rejected with a Persian error: `<script>`, `on…` attributes, `javascript:` URLs, `<foreignObject>` and other embedding tags, external references (any `href`/`src` not `#id` or a `data:image` raster, `url(http…)`, `@import`, `xml-stylesheet`), XML entities/DOCTYPE with a subset, files over 1 MB. **Not allowed for dog photos (`DogMedia`)**: they feed `og:image`, JSON-LD and previews that need raster images.
- **Dates:** models use `DateField` / `DateTimeField`; `published_at`, `approved_at`, etc. are timezone-aware.
- **Migrations:** create them with `makemigrations <app> -n <descriptive_name>`. Never edit an applied migration. Data migrations go in their own file (see `pedigree/0004` and `blog/0002_import_tutorials`).
- **Tests:** each app has `tests/`. Use `apps.pedigree.tests.factories.make_dog` for dogs. Test permissions (403), not only the happy path.
- **Templates:** extend `base.html`. Public templates (`apps/site/templates/site/`) extend `public_base.html` and reuse `templates/components/`. Load `core_tags` for `icon`, `jalali`, `commas`.

## Business rules (do not break)

**Dogs (`pedigree.Dog`)**
- `sire` must be male, `dam` female, parents born before the child, no self-parenting, no cycles (`services/tree.py`). DB constraints back this up.
- `role` (breeder ready / resting, neutered, puppy for sale / not for sale) drives the sale flags. A `puppy_for_sale` is always `for_sale`; a `puppy_not_for_sale` never is. Only `in_kennel` dogs can be for sale. `contact_button_enabled` requires `for_sale`. `save()` normalizes these, so keep it in sync when changing the rules.
- Neutered dogs (`breeding_block_reason`) cannot be parents of new litters or matings after their neutered date.
- `DogOwnership` controls status: a sale sets `sold`, a transfer sets `transferred`, and closing the open ownership restores `in_kennel`. Selling clears the sale flags.
- Breed and subtype: `Variety` belongs to a `Breed`; a dog's `variety.breed` must equal its `breed`.

**Dog code, QR and public lookup**
- `Dog.code`: 8 chars from `services/codes.ALPHABET` (no look-alike characters), unique, `editable=False`, generated in `Dog.save()` and never changed. Printed QR codes depend on it. Display as `XXXX-XXXX` with `dog.display_code`. User input goes through `normalize_code` (case, dashes, Persian digits) before any query.
- Public pages show a dog only if `is_public`. A non-public dog and an unknown code get the same 404 page ("this dog does not exist"). Never show owner, phone, notes or microchip there.
- QR (`services/qr.py`): content is `PUBLIC_BASE_URL + /track/<code>/`, error level Q, 4 module quiet zone, black on white. The Latin label (`KennelSettings.qr_label`, editable in Django admin) is a small box in the exact center, drawn as vector pixel-font rectangles (`qr_font.py`), not as `<text>`, so SVG looks the same everywhere. The label is dropped (not squeezed) when it would be under `MIN_CAP` modules tall or when the URL makes the QR version 7 or higher (alignment pattern at the center). Do not enlarge the label box or lower the error level without re-running the decode tests in `pedigree/tests/test_codes_qr.py`.
- Changing `PUBLIC_BASE_URL` or the `/track/<code>/` route breaks every printed QR. If the route must change, update `services/qr.py` and its tests; nothing is live yet, so there are no redirects.

**Litters and matings**
- Gestation: a `Litter` must be 50–75 days after mating; the usual range is 58–68 (warnings only). `Mating.gestation_days` defaults to 63 (allowed 55–70).
- A litter linked to a mating sets the mating to `litter`. Deleting the litter reopens the mating (signal).
- Sex counts: `males + females` must equal `born_alive` when all three are set.
- `Litter.code` is generated as `L-<jalali year>-NN` when empty.
- Bulk puppy creation (`LitterPuppiesView`) never exceeds `born_alive` and is all-or-nothing.

**Blog**
- Post HTML is always passed through `sanitize.sanitize_html` on save. Only classes in `CLASS_RE` survive, and `h1` becomes `h2`.
- Posts store `data-media-id`, never final media URLs. Render with `post.html` (uses `render.render_html`).
- Slugs: English only (`^[a-z0-9]+(?:-[a-z0-9]+)*$`), helpers in `apps/core/slugs.py` (`EnglishSlugField`, `assign_slug`, `unique_slug`); blank slug becomes `post-<id>` / `category-<id>` / `tag-<id>`, and publishing a post needs a slug (form rule). Old slugs go to `PostSlugHistory`; the public site should redirect them (`selectors.get_live_post`).
- Public queries must use `live_posts()` / `Post.objects.live()` (published and `published_at` in the past). Never expose drafts or trash.
- Deleting a `Media` in use is refused (`Media.used_in()`).

**Comments**
- Public submit: `POST /comments/submit/<dog|post>/<pk>/`, no login. Only `approved` comments are shown (`services.approved_for`).
- Anti-spam lives in `comments/spam.py`: honeypot field `website`, signed token `comments.form.v1` with a 4 s minimum and 2 h maximum age, rate limit (3 per 10 min and 15 per day per hashed IP), scoring (threshold 3 = spam), and a 24 h duplicate check. Do not weaken these without a reason. Spam is stored, not discarded, and the user gets the same thank-you message.
- Deleting a dog or post deletes its comments (`comments/signals.py`). Adding a new commentable model means adding it to `comments/targets.py` and adding its cleanup signal.
- IPs are stored only as salted hashes.
- Public pages render the form with `{% comments_block obj %}` (`{% load comment_tags %}`). Views must **not** pass a `comments` context variable or render their own comment list; the tag renders the approved list, the form and the anti-spam token.
- The form posts a hidden `next` (the public page path). `CommentSubmitView` redirects there only if `url_has_allowed_host_and_scheme(next, allowed_hosts={request.get_host()})` passes; otherwise it falls back to `target.get_absolute_url()` (a panel URL). Keep this check; it prevents an open redirect and keeps visitors on the public page.
- The honeypot field `website` is hidden with `position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap`. Never hide it with `left:-10000px`: in RTL pages that creates horizontal scrolling (see change history).
- `check_rate(hashed, *, prefix, windows, message)` is generic. Comments use prefix `comments` (3 per 10 min, 15 per day). The public contact form uses prefix `contact`, windows `((600, 3), (86400, 10))` and its own Persian message (`ContactView.RATE_MESSAGE`).

**FAQs**
- Three independent lists: `HomeFAQ` (home), `VarietyFAQ` (subtype), `PostFAQ` (post). Generic manager in `core/views_faq.py` with kind `home | variety | post`. Answers are plain text; never render them as HTML.

**Storage and secrets**
- S3 secret keys are stored in the database (`StorageConfig`). Do not print them, log them, or put them in fixtures.
- Changing the active S3 config does not move existing files. Each file keeps its own `storage_config`.

## Public site (built)

Lives in `apps/site` (no models) and is mounted at the site root in `config/urls.py`; the panel lives under `/panel/` so nothing can collide. Every view except `MenuBlogPostsView` uses `PublicSiteMixin`, which adds `kennel` (`KennelSettings.load()`), `menu_breeds` (active breeds with `active_varieties`) and `menu_categories` (`categories_with_counts()`) to the context. Templates extend `public_base.html`; shared pieces are in `templates/components/` (`header`, `menu`, `footer`, `dog_card`, `post_card`). Django templates + Tailwind, HTMX and Alpine.js from local static files. RTL and mobile first.

**URLs** (`apps/site/urls.py`, namespace `site`)

| Path | Name | What it does |
|---|---|---|
| `/` | `home` | Order: hero → counters → sponsors strip (only with active `Sponsor`s) → services ring (`HomeCard`, 3D) → «جدیدترین نوشته‌ها» → «جدیدترین سگ‌ها» → about («معرفی ما») → FAQ. |
| `/rules/` | `rules` | Rules page. Text is `KennelSettings.rules_html` (full blog editor in panel settings, sanitized with `blog.sanitize`, rendered with `blog.render`). There is no separate about page: «معرفی ما» is a section of the home page. |
| `/contact/` | `contact` | Form that saves a `ContactMessage`. `?dog=<pk>` pre-fills the subject, only for a public dog with `show_contact_button`. |
| `/dogs/` | `dog_list` | All public dogs grouped by breed (also in the static sitemap). All four dog-tree pages share one breadcrumb: `apps/site/breadcrumbs.py::dog_tree_crumbs` → `site/_breadcrumbs.html` («صفحهٔ اصلی / سگ‌ها / نژاد / زیررده / سگ», missing levels omitted, last item not a link); `seo.py` builds the JSON-LD from the same list. |
| `/dogs/dog/<slug>/` | `dog_detail` | Public dog profile (the panel uses `/panel/dogs/<pk>/`). Listed before the breed routes; the breed slug `dog` is reserved. |
| `/dogs/<slug>/` | `breed_detail` | Breed page: active subtypes and public dogs grouped by subtype. |
| `/dogs/<breed_slug>/<slug>/` | `variety_detail` | Subtype page: breeders row, puppies row, other dogs, descriptions, `VarietyFAQ`. |
| `/track/` | `track` | Lookup by dog code (`?code=`). Invalid input shows the form again; valid input redirects. |
| `/track/<code>/` | `track_detail` | **The address printed in QR codes.** Redirects to the dog profile; unknown or non-public code gives a 404 "does not exist" page. Never change or remove. |
| `/articles/` | `blog_list` | Live posts, 12 per page, `?q=` search, `?category=<slug>`. |
| `/articles/menu-posts/` | `menu_blog_posts` | HTMX partial: up to 3 random live posts for the category chosen in the menu. |
| `/articles/category/<slug>/` | `blog_category` | Same list filtered by category. |
| `/articles/<slug>/` | `post_detail` | Post with `PostFAQ`, related posts, comments. An old slug answers 301 to the new one (`get_live_post`). |

Route order matters: `articles/menu-posts/` and `articles/category/<slug>/` must stay above `articles/<str:slug>/`, or they are taken as slugs.

**Header.** `components/header.html` has no login or panel link. The site name (`data-site-name`) is the page's `<h1>` only on the public home (`site:home`); on every other page it is a `<div>` with the same classes and other pages keep their own `<h1>`. It shows the site name and a `دسترسی سریع` nav with three icon buttons: «استعلام اصالت» (`/track/`), «تماس با ما» (`/contact/`) and, only when `kennel.phone` is set, «تماس تلفنی» (`tel:`). Labels show from `sm` up; aria-labels are always present.

**Home page details** (`site/home.html`, tests `test_home_hero.py`, `test_home_sponsors.py`, `test_home_ring.py`, `test_home_latest.py`)
- Hero: only the `kennel.title_graphic_src` `<img data-title-graphic>` (alt = `name_en` or `name`; nothing when empty, no English fallback text) and the short description under it. No hero buttons and no title `<h1>` (the header name is the h1). The about card has no «تماس با ما» button; «قوانین» (with the `document-text` icon) shows only when rules exist, and without it the button row and its border are not rendered. The card is glass over the tiled image (translucent white + `backdrop-filter` blur, `-webkit-` prefix, solid white fallback via `@supports not`) and plain white without the image. Row headings have `newspaper`/`paw` icons and the «مشاهدهٔ همه» links end with the `arrow-left` icon (no «←» characters). Icons come only from `ICONS` through `{% icon %}`, before headings and inside buttons.
- Sponsors strip: `HomeView` passes `sponsors`, `sponsor_repeats` (`ceil(12/n)`) and `sponsor_seconds` (`max(20, n·k·3)`). Pure CSS loop moving right to left: `dir="ltr"` wrapper, `overflow-x:clip`, two identical halves (second `aria-hidden`), `translateX(0 → -50%)` as the no-JS fallback; `static/site/sponsors-loop.js` clones the logo set until one half is at least the viewport wide, sets `--sp-half` (exact px between the halves) and `--sp-seconds` and recomputes on resize, so the loop is gapless; logos are `clamp(4.5rem, 9vw, 7rem)` tall, the strip has `py-10 sm:py-16`-equivalent padding, and with a strip `.home-top` makes hero + counters + strip fill at least one viewport so the service cards start below the first screen; hover pauses and shows the `data-tip` tooltip, `prefers-reduced-motion` = no animation and horizontal scroll. It must not contain `left:-` or `10000px`.
- Service cards: bigger text (`text-2xl sm:text-3xl` title, `text-base sm:text-lg leading-8 line-clamp-6` body). The `HomeCard` button is an `<a data-card-button>` shown only when label and url both exist; `ring-carousel.js` gives `pointer-events:auto` only to the front card (refreshed in `render()` on every rotation; otherwise the 3D hit test returns a neighbour's image and the button cannot be clicked), lets `pointerdown` on an `<a>` through and gives `tabindex="-1"` to anchors in cloned cards. Do not add `<button>`, `data-ring-prev/next/dot`.

**Menu** (hamburger, same on mobile and desktop): breeds with their subtypes, "استعلام و رهگیری" (`/track/`), blog categories plus a few random posts of the selected category (HTMX), rules (قوانین), contact us.

**Dog page.** `DogDetailView` uses `public_dogs()` as its queryset and `build_public_profile(dog, generations)` for everything else. `generations = min(KennelSettings.default_generations, 4)`. Photos and videos come from `dog.media`. Sections with no data are hidden. A contact button shows when `contact_button_enabled` (plus a fixed bar on phones). Comments use `comments_block`.

**Contact flow.** `ContactView.post`: honeypot `website` filled -> pretend success, store nothing. Then `check_token` (same signed token as comments), then `check_rate` (prefix `contact`), then `contact.services.create_message(... source=DOG_BUTTON or CONTACT_PAGE, dog=...)`. Errors go back to the form; success redirects to `site:contact` with a message.

**Home ring carousel** (`static/site/ring-carousel.js`, markup in `site/home.html`, tests in `tests/test_home_ring.py`)
- Cards sit on a 3D ring. When the section reaches the top it sticks under the header (`position: sticky` inside `[data-ring-pin]`) and the user's scroll rotates the ring. Each real card is shown once; when the last card is in front the section is released. Drag, arrow keys and touch also rotate it.
- The section must use `overflow-x-clip`, never `overflow-hidden` (hidden breaks sticky). A test enforces this. Vertical padding is `py-4 sm:py-6`.
- The title, prev/next buttons, dots and hint text were removed on purpose (tests assert they are absent).
- Fewer than 8 cards are repeated to fill the ring; the copies are `aria-hidden`. Pinning needs more than one real card. Without JavaScript, or with `prefers-reduced-motion`, the cards are a plain grid and nothing sticks.
- Tuning constants at the top of the file: `MIN_SLOTS`, `SCROLL_PER_CARD`, `SCROLL_MIN`, `SCROLL_MAX`, `STAGE_PAD`. Card size is computed from the visible viewport so the ring fills the screen on phones.

**No horizontal overflow rule.** Pages are RTL, so anything pushed off the left edge makes the page scroll sideways. `public_base.html` puts `overflow-x-clip` on `<body>`, hidden fields stay in normal flow, and `tests/test_no_horizontal_overflow.py` fails if `left:-` or `10000px` appears in the public pages.

**Public dog page rules**

- `public_profile.py` is the single whitelist of what visitors may see; templates read only what it returns. Not shown anywhere: owners and buyers, phone numbers, prices, microchip and tattoo numbers, `notes`, `role_note`, `created_by`, mating records, lab and vet names, document links, free-text notes of health and temperament records, and the behaviour, training and incident logs.
- Pedigree: every ancestor's name is shown. Only public ancestors get a link; a non-public ancestor is reduced to its name (no id, photo or other data), and its own profile URL returns 404. `public_pedigree_cells` calls `build_pedigree(dog, generations, with_media=False)`.
- Pages are mobile first. The pedigree chart and wide tables scroll inside their own box; the blog stylesheet `blog/blog-content.css` keeps post images, tables and iframes inside the page.

**Data it reads**

- Dogs: only `is_public` dogs, through the selectors in `pedigree/selectors.py` (`public_dogs`, `public_dog_by_code`, `public_offspring`). `is_public` is in the dog form in the panel. **Never query `Dog` for a public page without `is_public=True`.**
- Breed and subtype text: `Breed` and `Variety` both have `description`. `VarietyFAQ` holds subtype FAQs; a breed-level FAQ would be a new model in `pedigree`, with a migration and a panel screen.
- Posts: `live_posts()`, `posts_in_category()`, `related_posts()`, `get_live_post()` and `post.html`. Comments: `comments_block`.
- All public slugs are English (see the slug rule in the business rules); the `<str:slug>` converters only receive ASCII slugs. `tests/test_public_urls_ascii.py` fails if a Persian character appears in a public link or sitemap URL. Dates on public pages use `{{ value|jalali }}` (aware datetimes are converted with `timezone.localtime`; format `"long"` gives the Persian month name).
- The comment and contact forms issue the anti-spam token when the form renders.

**Demo data.** `python manage.py seed_public_demo` creates breeds and subtypes with FAQs, breeders and puppies, sample photos, blog posts, comments and home content so the public site can be checked by eye. It is idempotent; `--no-photos` skips photos, and with an active S3 server it does not upload photos by default. Covered by `tests/test_seed_public_demo.py`.

## Panel and public site compatibility

The panel and the public site share one URLconf, one database and the same `KennelSettings`. They do not collide today; keep it that way.

| Public | Panel (login required) |
|---|---|
| `/` (`site:home`) | `/panel/` (`core:dashboard`), `/panel/settings/`, `/panel/login/`, `/panel/logout/` |
| `/dogs/dog/<slug>/` | `/panel/dogs/<pk>/`, `/panel/dogs/<pk>/qr/` |
| `/dogs/<slug>/`, `/dogs/<breed_slug>/<slug>/` | `/panel/breeds/` (breed browser) |
| `/articles/...` | `/panel/blog/...` |
| `/contact/` | `/panel/messages/` (inbox) |
| `POST /comments/submit/<dog\|post>/<pk>/` (no login) | `/panel/comments/...` moderation |

- Every panel route is under `/panel/` (`panel_patterns` in `config/urls.py`: core, accounts, pedigree, blog, messages, breeding, events, reports; `apps/comments/urls.py` holds both the public submit at `/comments/submit/...` and moderation under `/panel/comments/`). Route names did not change; old root panel paths are 404 on purpose (no redirects). `LOGIN_URL = accounts:login` (`/panel/login/`, `redirect_authenticated_user=True`), `LOGIN_REDIRECT_URL = core:dashboard` (`/panel/`), `LOGOUT_REDIRECT_URL = site:home`. `core:home` no longer exists. `robots.txt` closes `/admin/`, `/panel/`, `/api/`, `/track/`, `/articles/menu-posts/`.
- `apps.core.context_processors.panel` runs for every template, public pages included. Keep it cheap and free of anything that assumes a logged-in user.
- Panel settings that feed the public site: `KennelSettings.title_graphic`, `Sponsor` (settings screen, admin only), `HomeCard.button_label/button_url`, `Dog.is_public` and `contact_button_enabled` (dog form), `role` (breeder or puppy rows), `Breed`/`Variety` descriptions and `VarietyFAQ`, `HomeCard`/`HomeCounter`/`HomeFAQ` and `KennelSettings` (settings screens), blog `status` and `published_at`, comment moderation (`COMMENTS_AUTO_APPROVE=False` means new comments wait for approval). `KennelSettings.qr_label` is edited only in Django admin.
- A panel change that renames or removes a field used by `public_profile.py`, the public selectors or the home templates must update the public side and its tests in the same change.
- If you add a panel URL, check it does not shadow a public one (and the other way round). Public routes use the exact prefixes in the table above.

## Not built yet (do not assume these exist)

- Breed-level FAQ (needs a new model, migration and panel screen).
- Breeding waiting list and puppy sale flow (deposit, reservation).
- `events`, `reports`, and `api` apps are empty skeletons.
- Sitemap, `robots.txt` and basic SEO head tags exist in `apps/site` (`sitemaps.py`, `site_seo` tags); a full SEO audit and a shared cache for rate limits in production are not done.
- The public home page has no login link on purpose; staff open `/dashboard/` directly (login page title «سیستم مدیریت»).
- Public dog search or filtering beyond breed, subtype and `/track/` does not exist.

## Workflow for changes

1. Read the relevant app's `models.py`, `services.py` and tests first.
2. Make the change in the app that owns it. Add or update tests.
3. `python manage.py makemigrations --check --dry-run` must report no changes after your migration.
4. Run the full test suite.
5. Keep the Persian UI text consistent with existing screens.

## Known pitfalls

- Node 22 is required for `tailwind build`; older Node prints `EBADENGINE` and may fail.
- `createsuperuser` rejects invalid emails (use `admin@example.com`).
- `runserver` prints a dev-server warning; that is expected.
- Tests that check 403 print tracebacks in the log; that is normal.
- Local media uploads go to `media/`, which git ignores.
- Comment and contact rate limits use Django's cache (per process by default). With several workers use a shared cache (Redis) or the limits are per worker.
- If the public menu, the HTMX blog posts or Alpine behaviour do nothing, `theme/static/vendor/{htmx,alpinejs}` is missing: run `python manage.py tailwind install` (or `build`). Those files are not in git.
- Rate-limit tests need `cache.clear()` in `setUp` (the site tests do this); otherwise counters leak between tests.
- Changing `PUBLIC_BASE_URL` or the `/track/<code>/` route invalidates printed QR codes.

## Task progress

Sequential job list (one step per patch; tick the step and add a line to "Change history").

- [x] 1 Persian digits middleware
- [x] 2 Jalali dates
- [x] 3 English slugs
- [x] 4 URL tree under /dogs/
- [x] 5 Login page
- [x] 6 Icons
- [x] 7 Title graphic setting
- [x] 8 Sponsor model + panel
- [x] 9 HomeCard button fields
- [x] 10 Top bar
- [x] 11 Hero + headings + counter JS
- [x] 12 Sponsors strip + page order
- [x] 13 Service cards
- [x] 14 Final check + AGENTS.md sync

## Part 3 progress

Second job list (same rules: one step per patch; tick the step and add a line to "Change history").

- [x] 1 Panel under /panel/ + login redirect
- [x] 2 Public /dogs/ tree + breadcrumbs
- [x] 3 Header h1 + hero
- [x] 4 Sponsors strip
- [x] 5 Service cards (click + position)
- [x] 6 About + latest sections
- [x] 7 Uploads + SVG
- [x] 8 Final check + AGENTS.md sync

## Change history and debugging notes

Newest last. Dates are UTC from `git log`; hashes are short. Branches `public-site` and `feature/dog-code-qr` were merged and only `main` remains on the remote.

**Panel (before the public site)**
- 2026-11-27 `dbc0509`, `d10151f`: first commit and initial pedigree panel.
- 2026-11-28 `c38d6f4`: home page content and descriptions.
- 2026-12-01 `8c1debd`, `9bc776d`, `6a51212`, `d6099e7`: panel completed (contact inbox, sales, mating/litter sync, dashboard), blog, FAQs for subtypes/home/posts, comments for dogs and posts.
- 2026-12-02 `0b62335`: README and AGENTS cleaned for coding agents.

**Public site**
- 2026-12-02 `6606ec5`: docs describing the planned public site structure.
- 2026-12-02 `393a671` "public site structure": `apps/site` (views, urls, forms, templates), `templates/components/*`, public selectors in `pedigree/selectors.py` (`public_dogs`, `split_dogs_by_role`, `group_dogs_by_variety`) with `pedigree/tests/test_public_selectors.py`, `is_public` added to the dog form, HTMX and Alpine copied by `copy-vendor.mjs`, `apps/site/tests/test_views.py`, `apps.site` added to `INSTALLED_APPS`.
- 2026-12-02 `8073b1a` "public comments form and contact rate limit": public pages switched to `{% comments_block %}`; hidden `next` field with safe redirect; `check_rate` made generic; contact form rate limit (tests added).
- 2026-12-02 `f4803ee`: `seed_public_demo` command and its test.
- 2026-12-02 `a075862` "full public dog profile, safe pedigree, responsive dog and blog pages": `pedigree/public_profile.py`, `build_pedigree(..., with_media=False)`, `public_offspring`, `breeding_summary`, dog and blog pages made responsive, `blog-content.css` keeps media inside the page, `test_dog_profile.py`.
- 2026-12-03 `74555f7` "hidden honeypot no longer causes horizontal scroll in RTL": see debugging note 1.
- 2026-12-03 `a7eb66f` "3D ring carousel for home services": `ring-carousel.js`, `test_home_ring.py`.
- 2026-12-04 `8cdbc28` "clean services ring and scroll each card once": see note 3.
- 2026-12-04 `90b9e63` "unique dog code, /track/ lookup and printable QR" (authored by Claude, committed by Danial): `Dog.code` with migrations `pedigree/0010`-`0012`, `core/0005_kennel_qr_label`, `services/codes.py`, `services/qr.py`, `services/qr_font.py`, panel QR page and image views, `PUBLIC_BASE_URL`, `/track/` pages, menu item, tests `test_codes_qr.py` and `test_track.py`.
- 2026-12-04 `b62c730`: the message says "docs: sync", but the commit only changed `ring-carousel.js`, `home.html` and `test_home_ring.py` (card sizing for phones, tighter section spacing). The docs were **not** synced then; that is why this file was stale until now.
- 2026-12-05 `7138473`, `a09e6cd`: merges of `feature/dog-code-qr` into `public-site` and of `public-site` into `main`.
- 2026-12-05 (uncommitted): home «معرفی ما» uses `KennelSettings.about_image_url` as a tiled (`background-repeat: repeat`) background behind the whole section, with a dark gradient for readable text and slow-scroll parallax from `apps/site/static/site/about-parallax.js` (layer moves at `data-speed` of the page speed, default 0.4; off under `prefers-reduced-motion`). Without an image the old white section stays. Geometry is inline CSS on purpose (no Tailwind build dependency). Tests: `apps/site/tests/test_home_about.py`.
- 2026-12-05 (uncommitted): settings panel image links replaced by the media-library picker (same as the hero images): `KennelSettings.about_image` (**required**, tiled background of «معرفی ما») and `KennelSettings.logo_image` (optional). Public templates read `kennel.about_image_src` / `kennel.logo_src` (media first, legacy `about_image_url` / `logo_url` as fallback; the legacy fields stay but are no longer in the form). Migration `core/0014` adds the fields, `core/0015` converts existing links into `Media` rows. `Media.used_in_settings()` also guards these two. Reusable picker partial: `core/_media_field.html` (`media-field.js` now allows fields without a remove button). Tests: `apps/core/tests/test_about_logo_media.py`.
- 2026-12-05 (uncommitted): contact page shows the Google map as an `<iframe>` first, then the text address, in a full-width card under the form (`#address`); the «مشاهده روی نقشه» button is gone. `KennelSettings.map_url` now holds the **embed** URL (`https://www.google.com/maps/embed?...`). The panel field accepts either the whole `<iframe>` code from Google Maps (Share → Embed a map) or just the `src`; `apps/core/maps.py::extract_map_embed_url` extracts it and accepts only https + google.com/maps/embed (or `/maps?...output=embed`). `KennelSettings.map_embed_url` is what templates use, so an old plain link is simply not shown until replaced (saving settings asks for the embed code). Migration `core/0016`. Tests: `apps/core/tests/test_map_embed.py`, `ContactMapTests`.

**Debugging notes (problems already solved; do not redo)**
1. *RTL horizontal scroll.* A honeypot moved with `left:-10000px` made every public page with a form scroll sideways, because the page is RTL. Fixed by `clip-path` hiding in `comments/_block.html` and `site/contact.html`, `overflow-x-clip` on `<body>`, and `test_no_horizontal_overflow.py`.
2. *Comment redirects.* After submitting a comment visitors were sent to `target.get_absolute_url()`, a panel page. Public forms now post `next` and the view validates it (see Comments rules).
3. *Ring carousel.* Sticky pinning fails if any ancestor has `overflow: hidden`, so the section uses `overflow-x-clip`. The ring first made a full 360° turn and showed repeated cards; it now scrolls through each real card once. Cards are sized from the visible viewport, with narrower gaps on phones, so the ring fills the screen. Title, buttons, dots and hint were removed.
4. *Contact form had no rate limit.* Added per-IP limits with the shared `check_rate`.
5. *Non-public ancestors in the pedigree.* They are shown by name only, with no link, id or photo.
6. *Stale docs.* README and AGENTS still said the public site was "next step". Fixed in this update.

**Needs identified so far**
- Done: unique, printable dog identification (code + QR + `/track/`); public-safe data whitelist; `is_public` gating; spam protection for public forms; mobile-first layout.
- Open: breed-level FAQ, waiting list and puppy sale flow, SEO (sitemap, meta tags), shared cache for rate limits in production, `events`/`reports`/`api`.
- Before printing QR codes: set the final `PUBLIC_BASE_URL`.

- 2026-12-05 (patch): `/about/` removed, `/rules/` added; `KennelSettings.hero_image_mobile/desktop` (FK to `blog.Media`, `<picture>` in the home hero), `rules_title`, `rules_html` (core migration `0006`); media used in settings cannot be deleted (`Media.used_in_settings`); comment redirect now lands on `#comment-form`; map link on the contact page; ring cards fill the phone viewport.
- 2026-12-06 (step 1): `apps/core/middleware.py` `PersianDigitsMiddleware` converts 0-9 to ۰-۹ in HTML text nodes of `site` namespace responses (200/404, text/html, not streaming). Attributes, entities, script/style/textarea/pre/code and `data-keep-latin` zones are untouched; the public dog code uses `<span data-keep-latin dir="ltr">`. Tests: `apps/core/tests/test_persian_digits.py`.
- 2026-12-06 (step 2): `|jalali` now converts aware datetimes with `timezone.localtime` and accepts the format `"long"` (Persian month name, fa_IR); every public date already uses it (dog birth date, post `published_at`, comment `created_at`); JSON-LD keeps ISO dates on purpose. `commas` docstring updated. Test: `apps/site/tests/test_jalali_dates.py`. Fixed `test_card_has_contact_button_and_rules_link_only_with_rules` (checks the about section only, since the menu always links /rules/).
- 2026-12-06 (step 3): English-only slugs. `apps/core/slugs.py` (`validate_english_slug`, `EnglishSlugField`, `assign_slug`, `unique_slug`) replaces the unicode helpers; `apps/blog/slugs.py` deleted. Breed/Variety/Dog slugs are editable form fields (blank = `name_en` ASCII, else `breed-<id>`/`variety-<id>`, Dog `dog-<code>`); Breed slug `dog` is reserved. Post/Category/Tag use the same validator. Migrations `pedigree/0017`, `blog/0004`, data migration `pedigree/0018_data_english_slugs` (regenerates non-ASCII slugs, deletes non-ASCII `PostSlugHistory`; no redirects). `pedigree/0015` now carries its own copy of the old helpers. Tests: `apps/core/tests/test_english_slugs.py`.
- 2026-12-06 (step 4): public URL tree is `/dogs/` (`dog_list`), `/dogs/dog/<slug>/` (`dog_detail`), `/dogs/<slug>/` (`breed_detail`), `/dogs/<breed_slug>/<slug>/` (`variety_detail`). The old `breeds/…` and `dog/…` public routes and the three `Legacy*RedirectView`s were deleted (no redirects); `site:dog_list` added to the static sitemap. Tests: `apps/site/tests/test_url_tree.py`.
- 2026-12-06 (step 5): `apps/accounts/views.LoginView` (subclass of Django's `LoginView`) adds `kennel=KennelSettings.load()`; the login page shows the heading «سیستم مدیریت» with `{{ kennel.name }}` under it (the hard-coded «شجره‌نامه» and «پیت من» are gone). Auth logic unchanged. Tests: `apps/accounts/tests/test_login.py`.
- 2026-12-06 (step 6): added Heroicons outline icons `phone`, `shield-check`, `newspaper`, `arrow-left` to `ICONS` (`{% icon %}`); icons go only before headings and inside buttons. Test: `apps/core/tests/test_icons.py`.
- 2026-12-06 (step 7): `KennelSettings.title_graphic` (FK blog.Media, SET_NULL, optional) + `title_graphic_src` property (empty = show `name_en` text); picker in panel settings, guarded in `Media.used_in_settings()`. Migration `core/0017_kennelsettings_title_graphic`. Tests: `apps/core/tests/test_title_graphic.py`.
- 2026-12-06 (step 8): `core.Sponsor(StoredFileMixin, TimeStampedModel)`: required `image` (`sponsors/…`, same ext/size validation as `HomeCard`), `hover_text` (120), `sort_order`, `is_active`, no link. Admin-only panel CRUD `settings/sponsors/new|<pk>/edit|<pk>/delete` (`sponsor_create/update/delete`, reusing `_CardMixin` and `home_item_form.html`), list + «افزودن لوگو» in `settings.html`, file cleanup signal. Migration `core/0018_sponsor`. The public strip is step 12. Tests: `apps/core/tests/test_sponsors.py`.
- 2026-12-06 (step 9): `HomeCard.button_label` (60) and `button_url` (500), both-or-none, URL must start with `/` (not `//`) or `https://` (checked in `HomeCard.clean`, shown by `HomeCardForm`). Migration `core/0019_homecard_button`. Rendering the button on the home page belongs to the home-page steps. Tests: `apps/core/tests/test_homecard_button.py`.
- 2026-12-06 (step 10): `templates/components/header.html`: the «ورود»/«ورود به پنل» buttons are gone (no login or panel link in the public header). New `<nav aria-label="دسترسی سریع">`: «استعلام اصالت» (`site:track`, white primary button), «تماس با ما» (`site:contact`) and «تماس تلفنی» (`tel:` link, only when `kennel.phone` is set), each with an icon; labels show from `sm` up via an inline `<style>` (`.qa-label`), aria-labels always present. Tests: `apps/site/tests/test_top_bar.py`.
- 2026-12-06 (step 11): `site/home.html` hero: `kennel.title_graphic_src` `<img data-title-graphic>` replaces the small `name_en` line (text kept when empty); `phone`/`mail` icons inside the two hero buttons. Row headings, aria-labels and view-all links are now «جدیدترین نوشته‌ها» / «جدیدترین سگ‌ها» / «مشاهدهٔ همه» with `newspaper`/`paw` before the headings and `arrow-left` replacing «←». Counter JS formats with `fa-IR`. Tests: `apps/site/tests/test_home_hero.py`.
- 2026-12-06 (step 12): home page order is hero → counters → sponsors strip → services ring → rest. `HomeView` adds `sponsors` (active, `sort_order`, `id`), `sponsor_repeats` (`ceil(12/n)`) and `sponsor_seconds` (`max(20, n·k·3)`). `site/home.html`: pure-CSS right-to-left infinite loop (`dir="ltr"` wrapper with `overflow-x:clip`, two identical halves, second `aria-hidden`, `translateX(0→-50%)`), 3.5rem lazy logos, CSS tooltip from `data-tip` and pause on hover, reduced-motion = no animation + horizontal scroll. Strip only when sponsors exist. Tests: `apps/site/tests/test_home_sponsors.py`.
- 2026-12-06 (step 13): service cards in `site/home.html` are bigger (title `text-2xl sm:text-3xl`, body `text-base sm:text-lg leading-8 line-clamp-6`, stronger bottom gradient). `HomeCard` button renders as `<a data-card-button>` below the text only when label and url both exist. `ring-carousel.js`: `pointerdown` returns early for clicks on an `<a>` (so the stage no longer captures the pointer), cloned cards get `tabindex="-1"` on anchors. Tests: `apps/site/tests/test_home_ring.py`.
- 2026-12-06 (step 14): final check: full suite green, `makemigrations --check` clean, public links and sitemap are ASCII (`apps/site/tests/test_public_urls_ascii.py`). AGENTS.md synced: `core` row, home order and titles, header, digits middleware with `data-keep-latin`, English slugs, jalali rule, no legacy routes or Persian blog slugs.
- 2026-12-07 (Part 3, step 1): every panel route lives under `/panel/` (dashboard `/panel/`, `/panel/login/`, `/panel/logout/`, settings, faq, dogs, sales, litters, people, lookups, breeds, blog, messages, comments moderation, breeding, events, reports); route names unchanged, no redirects. Public `comments:submit` stays at `/comments/submit/...`. `core:home`, the panel `HomeView` and `core/home.html` deleted; `LoginView.redirect_authenticated_user=True`; nav `match_prefix` and `ROBOTS_DISALLOW` updated. Tests: `apps/core/tests/test_panel_prefix.py`.
- 2026-12-07 (Part 3, step 2): all `our-dogs` occurrences became `dogs` (no `/our-dogs/` left). One breadcrumb for `dog_list`, `breed_detail`, `variety_detail`, `dog_detail` (`apps/site/breadcrumbs.py`, `site/_breadcrumbs.html`), JSON-LD built from the same list. Tests: `test_breadcrumbs.py`.
- 2026-12-07 (Part 3, step 3): header name is the `<h1>` only on `site:home`; hero lost both buttons, the title `<h1>` and the `name_en` fallback; `KennelSettings.title_graphic` help text changed (migration `core/0020_title_graphic_help_text`).
- 2026-12-07 (Part 3, step 4): sponsors strip: bigger logos, more padding, `sponsors-loop.js` (gapless loop, `--sp-half`), `.home-top` first-screen wrapper. Checked in Chromium at 1280x800 and 390x800: cards start at y=868.
- 2026-12-07 (Part 3, step 5): `ring-carousel.js` `render()` sets `pointer-events` on the front card only; verified in Chromium that `elementFromPoint` at the front button returns it and mouse click and touch tap navigate; drag still rotates.
- 2026-12-07 (Part 3, step 6): about card: no contact button, «قوانین» with `document-text` icon only when rules exist, glass style; «جدیدترین …» heading icons `h-7 w-7`, arrow `h-6 w-6`, header row wraps (no overflow at 360px).
- 2026-12-07 (Part 3, step 7): `apps/filestore/validation.py` (one `IMAGE_EXT` with `.svg`, `RASTER_IMAGE_EXT`, `validate_svg`, `check_image_upload`); the three copies deleted; SVG sniffing in `sniff_media`; dog photos stay raster-only. Audit found no URL rendering that bypassed `stored_url`/`storage_for`. Tests: `apps/filestore/tests/test_uploads.py`.
- 2026-12-07 (Part 3, step 8): full suite green, `makemigrations --check` clean, AGENTS.md synced.
- 2026-12-08 (fix): sponsors strip was empty after a few seconds because the RTL page made the over-wide track overflow to the left; `<section class="sp-wrap">` is now `dir="ltr"` (verified in Chromium: no blank gap at 390/1280/1920/2560px, also across the loop seam).
