# پیت من — پنل مدیریت و شجره‌نامهٔ سگ

پروژهٔ Django برای یک مجموعهٔ پرورشی سگ، شامل **پنل مدیریت** (ورود لازم) و **سایت عمومی** برای بازدیدکنندگان (نژادها، پروفایل سگ‌ها، وبلاگ، تماس با ما، استعلام و رهگیری با کد و QR). پنل این‌ها را مدیریت می‌کند: شجره‌نامه، نژاد و زیررده، جفت‌گیری و زایمان، سلامت و بیماری، اخلاق، سرپرست و فروش، عکس و فیلم (روی S3 یا سرور اصلی)، وبلاگ، سؤال و جواب، و نظرات بدون ورود با ضد اسپم.

> برای توسعه‌دهندگان و ایجنت‌های کدنویس: [AGENTS.md](AGENTS.md) را بخوانید.

## پیش‌نیازها

- Python **3.12 یا 3.13** (Django 5.2)
- **Node.js 22** (پکیج‌های Tailwind/PostCSS نسخهٔ ۲۲ به بالا می‌خواهند)
- Git

## نصب (توسعه، macOS / Linux / Windows)

```bash
git clone https://github.com/DanialKK/pitman.git
cd pitman

python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements/dev.txt

cp .env.example .env               # Windows: copy .env.example .env

python manage.py tailwind install  # یک‌بار: پکیج‌های Node و کپی TinyMCE، HTMX و Alpine.js
python manage.py tailwind build    # ساخت CSS

python manage.py migrate
python manage.py seed_pedigree     # نژادها، رنگ‌ها، بیماری‌ها و ... (قابل اجرای تکراری)
python manage.py seed_demo         # اختیاری: سگ‌ها و داده‌ی فرضی برای دمو
python manage.py seed_public_demo  # اختیاری: دمو کامل سایت عمومی (نژاد، وبلاگ، نظر، صفحهٔ اصلی)
python manage.py createsuperuser  # ایمیل معتبر بدهید، مثلاً admin@example.com

python manage.py runserver
```

بعد از اجرا:

- صفحهٔ اصلی عمومی: http://127.0.0.1:8000/
- ورود به پنل: http://127.0.0.1:8000/accounts/login/ (بعد از ورود به `/dashboard/` می‌رود)
- ادمین فنی جنگو: http://127.0.0.1:8000/admin/

دفعهٔ بعد فقط این دو دستور کافی است:

```bash
source .venv/bin/activate
python manage.py runserver
```

اگر صفحه بدون استایل آمد، `python manage.py tailwind build` را بزنید. اگر منو یا بخش‌های تعاملی سایت عمومی کار نکرد، `python manage.py tailwind install` را بزنید (فایل‌های HTMX و Alpine.js در git نیستند و از `node_modules` کپی می‌شوند).

### اگر `tailwind install` یا `build` خطا داد

- **`npm` پیدا نشد:** Node 22 را نصب کنید، ترمینال یا VS Code را ببندید و دوباره باز کنید. روی macOS با Homebrew: `brew install node@22` و سپس `brew link --overwrite --force node@22`.
- **پیام `EBADENGINE`:** Node قدیمی است؛ نسخهٔ ۲۲ را استفاده کنید.
- **خطا بعد از نصب ناقص:** پوشهٔ `theme/static_src/node_modules` را پاک کنید و `tailwind install` را دوباره بزنید.

## تنظیمات (`.env`)

همهٔ مقادیر در `.env.example` توضیح داده شده‌اند. مهم‌ترین‌ها:

| متغیر | توضیح |
|---|---|
| `SECRET_KEY` | در تولید حتماً مقدار تصادفی و محرمانه بگذارید. |
| `DEBUG` | در توسعه `True`. |
| `ALLOWED_HOSTS` | دامنه‌های مجاز، جدا با ویرگول. |
| `DATABASE_URL` | پیش‌فرض SQLite. برای PostgreSQL: `postgres://user:pass@host:5432/pitman`. |
| `MEDIA_ALLOWED_HOSTS` | (اختیاری) فقط برای لینک‌های رسانه؛ دامنهٔ باکت S3 را بدهید. |
| `MEDIA_MAX_IMAGE_MB` / `MEDIA_MAX_VIDEO_MB` | حداکثر حجم آپلود (پیش‌فرض ۱۵ و ۳۰۰). |
| `COMMENTS_AUTO_APPROVE` | `False` (پیش‌فرض): همهٔ نظرها تا تأیید مدیر «در انتظار» می‌مانند. |
| `COMMENTS_TRUST_PROXY` | پشت nginx `True` کنید تا IP واقعی برای محدودیت نرخ خوانده شود. |
| `PUBLIC_BASE_URL` | آدرس نهایی سایت که داخل QR سگ‌ها چاپ می‌شود (مثلاً `https://pitman.ir`). **قبل از چاپ تنظیم کنید و بعد از چاپ تغییر ندهید.** کوتاه‌تر = QR ساده‌تر و اسکن راحت‌تر. |
| `NPM_BIN_PATH` | اگر `npm` در PATH نیست، مسیر کامل آن. |

