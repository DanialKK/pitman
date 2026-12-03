"""
داده‌ی نمایشی کامل برای تست چشمی سایت عمومی (کاملاً فرضی).

- seed_pedigree و seed_demo را (در صورت نیاز) اجرا می‌کند و سگ‌های دمو را «عمومی» می‌کند.
- چند نژاد و زیررده با توضیحات و FAQ، سگ‌های مولد و توله با وضعیت‌های مختلف،
  عکس‌های رنگی ساده (ساخته‌شده با خود پایتون، بدون وابستگی و بدون اینترنت)،
  وبلاگ با دسته‌بندی، نوشته، FAQ و نظر، و محتوای صفحهٔ اصلی و «دربارهٔ ما» می‌سازد.
- چند مورد عمداً «نباید دیده شود» هم دارد (سگ غیرعمومی، پیش‌نویس، نوشتهٔ آینده، نظر در انتظار).
- تکراری اجرا شود چیزی دوباره ساخته نمی‌شود.
"""
import struct
import zlib
from datetime import date, timedelta

from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.blog.models import Category, Post, PostFAQ, Tag
from apps.comments.models import Comment
from apps.core.models import HomeCard, HomeCounter, HomeFAQ, KennelSettings
from apps.filestore.services import get_active_config
from apps.pedigree.models import (
    Breed, Dog, DogMedia, HealthRecord, HealthTestType, Interest, PersonalityTag, TemperamentProfile, Variety,
    VarietyFAQ,
)

# سگ‌هایی که seed_demo می‌سازد و اینجا عمومی می‌شوند (Titan/Daisy/Zeus عمداً غیرعمومی می‌مانند: اجدادِ خارجی)
SEED_DEMO_PUBLIC = ["Rocky", "Bella", "Luna", "Coco", "Zeta", "Max"]

PALETTES = [
    ((84, 112, 139), (32, 43, 56)),
    ((185, 130, 44), (74, 48, 20)),
    ((120, 144, 168), (43, 58, 75)),
    ((150, 110, 90), (60, 40, 32)),
    ((96, 120, 100), (30, 44, 34)),
    ((140, 120, 160), (50, 40, 66)),
]


def make_png(width, height, top, bottom, band=None):
    """PNG ساده با گرادیان عمودی (و یک نوار روشن اختیاری)؛ فقط با کتابخانهٔ استاندارد."""
    rows = []
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        if band and int(height * 0.62) <= y <= int(height * 0.68):
            color = tuple(min(255, c + 40) for c in color)
        rows.append(b"\x00" + bytes(color) * width)
    raw = b"".join(rows)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


