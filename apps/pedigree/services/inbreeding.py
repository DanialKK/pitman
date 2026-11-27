"""
ضریب هم‌خونی (COI — Wright) با روش ضریب خویشاوندی (kinship) بازگشتی.

 F(x)     = φ(sire(x), dam(x))
 φ(a, a)  = (1 + F(a)) / 2
 φ(a, b)  = ½ · (φ(sire(x), y) + φ(dam(x), y))     x = «جدیدتر» از a و b

«جدیدتر» با ترتیب توپولوژیک گراف اجداد تعیین می‌شود (نیازی به تاریخ تولد نیست).
والد نامشخص = بنیان‌گذار بی‌ارتباط (سهمی ندارد). نتیجه با حد نسل max_generations محدود می‌شود.
"""
from __future__ import annotations

import sys

from .tree import ancestor_parent_map


def _topological_order(parents: dict) -> dict:
    order: dict[int, int] = {}
    visiting: set[int] = set()

    def visit(n):
        if n in order:
            return
        if n in visiting:  # چرخه (نباید رخ بدهد؛ اعتبارسنجی مانع آن است)
            return
        visiting.add(n)
        for p in parents.get(n, (None, None)):
            if p:
                visit(p)
        visiting.discard(n)
        order[n] = len(order)

    for n in list(parents):
        visit(n)
    return order


class _Kinship:
    def __init__(self, parents):
        self.parents = parents
        self.order = _topological_order(parents)
        self.memo: dict = {}

    def f(self, x):
        s, d = self.parents.get(x, (None, None))
        return self.phi(s, d) if (s and d) else 0.0

    def phi(self, a, b):
        if not a or not b:
            return 0.0
        if a == b:
            return 0.5 * (1.0 + self.f(a))
        key = (a, b) if a < b else (b, a)
        if key in self.memo:
            return self.memo[key]
        oa, ob = self.order.get(a, -1), self.order.get(b, -1)
        x, y = (a, b) if oa > ob else (b, a)
        s, d = self.parents.get(x, (None, None))
        val = 0.5 * (self.phi(s, y) + self.phi(d, y)) if (s or d) else 0.0
        self.memo[key] = val
        return val


def coi_for_pair(sire_id: int | None, dam_id: int | None, max_generations: int = 10) -> float:
    """COI توله‌ی فرضی از جفت‌گیری این پدر و مادر (۰ تا ۱)."""
    if not sire_id or not dam_id:
        return 0.0
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, 5000))
    try:
        parents = ancestor_parent_map([sire_id, dam_id], max_depth=max_generations)
        return round(_Kinship(parents).phi(sire_id, dam_id), 6)
    finally:
        sys.setrecursionlimit(old)


def coi_for_dog(dog, max_generations: int = 10) -> float:
    return coi_for_pair(dog.sire_id, dog.dam_id, max_generations)


def coi_percent(value: float) -> str:
    return f"{value * 100:.2f}%"
