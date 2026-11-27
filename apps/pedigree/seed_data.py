"""
داده‌های اولیه‌ی لیست‌های پایه برای پیت‌بول‌ها.
مدیر هر مورد را می‌تواند از پنل ویرایش، غیرفعال یا موارد جدید اضافه کند.
(seed idempotent است: چند بار اجرا شود تکراری نمی‌سازد.)
"""

# نژادهای اصلی: (نام فارسی، نام انگلیسی، توضیح)
BREEDS = [
    ("پیت‌بول", "Pit Bull", "گروه سگ‌های نوع پیت‌بول. نژاد/نوع دیگری (مثلاً دوبرمن) را مدیر از پنل اضافه می‌کند."),
]

# زیرمجموعه‌ها: (نژاد اصلی، نام فارسی، نام انگلیسی، میکس؟، توضیح)
VARIETIES = [
    ("پیت‌بول", "آمریکن پیت‌بول تریر (APBT)", "American Pit Bull Terrier", False,
     "نژاد اصلی «پیت‌بول». در AKC ثبت نمی‌شود؛ در UKC و ADBA شناخته می‌شود."),
    ("پیت‌بول", "آمریکن استافوردشایر تریر (AmStaff)", "American Staffordshire Terrier", False,
     "از همان تبار APBT؛ در AKC با این نام ثبت می‌شود."),
    ("پیت‌بول", "استافوردشایر بول تریر (SBT)", "Staffordshire Bull Terrier", False, "نژاد بریتانیایی، جثهٔ کوچک‌تر."),
    ("پیت‌بول", "آمریکن بولی (American Bully)", "American Bully", False,
     "نژاد جدیدتر (از دههٔ ۱۹۸۰) با تبار APBT و بولداگ‌ها."),
    ("پیت‌بول", "بولی پاکت", "Pocket Bully", False, "نوع کوچک‌اندام بولی."),
    ("پیت‌بول", "بولی استاندارد", "Standard Bully", False, ""),
    ("پیت‌بول", "بولی کلاسیک", "Classic Bully", False, "سبک‌تر از استاندارد، به APBT/AmStaff نزدیک‌تر."),
    ("پیت‌بول", "بولی XL", "XL Bully", False, "نوع درشت‌اندام بولی."),
    ("پیت‌بول", "بولی اکستریم / اگزوتیک", "Extreme / Exotic Bully", False, ""),
    ("پیت‌بول", "ردنوز (Red Nose)", "Red Nose Pit Bull", False,
     "معمولاً به رنگ بینی/خط خون اشاره دارد، نه یک نژاد مستقل؛ برای ثبت راحت اینجا گذاشته شده."),
    ("پیت‌بول", "بلونوز (Blue Nose)", "Blue Nose Pit Bull", False, "معمولاً به رنگ آبی/خاکستری مو و بینی اشاره دارد."),
    ("پیت‌بول", "میکس پیت‌بول × تریر", "Pit Bull × Terrier mix", True, ""),
    ("پیت‌بول", "میکس پیت‌بول × بولی", "Pit Bull × Bully mix", True, ""),
    ("پیت‌بول", "میکس پیت‌بول × سایر", "Pit Bull × other mix", True, "در توضیح میکس بنویسید."),
]

COLORS = [
    ("مشکی", "Black", "#111111"), ("سفید", "White", "#FFFFFF"), ("آبی / خاکستری", "Blue", "#6B7B8C"),
    ("قرمز", "Red", "#9C4A2F"), ("فاون (بژ)", "Fawn", "#C9A06B"), ("ببری", "Brindle", "#5A4632"),
    ("شکلاتی", "Chocolate", "#4A2E22"), ("سه‌رنگ", "Tri-color", ""), ("لیلک", "Lilac", "#8D7C8C"),
    ("شامپاین", "Champagne", "#E3CFA8"), ("لکه‌دار (پیبالد)", "Piebald", ""), ("مرل", "Merle", ""),
]