سرور S3 (کلیدها، Bucket، Endpoint) از **پنل ادمین جنگو ← سرورهای S3** تنظیم می‌شود، نه از `.env`. بدون سرور فعال، فایل‌ها در پوشهٔ `media/` ذخیره می‌شوند (حالت توسعه).

## کد شناسایی، QR و استعلام و رهگیری

- هر سگ یک **کد شناسایی یکتای ۸ حرفی** دارد (مثل `K7M2-QX4D`) که خودکار ساخته می‌شود و تغییر نمی‌کند. سگ‌های قبلی با مایگریشن کد می‌گیرند.
- **سایت عمومی:** منوی همبرگری ← «استعلام و رهگیری» (`/track/`). کد را وارد کنید تا پروفایل سگ بیاید، وگرنه «این سگ وجود ندارد».
  فقط سگ‌هایی که **«نمایش عمومی»** فعال دارند (در فرم ویرایش سگ) دیده می‌شوند؛ سگ غیرعمومی دقیقاً مثل کد ناموجود جواب می‌دهد.
- **QR در پنل:** صفحهٔ سگ ← «QR و کد»: پیش‌نمایش، دانلود PNG و SVG و چاپ با اندازهٔ دلخواه.
- **نوشتهٔ وسط QR** (مثل `PITMAN` یا `PETCITY`) از ادمین جنگو ← «تنظیمات مجموعه» ← «نوشتهٔ وسط QR» عوض می‌شود؛ خالی = بدون نوشته (راحت‌ترین اسکن).
  نوشته فقط ~۶٪ سطح QR را می‌گیرد؛ اگر آن‌قدر طولانی باشد که خوانا نماند، خودکار حذف می‌شود تا اسکن خراب نشود.

## سایت عمومی

سایت بازدیدکننده‌ها در اپ `apps/site` است و از ریشهٔ سایت سرو می‌شود. قالب‌ها RTL و موبایل‌اول‌اند.

| آدرس | صفحه |
|---|---|
| `/` | صفحهٔ اصلی (شمارنده‌ها، چرخ‌فلک سه‌بعدی خدمات، سؤال و جواب) |
| `/about/` | دربارهٔ ما |
| `/contact/` | تماس با ما (پیام در پنل ← پیام‌ها می‌آید) |
| `/breeds/<id>/` | صفحهٔ نژاد و زیررده‌هایش |
| `/breeds/<id>/varieties/<id>/` | صفحهٔ زیررده: مولدها، توله‌ها، توضیح، سؤال و جواب |
| `/dog/<id>/` | پروفایل عمومی سگ |
| `/track/` و `/track/<کد>/` | استعلام و رهگیری با کد؛ آدرس داخل QR |
| `/articles/` و `/articles/<slug>/` | وبلاگ، دسته‌ها و نوشته با نظرات |

نکته‌ها:

- فقط سگ‌هایی که **«نمایش عمومی»** دارند دیده می‌شوند. مالک، تلفن، قیمت، شمارهٔ میکروچیپ و یادداشت‌ها هیچ‌جا نمایش داده نمی‌شوند.
- نظرها و پیام‌های تماس ضد اسپم دارند (فیلد مخفی، توکن زمان‌دار، محدودیت تعداد برای هر IP). نظرها تا تأیید مدیر «در انتظار» می‌مانند (`COMMENTS_AUTO_APPROVE=False`).
- برای دیدن همهٔ بخش‌ها با داده‌ی نمونه: `python manage.py seed_public_demo`.
- چرخ‌فلک صفحهٔ اصلی با اسکرول می‌چرخد (`apps/site/static/site/ring-carousel.js`). بدون جاوااسکریپت یا با کاهش حرکت، شبکهٔ ساده است.
- پنل و سایت عمومی آدرس‌های جدا دارند (مثلاً پنل `/dogs/<id>/` و سایت `/dog/<id>/`؛ پنل `/blog/` و سایت `/articles/`). جزئیات در [AGENTS.md](AGENTS.md).

## اجرای تست‌ها

