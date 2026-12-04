"""
ساخت QR هر سگ (SVG برای چاپ برداری، PNG برای استفادهٔ سریع).

اولویت طراحی: اسکن سریع و راحت در اندازهٔ کوچک (پلاک و لباس سگ).
 - تصحیح خطای Q (۲۵٪) و رنگ سیاه روی سفید با حاشیهٔ استاندارد ۴ ماژول.
 - نوشتهٔ لاتین وسط، فقط یک جعبهٔ کوچک روی ماژول‌های مرکزی است (حدود ۵٪ سطح)؛
   اندازه‌اش به‌صورت خودکار با نسخهٔ QR هماهنگ می‌شود و روی الگوهای موقعیت‌یاب نمی‌افتد.
 - اگر آدرس بلند باشد و QR به نسخهٔ ۷ برسد (الگوی هم‌ترازی دقیقاً وسط می‌افتد) نوشته حذف می‌شود.
"""
from dataclasses import dataclass
from io import BytesIO

import segno

from . import qr_font

QUIET_ZONE = 4  # ماژول؛ استاندارد QR
ERROR_LEVEL = "q"
MAX_LABEL_VERSION = 6  # از نسخهٔ ۷ به بعد وسط QR الگوی هم‌ترازی دارد
LABEL_WIDTH_FRACTION = 0.44  # حداکثر پهنای جعبه نسبت به پهنای QR
LABEL_HEIGHT_FRACTION = 0.16
MIN_LABEL_HEIGHT = 5  # ماژول
MIN_CAP = 2.0  # کمترین ارتفاع خوانای حرف (ماژول)؛ کوچک‌تر از این نوشته حذف می‌شود


def _nearest_odd(x: float) -> int:
    lower = int(x) if int(x) % 2 else int(x) - 1
    return max(lower if x - lower < lower + 2 - x else lower + 2, 1)


@dataclass(frozen=True)
class Layout:
    size: int  # تعداد ماژول‌های هر ضلع (بدون حاشیه)
    version: int
    label: str  # خالی = بدون نوشته
    box_w: int = 0
    box_h: int = 0
    unit: float = 0.0  # اندازهٔ هر پیکسل فونت (واحد ماژول)
    dropped: bool = False  # نوشته خواسته شده بود ولی برای حفظ اسکن/خوانایی حذف شد

    @property
    def box_x(self):
        return (self.size - self.box_w) // 2

    @property
    def box_y(self):
        return (self.size - self.box_h) // 2

    @property
    def cap(self):
        """ارتفاع حرف بزرگ به ماژول."""
        return self.unit * qr_font.GLYPH_H


def dog_qr_url(dog, request=None) -> str:
    """آدرس کامل صفحهٔ عمومی سگ که داخل QR می‌رود (PUBLIC_BASE_URL، وگرنه دامنهٔ همین درخواست)."""
    from django.conf import settings

    base = settings.PUBLIC_BASE_URL
    if not base and request is not None:
        base = request.build_absolute_uri("/").rstrip("/")
    return f"{base}{dog.get_public_url()}"


def clean_label(label: str) -> str:
    text = " ".join((label or "").upper().split())
    return "".join(ch for ch in text if ch in qr_font.SUPPORTED)


def make_symbol(url: str):
    return segno.make(url, error=ERROR_LEVEL, micro=False, boost_error=False)


def plan_layout(symbol, label: str) -> Layout:
    n = symbol.symbol_size(border=0)[0]
    label = clean_label(label)
    if not label:
        return Layout(size=n, version=symbol.version, label="")
    dropped = Layout(size=n, version=symbol.version, label="", dropped=True)
    if symbol.version > MAX_LABEL_VERSION:
        return dropped
    box_h = max(MIN_LABEL_HEIGHT, _nearest_odd(n * LABEL_HEIGHT_FRACTION))
    box_w = _nearest_odd(n * LABEL_WIDTH_FRACTION)
    # ۱ ماژول فاصله از هر طرف جعبه؛ نوشته در پهنا یا ارتفاع هرکدام محدودتر است جا می‌شود
    unit = min((box_h - 2) / qr_font.GLYPH_H, (box_w - 2) / qr_font.text_units(label))
    if unit * qr_font.GLYPH_H < MIN_CAP:
        return dropped
    return Layout(size=n, version=symbol.version, label=label, box_w=box_w, box_h=box_h, unit=unit)


def _in_box(layout: Layout, x: int, y: int) -> bool:
    return (layout.label != "" and layout.box_x <= x < layout.box_x + layout.box_w
            and layout.box_y <= y < layout.box_y + layout.box_h)


def label_rects(lay: Layout):
    """مستطیل‌های نوشته به مختصات ماژول (بدون حاشیه)، دقیقاً وسط QR."""
    if not lay.label:
        return []
    w = qr_font.text_units(lay.label) * lay.unit
    h = qr_font.GLYPH_H * lay.unit
    ox = lay.size / 2 - w / 2
    oy = lay.size / 2 - h / 2
    return [(ox + x * lay.unit, oy + y * lay.unit, rw * lay.unit, rh * lay.unit)
            for x, y, rw, rh in qr_font.text_rects(lay.label)]


def _dark_runs(symbol, lay):
    for y, row in enumerate(symbol.matrix):
        x = 0
        while x < lay.size:
            if row[x] and not _in_box(lay, x, y):
                start = x
                while x < lay.size and row[x] and not _in_box(lay, x, y):
                    x += 1
                yield start, y, x - start
            else:
                x += 1


def render_svg(url: str, label: str = "") -> str:
    symbol = make_symbol(url)
    lay = plan_layout(symbol, label)
    total = lay.size + 2 * QUIET_ZONE
    q = QUIET_ZONE
    parts = [f"M{x + q} {y + q}h{w}v1h-{w}z" for x, y, w in _dark_runs(symbol, lay)]
    parts += [f"M{x + q:.3f} {y + q:.3f}h{w:.3f}v{h:.3f}h-{w:.3f}z" for x, y, w, h in label_rects(lay)]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'shape-rendering="crispEdges" width="{total * 10}" height="{total * 10}">'
        f'<rect width="{total}" height="{total}" fill="#fff"/>'
        f'<path d="{"".join(parts)}" fill="#000"/></svg>'
    )


def render_png(url: str, label: str = "", target_px: int = 1000) -> bytes:
    """PNG با ماژول‌های کاملاً تیز (مقیاس صحیح)، حدود target_px پیکسل."""
    from PIL import Image, ImageDraw

    symbol = make_symbol(url)
    lay = plan_layout(symbol, label)
    total = lay.size + 2 * QUIET_ZONE
    scale = max(4, -(-target_px // total))  # گرد به بالا
    img = Image.new("L", (total * scale, total * scale), 255)
    draw = ImageDraw.Draw(img)
    for x, y, w in _dark_runs(symbol, lay):
        draw.rectangle([(x + QUIET_ZONE) * scale, (y + QUIET_ZONE) * scale,
                        (x + w + QUIET_ZONE) * scale - 1, (y + 1 + QUIET_ZONE) * scale - 1], fill=0)
    for x, y, w, h in label_rects(lay):
        draw.rectangle([round((x + QUIET_ZONE) * scale), round((y + QUIET_ZONE) * scale),
                        round((x + w + QUIET_ZONE) * scale) - 1, round((y + h + QUIET_ZONE) * scale) - 1], fill=0)
    buf = BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
