"""
منطق جفت‌گیری: آمار هر سگ، هشدارهای جفت‌گیری و اتصال زایمان به جفت‌گیری.
(بدون وابستگی به قالب/ویو؛ برای API و گزارش‌های بعدی هم قابل استفاده.)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from apps.pedigree.models import DogDisease, HealthRecord, Litter
from apps.pedigree.services.inbreeding import coi_for_pair

from .models import Mating


# ---------------------------------------------------------------- آمار هر سگ
def dog_breeding_summary(dog) -> dict:
    """چند بار جفت خورده، چند زایمان، چند توله، نتیجه‌ی هر جفت‌گیری."""
    side = "sire" if dog.sex == "M" else "dam"
    matings = list(
        Mating.objects.filter(**{side: dog}).select_related("sire", "dam", "litter").order_by("-mated_on", "-id")
    )
    litters = list(Litter.objects.filter(**{side: dog}).prefetch_related("puppies").order_by("-birth_date", "-id"))

    by_status = {label: 0 for _, label in Mating.Status.choices}
    for m in matings:
        by_status[m.get_status_display()] += 1
    decided = [m for m in matings if not m.is_open]
    success = [m for m in decided if m.status == Mating.Status.LITTER]

    born_alive = sum(l.born_alive or 0 for l in litters)
    stillborn = sum(l.stillborn or 0 for l in litters)
    return {
        "matings": matings,
        "litters": litters,
        "mating_count": len(matings),
        "open_count": sum(1 for m in matings if m.is_open),
        "litter_count": len(litters),
        "born_alive": born_alive,
        "stillborn": stillborn,
        "puppies_registered": sum(len(l.puppies.all()) for l in litters),
        "avg_litter_size": round(born_alive / len(litters), 1) if litters else None,
        "success_rate": round(100 * len(success) / len(decided)) if decided else None,
        "by_status": {k: v for k, v in by_status.items() if v},
    }


# ---------------------------------------------------------------- هشدارها
@dataclass(frozen=True)
class MatingWarning:
    level: str  # "danger" | "warn" | "info"
    text: str


def _age_years(dog, on: date):
    if not dog.birth_date:
        return None
    return (on - dog.birth_date).days / 365.25


def mating_warnings(sire, dam, on_date: date | None = None) -> list[MatingWarning]:
    """هشدارهای ایمنی/ژنتیکی برای جفت‌گیریِ این نر و ماده (مشاوره‌ای؛ مانع ثبت نمی‌شود)."""
    on_date = on_date or date.today()
    out: list[MatingWarning] = []

    for dog in (sire, dam):
        reason = dog.breeding_block_reason(on_date)
        if reason:
            out.append(MatingWarning("danger", reason))
        if dog.role == dog.Role.BREEDER_RESTING:
            out.append(MatingWarning("warn", f"«{dog.name}» در وضعیت «مولد — فعلاً آماده نیست» است"
                                             + (f": {dog.role_note}" if dog.role_note else ".")))
        if dog.role in (dog.Role.PUPPY_FOR_SALE, dog.Role.PUPPY_NOT_FOR_SALE):
            out.append(MatingWarning("warn", f"«{dog.name}» در وضعیت «توله» ثبت شده است."))

    # سن
    a, b = _age_years(dam, on_date), _age_years(sire, on_date)
    if a is not None and a < 1.5:
        out.append(MatingWarning("warn", f"ماده کمتر از ۱٫۵ سال دارد ({a:.1f} سال)."))
    if a is not None and a >= 8:
        out.append(MatingWarning("warn", f"ماده ۸ سال یا بیشتر دارد ({a:.1f} سال)."))
    if b is not None and b < 1:
        out.append(MatingWarning("warn", f"نر کمتر از یک سال دارد ({b:.1f} سال)."))

    # فاصلهٔ زایمان‌ها
    last = Litter.objects.filter(dam=dam, birth_date__isnull=False).order_by("-birth_date").first()
    if last and last.birth_date and 0 <= (on_date - last.birth_date).days < 180:
        out.append(MatingWarning("warn", f"ماده کمتر از ۶ ماه پیش زایمان داشته ({last.birth_date})."))
    if Mating.objects.filter(dam=dam, status__in=Mating.OPEN_STATUSES).exists():
        out.append(MatingWarning("warn", "برای این ماده جفت‌گیریِ بدون نتیجه (در انتظار / آبستن) ثبت شده است."))

    # بیماری‌های ارثی
    def hereditary(dog):
        return {d.disease_id: d.disease.name for d in
                DogDisease.objects.filter(dog=dog, status__in=DogDisease.CURRENT, disease__is_hereditary=True).select_related("disease")}

    hs, hd = hereditary(sire), hereditary(dam)
    for did in hs.keys() & hd.keys():
        out.append(MatingWarning("danger", f"هر دو والد بیماری ارثی «{hs[did]}» دارند."))
    for did in hs.keys() ^ hd.keys():
        name = hs.get(did) or hd.get(did)
        who = "نر" if did in hs else "ماده"
        out.append(MatingWarning("warn", f"{who} بیماری ارثی «{name}» دارد."))

    # نتایج آزمایش: ناقل/مبتلا در هر دو
    def risky(dog):
        return {r.test_type_id: r.test_type.name for r in
                HealthRecord.objects.filter(dog=dog, result__in=HealthRecord.RISKY).select_related("test_type")}

    rs, rd = risky(sire), risky(dam)
    for tid in rs.keys() & rd.keys():
        out.append(MatingWarning("danger", f"هر دو والد در آزمایش «{rs[tid]}» نتیجهٔ ناقل/مبتلا/غیرنرمال دارند."))
    for tid in rs.keys() ^ rd.keys():
        name = rs.get(tid) or rd.get(tid)
        who = "نر" if tid in rs else "ماده"
        out.append(MatingWarning("info", f"{who} در آزمایش «{name}» نتیجهٔ پرریسک دارد؛ طرف مقابل را بررسی کنید."))

    # هم‌خونی توله‌ها
    coi = coi_for_pair(sire.pk, dam.pk)
    if coi >= 0.125:
        out.append(MatingWarning("danger", f"ضریب هم‌خونی توله‌ها {coi * 100:.1f}% است (بالا)."))
    elif coi >= 0.0625:
        out.append(MatingWarning("warn", f"ضریب هم‌خونی توله‌ها {coi * 100:.1f}% است."))
    return out


def predicted_coi(sire, dam) -> float:
    return coi_for_pair(sire.pk, dam.pk)


# ---------------------------------------------------------------- اتصال زایمان
def link_litter_to_mating(litter, mating_id) -> bool:
    """بعد از ثبت زایمان، آن را به جفت‌گیری مربوط وصل می‌کند (فقط اگر پدر و مادر یکی باشند)."""
    if not mating_id or not str(mating_id).isdigit():
        return False
    mating = Mating.objects.filter(pk=int(mating_id), sire_id=litter.sire_id, dam_id=litter.dam_id, litter__isnull=True).first()
    if not mating:
        return False
    mating.litter = litter
    mating.save()
    return True


def upcoming_births(days: int = 21):
    today = date.today()
    return [m for m in Mating.objects.filter(status__in=Mating.OPEN_STATUSES).select_related("sire", "dam")
            if m.expected_due and today - timedelta(days=14) <= m.expected_due <= today + timedelta(days=days)]