```bash
python manage.py test apps --settings=config.settings.test
```

تست‌های S3 با شبیه‌ساز `moto` اجرا می‌شوند؛ اگر نصب نباشد خودشان skip می‌شوند:

```bash
pip install "moto[s3]"
```

## ساختار پروژه

```
config/           تنظیمات (settings/base, dev, prod, test) و URLها
apps/
  core/           کاربر پایه، تنظیمات مجموعه، صفحهٔ اصلی، داشبورد، منو، سؤال و جواب صفحهٔ اصلی
  accounts/       کاربر سفارشی و نقش‌ها (مشاهده‌گر / ویرایشگر / مدیر)
  pedigree/       سگ‌ها، نژاد و زیررده، شجره، زایمان، سرپرست و فروش، سلامت، اخلاق، رسانه
  breeding/       جفت‌گیری‌ها، آمار هر سگ، هشدارهای ایمنی و ژنتیکی
  blog/           وبلاگ: نوشته، دسته، برچسب، کتابخانهٔ رسانه، نسخه‌ها، سؤال و جواب نوشته
  comments/       نظرات سگ‌ها و نوشته‌ها بدون ورود، با ضد اسپم
  contact/        پیام‌های «تماس با ما»
  site/           سایت عمومی بازدیدکننده‌ها (بدون مدل): صفحه‌ها، قالب‌ها، چرخ‌فلک، تست‌ها
  filestore/      سرورهای S3 و ذخیره‌سازی فایل
  tutorials/      قدیمی؛ فقط برای انتقال داده به وبلاگ
  events/ reports/ api/   اسکلت برای فازهای بعد
theme/            Tailwind (static_src) و کپی TinyMCE، HTMX و Alpine.js
templates/        قالب‌های مشترک (public_base.html و components/ برای سایت عمومی)
```

## ابزارهای کمکی

- `python manage.py seed_pedigree` — لیست‌های پایه (idempotent).
- `python manage.py seed_demo` — داده‌ی فرضی (Luna، Rocky، Bella و ...). فقط یک بار اجرا می‌شود.
- `python manage.py seed_public_demo` — دمو کامل برای تست چشمی سایت عمومی: چند نژاد و زیررده با FAQ، مولد و توله، عکس‌های رنگی نمونه، وبلاگ، نظرها و محتوای صفحهٔ اصلی. تکراری اجرا شود چیزی دوباره ساخته نمی‌شود. `--no-photos` عکس نمی‌سازد؛ اگر سرور S3 فعال باشد، پیش‌فرض عکسی آپلود نمی‌شود.

اگر دیتابیس را از اول می‌خواهید:

```bash
rm -f db.sqlite3
python manage.py migrate
python manage.py seed_pedigree
python manage.py seed_demo
python manage.py createsuperuser
```

## استقرار (تولید)

- از `requirements/prod.txt` استفاده کنید (gunicorn و psycopg).
- `DJANGO_SETTINGS_MODULE=config.settings.prod`، `DATABASE_URL` (PostgreSQL)، `DEBUG=False` و `SECRET_KEY` واقعی.
- `python manage.py tailwind build` و `python manage.py collectstatic`.
- پشت nginx: `COMMENTS_TRUST_PROXY=True` و `client_max_body_size` را با `MEDIA_MAX_VIDEO_MB` هماهنگ کنید.
- محدودیت نرخ نظرات از کش جنگو استفاده می‌کند. با چند worker، کش مشترک (مثل Redis) بگذارید.

## وضعیت فعلی

- **پنل:** کامل است (سگ‌ها، شجره، جفت‌گیری و زایمان، سلامت، سرپرست و فروش، وبلاگ، سؤال و جواب، نظرات، پیام‌ها، تنظیمات).
- **سایت عمومی:** ساخته و در `main` ادغام شده است (صفحهٔ اصلی، نژاد و زیررده، پروفایل سگ، وبلاگ، نظرات، تماس، دربارهٔ ما).
- **کد شناسایی و QR:** ساخته شده است.
- **باقی‌مانده:** سؤال و جواب سطح نژاد، لیست انتظار و فروش توله، سئو (sitemap و متا)، کش مشترک برای محدودیت نرخ در تولید، و اپ‌های `events`، `reports` و `api`.

تاریخچهٔ تغییرات، باگ‌های رفع‌شده و قواعد مهم برای ایجنت‌ها در [AGENTS.md](AGENTS.md) (بخش‌های «Public site»، «Panel and public site compatibility» و «Change history») آمده است.

## مجوز

خصوصی. از کد بدون اجازهٔ صاحب مجموعه استفاده نشود.