REGISTRIES = [
    ("ثبت داخلی پیت من", "Pit Man internal registry", "ایران", ""),
]

# (نام، انگلیسی، دسته، توصیه‌شده؟)
HEALTH_TESTS = [
    ("ارزیابی لگن (دیسپلازی)", "Hip evaluation", "ortho", True),
    ("ارزیابی آرنج", "Elbow evaluation", "ortho", True),
    ("کشک‌های زانو (Patella)", "Patella evaluation", "ortho", False),
    ("پارگی رباط صلیبی (CCL)", "CCL / knee exam", "ortho", False),
    ("معاینه قلب / اکوکاردیوگرافی", "Cardiac exam", "cardiac", True),
    ("پنل تیروئید", "Thyroid panel", "endocrine", True),
    ("معاینه چشم", "Eye exam", "eye", True),
    ("معاینه پوست (دمودکس و ...)", "Skin / demodex exam", "skin", False),
    ("DNA — آتاکسی مخچه‌ای / NCL4A", "DNA: Cerebellar ataxia (NCL4A)", "dna", True),
    ("DNA — تحلیل شبکیه CRD1 (PDE6B)", "DNA: PRA-CRD1", "dna", True),
    ("DNA — تحلیل شبکیه CRD2", "DNA: PRA-CRD2", "dna", False),
    ("DNA — هیپریوریکوزوری (HUU)", "DNA: Hyperuricosuria", "dna", False),
    ("DNA — متهموگلوبینمی (CYB5R3)", "DNA: Methemoglobinemia", "dna", False),
    ("بروسلا کانیس (قبل از جفت‌گیری)", "Brucella canis screening", "infectious", True),
    ("شنوایی (BAER)", "Hearing (BAER)", "other", False),
]

PERSONALITY_TAGS = [
    "بازیگوش", "آرام", "پرانرژی", "بغل‌دوست", "لجباز", "خجالتی", "اجتماعی", "مستقل",
    "باهوش", "شیطان", "وفادار", "محتاط", "کنجکاو", "حساس به صدا", "دلقک",
]

INTERESTS = [
    "توپ‌بازی", "طناب‌کشی", "شنا", "دویدن", "گردش و پیاده‌روی", "وزنه‌کشی",
    "جویدن استخوان / اسباب‌بازی", "خوابیدن روی مبل", "بازی با سگ‌های دیگر", "فرمان‌پذیری و تمرین",
]

# بیماری‌ها: (نام فارسی، انگلیسی، ارثی؟) — مدیر/ویرایشگر موارد جدید را از پنل اضافه می‌کند
DISEASES = [
    ("دیسپلازی لگن (HD)", "Hip dysplasia", True),
    ("دیسپلازی آرنج", "Elbow dysplasia", True),
    ("آتاکسی مخچه‌ای", "Cerebellar ataxia", True),
    ("آب‌مروارید ارثی", "Hereditary cataract", True),
    ("تنگی آئورت / بیماری قلبی", "Aortic stenosis / heart disease", True),
    ("کم‌کاری تیروئید", "Hypothyroidism", True),
    ("حساسیت پوستی / آتوپی", "Atopic dermatitis", True),
    ("صرع", "Epilepsy", True),
    ("جرب دمودکتیک (دمودکس)", "Demodicosis", False),
    ("پارگی رباط صلیبی", "CCL rupture", False),
    ("پیچ‌خوردگی معده (GDV)", "Bloat / GDV", False),
    ("عفونت پوستی (پیودرما)", "Pyoderma", False),
    ("عفونت گوش", "Ear infection", False),
    ("پاروویروس", "Parvovirus", False),
    ("دیستمپر", "Distemper", False),
    ("سرفهٔ کنل", "Kennel cough", False),
    ("بروسلوز", "Brucellosis", False),
    ("بابزیوز (تب کنه‌ای)", "Babesiosis", False),
    ("اهرلیشیوز", "Ehrlichiosis", False),
]
