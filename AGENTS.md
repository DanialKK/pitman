# AGENTS.md — guide for coding agents

This file is for AI coding agents (and humans) working on this repository. Read it fully before changing code.

## What this project is

A Django 5.2 admin panel for a dog breeding kennel ("پیت من"). Persian (RTL) UI, Jalali dates in views, Tailwind CSS via django-tailwind, SQLite in dev and PostgreSQL in prod.

Domain: dogs (with pedigree up to 8 generations), breeds (`Breed`) and subtypes (`Variety`), breeding (`Mating`), litters (`Litter`), health (diseases, tests, medical events, weight), temperament, sale and contact-button flags, owners (`Person`, `DogOwnership`), media (uploaded to S3 or local), blog, FAQs, and comments.

## Stack and environment

- Python 3.12/3.13, Django 5.2, django-environ, django-tailwind (Node 22 needed to build CSS), django-storages[s3], jdatetime, nh3 (HTML sanitizer), whitenoise.
- Settings: `config/settings/{base,dev,prod,test}.py`. `base.py` reads `.env`. `manage.py` defaults to `config.settings.dev`. **Tests use `--settings=config.settings.test`.**
- Install: see README.md. Run tests: `python manage.py test apps --settings=config.settings.test`. The suite is about 260 tests and must stay green. S3 tests need `moto[s3]` and skip without it.
- Never commit `.env`, `db.sqlite3`, `media/`, `.venv/`, `theme/static/vendor/`, `theme/static/css/dist/`, or `node_modules/`. They are in `.gitignore`.

## Layout and ownership

Each app owns its models, services, views, templates and tests. Keep it that way.

| App | Owns |
|---|---|
| `core` | `KennelSettings` (singleton, `KennelSettings.load()`), `HomeCard`, `HomeCounter`, `HomeFAQ`, `FAQItem` (abstract base), navigation registry, dashboard registry, mixins, shared forms, template tags (`core_tags`: `jalali`, `icon`, `commas`). Public home view. |
| `accounts` | `User` (custom, has `role`), `Role` (`viewer` < `editor` < `admin`, `Role.at_least`). |
| `pedigree` | `Dog`, `Breed`, `Variety`, `Litter`, `Person`, `DogOwnership`, `DogRegistration`, `DogTitle`, `DogDisease`, `HealthRecord`, `MedicalEvent`, `WeightLog`, `TemperamentProfile`, `TemperamentTest`, `DogMedia`, `VarietyFAQ`, lookups (`Bloodline`, `CoatColor`, `Registry`, `HealthTestType`, `PersonalityTag`, `Interest`, `Disease`). Services: `services/tree.py` (ancestors, cycles), `services/inbreeding.py` (COI), `services/media.py`. Selectors in `selectors.py`. Seeds in `seed_data.py`. |
| `breeding` | `Mating` (+ `gestation_days`, expected due date, status). Services: `services.py` (dog summary, warnings, litter linking). |
| `blog` | `Post`, `PostRevision`, `PostSlugHistory`, `Category` (tree, max 4 levels), `Tag`, `Media` (library), `PostFAQ`. Services, selectors (public-safe queries), sanitizer, renderer, video resolver, JSON API for the editor. |
| `comments` | `Comment` (generic FK to Dog or Post), `BlockedKeyword`. Anti-spam in `spam.py`, business logic in `services.py`, public template tag `comments_block`. |
| `contact` | `ContactMessage` from the "تماس با ما" form. Panel inbox only. |
| `filestore` | `StorageConfig` (S3 servers, one active), `StoredFileMixin`, `ConfigurableStorage` (the `FileField` storage), `services.storage_for(config)`. |
| `tutorials` | Legacy model only, kept for the data migration into `blog`. Do not add features here. |
| `site` | Public visitor-facing app (no models). Currently: dog lookup/tracking `GET /track/` and profile `GET /track/<code>/`. Views use `selectors.public_dog_by_code`. |
| `events`, `reports`, `api` | Empty skeletons for future phases. |

## Conventions (follow these)

