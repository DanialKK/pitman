"""
منطق ساخت درخت شجره‌نامه (بدون وابستگی به قالب/ویو).

شماره‌گذاری Ahnentafel:  ۱ = خود سگ، ۲ = پدر، ۳ = مادر،
برای هر گره n: پدرش 2n و مادرش 2n+1 است. این شماره موقعیت جد را در نمودار تعیین می‌کند.
"""
from __future__ import annotations

from dataclasses import dataclass, field

MAX_GENERATIONS = 8


@dataclass
class PedigreeNode:
    position: int           # شمارهٔ Ahnentafel
    generation: int         # ۰ = خود سگ
    dog: object | None      # Dog یا None (والد نامشخص)
    sire: "PedigreeNode | None" = None
    dam: "PedigreeNode | None" = None


@dataclass
class PedigreeCell:
    """یک خانه از نمودار گرید: ستون = نسل، ردیف‌ها با rowspan."""
    position: int
    generation: int
    dog: object | None
    row_start: int
    row_span: int
    is_sire_side: bool


def _dog_model():
    from apps.pedigree.models import Dog

    return Dog


def build_pedigree(dog, generations: int = 4, with_media: bool = True) -> PedigreeNode:
    """
    درخت اجداد را نسل‌به‌نسل با یک query در هر نسل می‌سازد (نه یک query برای هر سگ).
    """
    Dog = _dog_model()
    generations = max(1, min(int(generations), MAX_GENERATIONS))
    root = PedigreeNode(position=1, generation=0, dog=dog)
    level = [root]
    for gen in range(1, generations + 1):
        ids = set()
        for node in level:
            if node.dog:
                ids.update(i for i in (node.dog.sire_id, node.dog.dam_id) if i)
        dogs = {}
        if ids:
            from apps.pedigree.selectors import media_prefetch

            qs = Dog.objects.filter(pk__in=ids).select_related("breed", "variety", "coat_color")
            if with_media:
                qs = qs.prefetch_related(media_prefetch())
            dogs = {d.pk: d for d in qs}
        next_level = []
        for node in level:
            sire = dogs.get(node.dog.sire_id) if node.dog else None
            dam = dogs.get(node.dog.dam_id) if node.dog else None
            node.sire = PedigreeNode(node.position * 2, gen, sire)
            node.dam = PedigreeNode(node.position * 2 + 1, gen, dam)
            next_level.extend([node.sire, node.dam])
        level = next_level
    return root


def flatten_for_grid(root: PedigreeNode, generations: int) -> list[PedigreeCell]:
    """
    ستون‌ها: نسل ۰ (چپ/راست بسته به RTL) تا نسل n.
    هر خانهٔ نسل g به اندازهٔ 2^(n-g) ردیف جا می‌گیرد.
    """
    total_rows = 2 ** generations
    cells: list[PedigreeCell] = []

    def walk(node: PedigreeNode, first_row: int):
        span = 2 ** (generations - node.generation)
        cells.append(
            PedigreeCell(
                position=node.position, generation=node.generation, dog=node.dog,
                row_start=first_row, row_span=span,
                is_sire_side=(node.position == 1) or bin(node.position)[3] == "0",
            )
        )
        if node.sire:
            half = span // 2
            walk(node.sire, first_row)
            walk(node.dam, first_row + half)

    walk(root, 1)
    assert sum(c.row_span for c in cells if c.generation == generations) == total_rows
    return cells


def ancestor_parent_map(dog_ids, max_depth: int | None = None) -> dict[int, tuple[int | None, int | None]]:
    """{dog_id: (sire_id, dam_id)} برای خود سگ‌ها و همهٔ اجدادشان (با حد عمق اختیاری)."""
    Dog = _dog_model()
    parents: dict[int, tuple] = {}
    frontier = {i for i in dog_ids if i}
    depth = 0
    while frontier:
        frontier -= parents.keys()
        if not frontier or (max_depth is not None and depth > max_depth):
            break
        nxt = set()
        for pk, s, d in Dog.objects.filter(pk__in=frontier).values_list("pk", "sire_id", "dam_id"):
            parents[pk] = (s, d)
            nxt.update(i for i in (s, d) if i)
        frontier = nxt
        depth += 1
    return parents


def would_create_cycle(dog_id: int | None, sire_id: int | None, dam_id: int | None) -> bool:
    """آیا تعیین این پدر/مادر برای dog_id باعث می‌شود سگ جدِ خودش شود؟"""
    if not dog_id:
        return False
    ancestors = ancestor_parent_map([sire_id, dam_id])
    return dog_id in ancestors or dog_id in (sire_id, dam_id)


def descendant_ids(dog_id: int, limit: int = 2000) -> set[int]:
    """همهٔ نوادگان (فرزند، نوه، ...)."""
    Dog = _dog_model()
    from django.db.models import Q

    found: set[int] = set()
    frontier = {dog_id}
    while frontier and len(found) < limit:
        kids = set(
            Dog.objects.filter(Q(sire_id__in=frontier) | Q(dam_id__in=frontier)).values_list("pk", flat=True)
        ) - found
        found |= kids
        frontier = kids
    return found