POSTS = [
    # (عنوان، دسته‌ها، چکیده، متن، روز پیش)
    ("چطور یک توله سالم انتخاب کنیم؟", ["راهنمای خرید"],
     "چند نکتهٔ ساده برای دیدن توله و مجموعه، قبل از تصمیم نهایی.",
     "<p>انتخاب توله فقط به ظاهر او بستگی ندارد. بهتر است والدین را ببینید و دربارهٔ سلامت و رفتارشان بپرسید.</p>"
     "<h2>قبل از دیدار</h2><ul><li>شجره‌نامهٔ والدین را بخواهید.</li><li>نتیجهٔ آزمایش‌های سلامت را ببینید.</li>"
     "<li>از برنامهٔ واکسن و کرم‌کشی بپرسید.</li></ul>"
     "<h2>در روز دیدار</h2><p>توله باید فعال، کنجکاو و تمیز باشد. رفتار او را با هم‌گله‌ایها و آدم‌ها ببینید.</p>", 3),
    ("برنامهٔ واکسیناسیون توله", ["سلامت"],
     "مرور کلی نوبت‌های واکسن در ماه‌های اول.",
     "<p>واکسن‌ها از هفته‌های اول شروع می‌شوند و باید با دامپزشک تنظیم شوند.</p>"
     "<h2>نکته</h2><p>تا تکمیل واکسن‌ها، تماس با سگ‌های ناشناس و محیط‌های شلوغ را محدود کنید.</p>", 8),
    ("تغذیهٔ سگ بالغ", ["تغذیه"],
     "اصول ساده برای یک رژیم متعادل و ثابت.",
     "<p>غذای باکیفیت و مقدار مناسب مهم‌تر از تنوع زیاد است. تغییر غذا را تدریجی انجام دهید.</p>"
     "<ul><li>وعده‌ها را منظم کنید.</li><li>آب تمیز همیشه در دسترس باشد.</li></ul>", 12),
    ("اجتماعی‌سازی توله در ماه‌های اول", ["آموزش"],
     "چرا آشنایی زودهنگام با آدم‌ها و صداها مهم است.",
     "<p>توله‌ای که در ماه‌های اول تجربه‌های مثبت زیادی داشته باشد، در بزرگسالی آرام‌تر است.</p>"
     "<h2>چه کنیم؟</h2><p>او را مرحله‌به‌مرحله با صداها، سطوح و آدم‌های جدید آشنا کنید، بدون فشار.</p>", 16),
    ("نکات نگهداری در آپارتمان", ["نگهداری"],
     "فضا کم است ولی می‌شود سگ را شاد نگه داشت.",
     "<p>پیاده‌روی منظم، بازی ذهنی و جای استراحت ثابت، مهم‌ترین بخش برنامه‌اند.</p>", 21),
    ("شجره‌نامه چیست و چرا مهم است؟", ["راهنمای خرید", "آموزش"],
     "شجره‌نامه چه چیزهایی را نشان می‌دهد و چه چیزی را نشان نمی‌دهد.",
     "<p>شجره‌نامه خط والدین و اجداد را ثبت می‌کند و در تصمیم جفت‌گیری کمک می‌کند.</p>"
     "<h2>نکته</h2><p>شجره‌نامه به‌تنهایی سلامت را تضمین نمی‌کند؛ کنار آزمایش‌ها دیده شود.</p>", 27),
    ("تمرین فرمان‌های پایه", ["فرمان‌های پایه"],
     "نشستن، ایست و صدا‌زدن؛ سه فرمان اول.",
     "<p>جلسه‌های کوتاه و پاداش‌محور بهتر از جلسه‌های طولانی جواب می‌دهند.</p>", 33),
    ("اخبار مجموعه: زایمان جدید", ["اخبار مجموعه"],
     "یک زایمان تازه ثبت شد.",
     "<p>این خبر نمونه‌ای فرضی برای نمایش بخش اخبار است.</p>", 40),
]