- **Logic lives in `services.py` / `selectors.py`**, not in views or templates. Views parse the request, call a service, and redirect with `messages`.
- **Permissions:** use `RoleRequiredMixin`, `EditorRequiredMixin`, `AdminRequiredMixin` from `apps.core.mixins`. Viewers can read, editors write, admins delete and manage settings and lookups. Check the role in templates with `{% if user.is_editor %}` and `{% if user.is_panel_admin %}`.
- **Navigation and dashboard are registries.** To add a menu item call `register_nav(NavItem(...))` in the app's `AppConfig.ready()`. For dashboard cards register a provider with `register_dashboard_provider`. For dashboard buttons use `register_quick_action`. A stat card uses `core/widgets/stat.html` with `{label, value, url, hint}`. Do not edit `base.html` for new menu items.
- **Forms:** subclass `StyledForm` / `StyledModelForm` from `apps.core.forms` so Tailwind classes apply. Render fields with `{% include "partials/field.html" with field=form.x %}`.
- **Persian labels** (`verbose_name`, `help_text`). Dates in templates: `{{ value|jalali }}`.
- **Optional users in templates:** never chain `|default:` after a possibly-None user. Use `{% firstof a.b c.d "—" %}`.
- **Files:** models with uploads use `StoredFileMixin` (blog `Media`, core `HomeCard`) or the same pattern as `DogMedia`. Store the storage config on upload (`storage_config`), resolve URLs with `storage_for(config).url(name)` at display time, and delete the stored file on replace or delete (signals). Validate uploads by content (`sniff_media`), not just by extension.
- **Dates:** models use `DateField` / `DateTimeField`; `published_at`, `approved_at`, etc. are timezone-aware.
- **Migrations:** create them with `makemigrations <app> -n <descriptive_name>`. Never edit an applied migration. Data migrations go in their own file (see `pedigree/0004` and `blog/0002_import_tutorials`).
- **Tests:** each app has `tests/`. Use `apps.pedigree.tests.factories.make_dog` for dogs. Test permissions (403), not only the happy path.
- **Templates:** extend `base.html`. Public templates for the future site extend `public_base.html`. Load `core_tags` for `icon`, `jalali`, `commas`.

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
- Changing `PUBLIC_BASE_URL` or the `/track/<code>/` route breaks every printed QR. Keep old routes alive if you must change them.

**Litters and matings**
- Gestation: a `Litter` must be 50–75 days after mating; the usual range is 58–68 (warnings only). `Mating.gestation_days` defaults to 63 (allowed 55–70).
- A litter linked to a mating sets the mating to `litter`. Deleting the litter reopens the mating (signal).
- Sex counts: `males + females` must equal `born_alive` when all three are set.
- `Litter.code` is generated as `L-<jalali year>-NN` when empty.
- Bulk puppy creation (`LitterPuppiesView`) never exceeds `born_alive` and is all-or-nothing.

**Blog**
- Post HTML is always passed through `sanitize.sanitize_html` on save. Only classes in `CLASS_RE` survive, and `h1` becomes `h2`.
- Posts store `data-media-id`, never final media URLs. Render with `post.html` (uses `render.render_html`).
- Slugs: `slugs.unique_slug`. Old slugs go to `PostSlugHistory`; the public site should redirect them (`selectors.get_live_post`).
- Public queries must use `live_posts()` / `Post.objects.live()` (published and `published_at` in the past). Never expose drafts or trash.
- Deleting a `Media` in use is refused (`Media.used_in()`).

**Comments**
- Public submit: `POST /comments/submit/<dog|post>/<pk>/`, no login. Only `approved` comments are shown (`services.approved_for`).
- Anti-spam lives in `comments/spam.py`: honeypot field `website`, signed token `comments.form.v1` with a 4 s minimum and 2 h maximum age, rate limit (3 per 10 min and 15 per day per hashed IP), scoring (threshold 3 = spam), and a 24 h duplicate check. Do not weaken these without a reason. Spam is stored, not discarded, and the user gets the same thank-you message.
- Deleting a dog or post deletes its comments (`comments/signals.py`). Adding a new commentable model means adding it to `comments/targets.py` and adding its cleanup signal.
- IPs are stored only as salted hashes.

