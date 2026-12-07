"""
تنظیمات پایه‌ی پروژه.

تنظیمات حساس از متغیرهای محیطی / فایل .env خوانده می‌شوند (django-environ).
محیط‌های مختلف در dev.py و prod.py بالای همین فایل ساخته می‌شوند.
"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="dev-only-insecure-key-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# ---------------------------------------------------------------- Apps
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
]

THIRD_PARTY_APPS = [
    "tailwind",
    "theme",  # اپ تیلویند (django-tailwind، نیازمند Node.js برای build)
]

LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.filestore",
    "apps.pedigree",
    "apps.tutorials",
    "apps.blog",
    "apps.contact",
    "apps.comments",
    "apps.site",
    # --- اسکلت اپ‌های بعدی (فعلاً بدون مدل) ---
    "apps.breeding",
    "apps.events",
    "apps.reports",
    "apps.api",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

AUTH_USER_MODEL = "accounts.User"

# ---------------------------------------------------------------- Middleware
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.PersianDigitsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.panel",
            ],
        },
    },
]

# ---------------------------------------------------------------- Database
# PostgreSQL در تولید:  DATABASE_URL=postgres://user:pass@host:5432/pitman
DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- Auth
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# ---------------------------------------------------------------- i18n
LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------- Static
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# ---------------------------------------------------------------- Tailwind
TAILWIND_APP_NAME = "theme"
# اگر npm در PATH نیست:  NPM_BIN_PATH=/usr/bin/npm
NPM_BIN_PATH = env("NPM_BIN_PATH", default="npm")

# ---------------------------------------------------------------- فایل‌های آپلودی (عکس/فیلم)
# بدون سرور S3 فعال (مدیریت در /admin/ ← «سرورهای S3») فایل‌ها اینجا ذخیره می‌شوند.
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "media/"
MEDIA_MAX_IMAGE_MB = env.int("MEDIA_MAX_IMAGE_MB", default=15)
MEDIA_MAX_VIDEO_MB = env.int("MEDIA_MAX_VIDEO_MB", default=300)

# ---------------------------------------------------------------- رسانه‌ها (لینک)
# علاوه بر آپلود مستقیم، می‌شود فقط «لینک» فایلی را ثبت کرد که از قبل روی S3 است.
# اگر می‌خواهید فقط لینک‌های دامنه‌های مشخص (مثلاً باکت S3 خودتان) پذیرفته شود،
# مقدار زیر را پر کنید؛ خالی = همهٔ دامنه‌ها مجاز.
MEDIA_ALLOWED_HOSTS = env.list("MEDIA_ALLOWED_HOSTS", default=[])

# ---------------------------------------------------------------- نظرات
# اگر False باشد (پیش‌فرض، امن‌تر) همهٔ نظرهای بازدیدکننده اول «در انتظار» می‌مانند.
COMMENTS_AUTO_APPROVE = env.bool("COMMENTS_AUTO_APPROVE", default=False)
# فقط پشت reverse proxy (nginx) که X-Forwarded-For را تنظیم می‌کند روشن کنید.
COMMENTS_TRUST_PROXY = env.bool("COMMENTS_TRUST_PROXY", default=False)

# ---------------------------------------------------------------- آدرس عمومی سایت (برای QR)
# آدرسی که داخل QR چاپ می‌شود. QRِ چاپ‌شده را نمی‌شود عوض کرد؛ پس دامنهٔ نهایی را اینجا بگذارید
# (مثلاً https://pitman.ir) و بعد از چاپ تغییرش ندهید. خالی = از آدرس همین درخواست استفاده می‌شود.
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", default="").rstrip("/")

# ---------------------------------------------------------------- لاگ
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