class Command(BaseCommand):
    help = "داده‌ی نمایشی کامل برای تست چشمی سایت عمومی (فرضی). تکراری اجرا شود چیزی دوباره ساخته نمی‌شود."

    def add_arguments(self, parser):
        parser.add_argument("--no-photos", action="store_true", help="عکس‌های رنگی نمونه ساخته نشود.")
        parser.add_argument("--with-photos-on-s3", action="store_true",
                            help="اگر سرور S3 فعال است هم عکس بساز (پیش‌فرض: روی S3 چیزی آپلود نمی‌شود).")

    @transaction.atomic
    def handle(self, *args, **opts):
        call_command("seed_pedigree", verbosity=0)
        call_command("seed_demo", verbosity=0)

        self._breeds()
        self._dogs()
        self._public_flags()
        self._photos(opts)
        self._extras()
        self._blog()
        self._core(opts)
        self.stdout.write(self.style.SUCCESS("داده‌ی نمایشی سایت عمومی آماده است."))

    # ------------------------------------------------------------------ نژادها
    def _variety(self, breed, name, description, faqs=()):
        v, _ = Variety.objects.get_or_create(breed=breed, name=name)
        if not v.description:
            v.description = description
            v.save()
        for i, (q, a) in enumerate(faqs):
            VarietyFAQ.objects.get_or_create(variety=v, question=q, defaults={"answer": a, "sort_order": i})
        return v

    def _breeds(self):
        faq_common = [
            ("آیا توله‌ها شجره‌نامه دارند؟", "بله، شجره‌نامهٔ هر سگ در صفحهٔ او دیده می‌شود."),
            ("می‌توانم قبل از خرید از مجموعه بازدید کنم؟", "بله، با هماهنگی قبلی از طریق فرم تماس یا شمارهٔ مجموعه."),
            ("آزمایش‌های سلامت انجام می‌شود؟", "نتیجهٔ آزمایش‌های ثبت‌شده در پروفایل هر سگ آمده است."),
        ]
        pit = Breed.objects.filter(name="پیت‌بول").first() or Breed.objects.create(name="پیت‌بول", sort_order=0)
        if not pit.description:
            pit.description = ("گروهی از سگ‌های نوع تریر با بدن عضلانی و انرژی بالا. به ورزش روزانه و "
                               "اجتماعی‌سازی درست نیاز دارند.")
            pit.save()
        self._variety(pit, "آمریکن پیت‌بول تریر (APBT)", "نوع ورزشی و چابک؛ معمولاً فعال‌تر از انواع بولی.", faq_common)
        am = Variety.objects.filter(breed=pit, name__contains="AmStaff").first() or \
            self._variety(pit, "آمریکن استافوردشایر تریر (AmStaff)", "")
        if not am.description:
            am.description = "جثهٔ متعادل و خلق‌وخوی اجتماعی؛ مناسب خانواده‌های فعال."
            am.save()
        for q, a in faq_common[:2]:
            VarietyFAQ.objects.get_or_create(variety=am, question=q, defaults={"answer": a})
        std = Variety.objects.filter(breed=pit, name="بولی استاندارد").first() or \
            self._variety(pit, "بولی استاندارد", "")
        if not std.description:
            std.description = "بدنی پهن‌تر و سنگین‌تر؛ معمولاً آرام و وابسته به خانواده."
            std.save()

        dob = Breed.objects.filter(name="دوبرمن").first() or Breed.objects.create(name="دوبرمن", sort_order=1)
        if not dob.description:
            dob.description = "سگی بلندقامت، هوشمند و آموزش‌پذیر که به همراهی و فعالیت ذهنی نیاز دارد."
            dob.save()
        self._variety(dob, "اروپایی", "ساختاری سنگین‌تر با استخوان‌بندی قوی‌تر.", faq_common[:2])
        self._variety(dob, "آمریکایی", "ساختاری ظریف‌تر و کشیده‌تر.", faq_common[:1])

        gsd = Breed.objects.filter(name="ژرمن شپرد").first() or Breed.objects.create(name="ژرمن شپرد", sort_order=2)
        if not gsd.description:
            gsd.description = "نژاد کاری و وفادار. این نژاد عمداً بدون سگ عمومی است تا حالت خالی صفحه دیده شود."
            gsd.save()
        self._variety(gsd, "خط کاری", "فقط برای دیدن حالت «هنوز سگی ثبت نشده».")

    # ------------------------------------------------------------------ سگ‌ها
    def _dog(self, name, **kw):
        dog = Dog.objects.filter(name=name).first()
        if dog:
            return dog
        return Dog.objects.create(name=name, **kw)

    def _dogs(self):
        today = date.today()
        pit = Breed.objects.get(name="پیت‌بول")
        dob = Breed.objects.get(name="دوبرمن")
        apbt = Variety.objects.filter(breed=pit, name__contains="APBT").first()
        am = Variety.objects.filter(breed=pit, name__contains="AmStaff").first()
        std = Variety.objects.get(breed=pit, name="بولی استاندارد")
        eu = Variety.objects.get(breed=dob, name="اروپایی")
        us = Variety.objects.get(breed=dob, name="آمریکایی")
        d = lambda days: today - timedelta(days=days)  # noqa: E731

        # APBT: دو توله‌ی تازه از جفت Rocky × Bella (seed_demo)
        rocky, bella = Dog.objects.filter(name="Rocky").first(), Dog.objects.filter(name="Bella").first()
        if rocky and bella:
            self._dog("Bruno", sex="M", breed=pit, variety=apbt, sire=rocky, dam=bella, birth_date=d(75),
                      role="puppy_for_sale", contact_button_enabled=True, nose_color="red", weight_kg=9)
            self._dog("Mila", sex="F", breed=pit, variety=apbt, sire=rocky, dam=bella, birth_date=d(75),
                      role="puppy_for_sale", contact_button_enabled=True, nose_color="red", weight_kg=8)

        # AmStaff
        thor = self._dog("Thor", sex="M", breed=pit, variety=am, birth_date=date(2020, 4, 10), role="breeder_ready",
                         weight_kg=30, call_name="تور")
        nala = self._dog("Nala", sex="F", breed=pit, variety=am, birth_date=date(2021, 2, 18), role="breeder_resting",
                         weight_kg=24)
        self._dog("Simba", sex="M", breed=pit, variety=am, sire=thor, dam=nala, birth_date=d(90),
                  role="puppy_for_sale", contact_button_enabled=True, weight_kg=11)
        self._dog("Kira", sex="F", breed=pit, variety=am, sire=thor, dam=nala, birth_date=d(90),
                  role="puppy_for_sale", contact_button_enabled=False, weight_kg=10)
        self._dog("Ghost", sex="M", breed=pit, variety=am, birth_date=date(2022, 8, 1), role="breeder_ready",
                  is_public=False)  # عمداً غیرعمومی

        # بولی استاندارد
        duke = self._dog("Duke", sex="M", breed=pit, variety=std, birth_date=date(2022, 1, 5), role="breeder_ready",
                         weight_kg=34)
        princess = self._dog("Princess", sex="F", breed=pit, variety=std, birth_date=date(2022, 3, 9),
                             role="breeder_ready", weight_kg=26, for_sale=True, contact_button_enabled=True)
        self._dog("Oreo", sex="M", breed=pit, variety=std, sire=duke, dam=princess, birth_date=d(50),
                  role="puppy_not_for_sale", role_note="نگه‌داری برای مجموعه")
        self._dog("Peanut", sex="F", breed=pit, variety=std, sire=duke, dam=princess, birth_date=d(50),
                  role="puppy_for_sale", contact_button_enabled=True)

        # دوبرمن
        kaiser = self._dog("Kaiser", sex="M", breed=dob, variety=eu, birth_date=date(2021, 5, 20),
                           role="breeder_ready", weight_kg=40)
        freya = self._dog("Freya", sex="F", breed=dob, variety=eu, birth_date=date(2022, 7, 3),
                          role="breeder_ready", weight_kg=33)
        self._dog("Odin", sex="M", breed=dob, variety=eu, sire=kaiser, dam=freya, birth_date=d(60),
                  role="puppy_for_sale", contact_button_enabled=True)
        self._dog("Hela", sex="F", breed=dob, variety=eu, sire=kaiser, dam=freya, birth_date=d(60),
                  role="puppy_for_sale")
        self._dog("Ace", sex="M", breed=dob, variety=us, birth_date=date(2021, 11, 2), role="breeder_ready")

    def _public_flags(self):
        public_names = SEED_DEMO_PUBLIC + [
            "Bruno", "Mila", "Thor", "Nala", "Simba", "Kira", "Duke", "Princess", "Oreo", "Peanut",
            "Kaiser", "Freya", "Odin", "Hela", "Ace",
        ]
        Dog.objects.filter(name__in=public_names).update(is_public=True)
        Dog.objects.filter(name="Ghost").update(is_public=False)

    # ------------------------------------------------------------------ عکس‌ها
    def _photos(self, opts):
        if opts["no_photos"]:
            return
        if get_active_config() is not None and not opts["with_photos_on_s3"]:
            self.stdout.write("سرور S3 فعال است؛ عکس نمونه آپلود نشد (برای اجبار: --with-photos-on-s3).")
            return
        dogs = Dog.objects.filter(is_public=True).order_by("pk")
        for i, dog in enumerate(dogs):
            if dog.media.exists():
                continue
            top, bottom = PALETTES[i % len(PALETTES)]
            for n in range(2):
                m = DogMedia(dog=dog, kind="photo", caption=f"{dog.name} — نمونه {n + 1}",
                             is_cover=(n == 0), sort_order=n)
                png = make_png(640, 480, top if n == 0 else bottom, bottom if n == 0 else top, band=(n == 1))
                m.file.save(f"demo-{dog.pk}-{n}.png", ContentFile(png), save=False)
                m.save()

    # ------------------------------------------------------------------ سلامت و اخلاق
    def _extras(self):
        hip = HealthTestType.objects.filter(name__contains="لگن").first()
        for name in ["Thor", "Kaiser", "Duke"]:
            dog = Dog.objects.filter(name=name).first()
            if dog and hip and not dog.health_records.exists():
                HealthRecord.objects.create(dog=dog, test_type=hip, result="normal", grade="A",
                                            tested_on=date(2023, 6, 1))
        tags = PersonalityTag.objects.filter(name__in=["بازیگوش", "بغل‌دوست"])
        interests = Interest.objects.filter(name__in=["توپ‌بازی", "شنا"])
        for name in ["Simba", "Kaiser", "Bruno"]:
            dog = Dog.objects.filter(name=name).first()
            if dog and not TemperamentProfile.objects.filter(dog=dog).exists():
                prof = TemperamentProfile.objects.create(
                    dog=dog, energy_level=4, trainability=4, stranger_friendliness=3, child_friendliness=5,
                    dog_sociability=4, dog_aggression=1, human_aggression=1,
                    personality_summary="کنجکاو، اجتماعی و آماده‌ی بازی.",
                )
                prof.personality_tags.set(tags)
                prof.interests.set(interests)

    # ------------------------------------------------------------------ وبلاگ و نظرها
    def _blog(self):
        if Post.objects.filter(title=POSTS[0][0]).exists():
            return
        now = timezone.now()
        cats = {}
        for i, name in enumerate(["راهنمای خرید", "سلامت", "تغذیه", "آموزش", "نگهداری", "اخبار مجموعه"]):
            cats[name] = Category.objects.get_or_create(name=name, defaults={"sort_order": i})[0]
        cats["فرمان‌های پایه"] = Category.objects.get_or_create(
            name="فرمان‌های پایه", defaults={"parent": cats["آموزش"], "sort_order": 0})[0]
        tag = Tag.objects.get_or_create(name="نمونه")[0]

        posts = []
        for title, cat_names, excerpt, html, days in POSTS:
            p = Post.objects.create(title=title, excerpt=excerpt, content=html, status="published",
                                    published_at=now - timedelta(days=days))
            p.categories.set([cats[c] for c in cat_names])
            p.tags.add(tag)
            posts.append(p)
        posts[0].is_featured = True
        posts[0].save()

        for i, (q, a) in enumerate([("چند بار باید توله را ببینم؟", "هر بار که لازم است؛ تعداد مشخصی ندارد."),
                                    ("آیا می‌شود حضوری بازدید کرد؟", "بله، با هماهنگی قبلی.")]):
            PostFAQ.objects.create(post=posts[0], question=q, answer=a, sort_order=i)
        PostFAQ.objects.create(post=posts[1], question="اگر نوبت واکسن را جا انداختم؟",
                               answer="با دامپزشک تماس بگیرید تا برنامه را اصلاح کند.")

        # عمداً دیده نشود
        draft = Post.objects.create(title="پیش‌نویس (نباید دیده شود)", content="<p>پیش‌نویس</p>", status="draft")
        draft.categories.set([cats["آموزش"]])
        future = Post.objects.create(title="نوشتهٔ آینده (نباید دیده شود)", content="<p>بعداً</p>",
                                     status="published", published_at=now + timedelta(days=10))
        future.categories.set([cats["آموزش"]])

        # نظرها
        ct_dog, ct_post = ContentType.objects.get_for_model(Dog), ContentType.objects.get_for_model(Post)
        rocky = Dog.objects.filter(name="Rocky").first()
        simba = Dog.objects.filter(name="Simba").first()
        for ct, obj, name, body, status in [
            (ct_post, posts[0], "سارا", "مطلب مفیدی بود، ممنون.", "approved"),
            (ct_post, posts[0], "کاربر ناشناس", "این نظر در انتظار تأیید است.", "pending"),
            (ct_dog, simba, "رضا", "چقدر بامزه است!", "approved"),
            (ct_dog, rocky, "نگار", "شجره‌نامه‌اش عالی است.", "approved"),
        ]:
            if obj is None:
                continue
            Comment.objects.create(content_type=ct, object_id=obj.pk, name=name, body=body, status=status,
                                   approved_at=now if status == "approved" else None)

    # ------------------------------------------------------------------ تنظیمات و صفحهٔ اصلی
    def _core(self, opts):
        ks = KennelSettings.load()
        ks.about_title = ks.about_title or "دربارهٔ مجموعهٔ ما"
        ks.full_description = ks.full_description or (
            "مجموعهٔ ما پرورش سگ را با تمرکز بر سلامت، شجره‌نامه و خلق‌وخوی خوب انجام می‌دهد.\n"
            "همهٔ سگ‌ها پروفایل مشخص دارند و پیش از واگذاری، راهنمایی نگهداری ارائه می‌شود."
        )
        ks.phone = ks.phone or "02100000000"
        ks.email = ks.email or "info@example.com"
        ks.whatsapp = ks.whatsapp or "09120000000"
        ks.instagram = ks.instagram or "example_kennel"
        ks.address = ks.address or "تهران، نشانی نمونه"
        ks.working_hours = ks.working_hours or "همه‌روزه ۹ تا ۱۸"
        ks.save()
        for i, (q, a) in enumerate([
            ("چطور می‌توانم توله رزرو کنم؟", "از صفحهٔ سگ دکمهٔ تماس را بزنید یا فرم تماس را پر کنید."),
            ("آیا مشاورهٔ نگهداری هم می‌دهید؟", "بله، پس از واگذاری هم پاسخگو هستیم."),
            ("شجره‌نامه چطور تحویل می‌شود؟", "همراه سگ و به‌صورت ثبت‌شده در سیستم مجموعه."),
        ]):
            HomeFAQ.objects.get_or_create(question=q, defaults={"answer": a, "sort_order": i})
        for i, (title, number, suffix) in enumerate([("سگ‌های ثبت‌شده", 120, "+"), ("نژاد", 3, ""), ("رضایت", 98, "٪")]):
            HomeCounter.objects.get_or_create(title=title, defaults={"number": number, "suffix": suffix, "sort_order": i})
        for i, (title, text) in enumerate([
            ("مشاوره", "مشاورهٔ انتخاب توله، تغذیه، رفتار و برنامهٔ واکسن."),
            ("آموزش فرمان", "آموزش فرمان‌های پایه و اجتماعی‌سازی."),
            ("پشتیبانی بعد از واگذاری", "پاسخ به سؤال‌های نگهداری بعد از تحویل توله."),
            ("ثبت و شجره‌نامه", "شجرهٔ هر سگ و سابقهٔ زایمان و سلامت او ثبت و قابل مشاهده است."),
            ("بازدید از مجموعه", "با هماهنگی قبلی می‌توانید سگ‌ها را از نزدیک ببینید."),
        ]):
            HomeCard.objects.get_or_create(title=title, defaults={"text": text, "sort_order": i})

        # عکس‌های رنگی ساده برای کارت‌های حلقهٔ خدمات (همان قاعدهٔ عکس سگ‌ها دربارهٔ S3)
        if opts["no_photos"] or (get_active_config() is not None and not opts["with_photos_on_s3"]):
            return
        for i, card in enumerate(HomeCard.objects.order_by("sort_order", "pk")):
            if card.image or card.image_url:
                continue
            top, bottom = PALETTES[i % len(PALETTES)]
            png = make_png(480, 680, top, bottom, band=(i % 2 == 0))
            card.image.save(f"demo-card-{card.pk}.png", ContentFile(png), save=True)