**FAQs**
- Three independent lists: `HomeFAQ` (home), `VarietyFAQ` (subtype), `PostFAQ` (post). Generic manager in `core/views_faq.py` with kind `home | variety | post`. Answers are plain text; never render them as HTML.

**Storage and secrets**
- S3 secret keys are stored in the database (`StorageConfig`). Do not print them, log them, or put them in fixtures.
- Changing the active S3 config does not move existing files. Each file keeps its own `storage_config`.

## Public site (next step)

The visitor-facing site lives in its own Django app (for example `apps/site`) with its own URLconf, views and templates. Templates extend `public_base.html`, and shared pieces go in `templates/components/` (header, menu, dog card, post card, footer). It uses Django templates and Tailwind; small interactions use HTMX and Alpine.js as static files. The layout is RTL and mobile first.

**Menu** (hamburger, the same on mobile and desktop):

- Breeds: every breed, with its subtypes under it.
- Blog: the categories, plus a few random posts from the selected category.
- About us.
- Contact us.

**Pages**

- Subtype: the subtype's dogs in two rows, breeders and puppies. A card shows a short badge when it applies ("for sale", "breeder", or "for sale - breeder"). Below the rows: the breed and subtype description, then the subtype FAQ.
- Dog: a full profile built by `pedigree/public_profile.py` (`build_public_profile`): basics, appearance, temperament (scales, tags, interests, summary), health (tests, diseases, vaccines, behaviour tests), litters and puppies born alive, public offspring, titles and registrations, photos and videos, and the pedigree. Sections with no data are hidden. A contact button shows when `contact_button_enabled` (plus a fixed bar on phones).
- Blog: post list with a category filter, the post page, and comments.
- About us: a static page. Contact us: a form that saves a `ContactMessage`.

**Public dog page rules**

- `public_profile.py` is the single whitelist of what visitors may see; templates read only what it returns. Not shown anywhere: owners and buyers, phone numbers, prices, microchip and tattoo numbers, `notes`, `role_note`, `created_by`, mating records, lab and vet names, document links, free-text notes of health and temperament records, and the behaviour, training and incident logs.
- Pedigree: every ancestor's name is shown. Only public ancestors get a link; a non-public ancestor is reduced to its name (no id, photo or other data), and its own profile URL returns 404.
- Pages are mobile first. The pedigree chart and wide tables scroll inside their own box; the blog stylesheet `blog/blog-content.css` keeps post images, tables and iframes inside the page.

**Data it reads**

- Dogs: those with `is_public`, through one selector in `pedigree/selectors.py`. The field exists on `Dog` but is excluded from the dog form, so the form gets it first.
- Breed and subtype text: `Breed` and `Variety` both have `description`. `VarietyFAQ` holds subtype FAQs; a breed-level FAQ would be a new model in `pedigree`, with a migration and a panel screen.
- Posts: `live_posts()` and `post.html`. Comments: `approved_for()`.
- Blog slugs are Persian (`allow_unicode`), so public post URLs use `<str:slug>`. Old slugs redirect through `selectors.get_live_post`.
- The comment and contact forms issue the anti-spam token when the form renders.

## Not built yet (do not assume these exist)

- The rest of the public website (only `/track/` exists): subtype lists, full dog pages, public blog, breeds menu, contact form endpoint, and public FAQ and comments. The components exist; the pages do not.
- `Dog.is_public` is now in the dog form and gates the public lookup (`selectors.public_dogs()`). Other public pages (breeds, blog, subtype lists) are still not built.
- Breeding waiting list and puppy sale flow (deposit, reservation).
- `events`, `reports`, and `api` apps are empty.

When building the public site, only use `selectors.py`, `live_posts()`, `approved_for()`, `post.html`, and `KennelSettings`. Never query `Dog` for public pages without filtering on `is_public` once that rule exists.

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
- Comment rate limits use Django's cache (per process by default).
