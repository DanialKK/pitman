from django.test import TestCase

from apps.pedigree.services.inbreeding import coi_for_dog, coi_for_pair
from apps.pedigree.services.tree import (
    build_pedigree, descendant_ids, flatten_for_grid, would_create_cycle,
)

from .factories import make_dog


class InbreedingTests(TestCase):
    def setUp(self):
        self.gs = make_dog("GS", "M")
        self.gd = make_dog("GD", "F")

    def test_unrelated_is_zero(self):
        a, b = make_dog(sex="M"), make_dog(sex="F")
        self.assertEqual(coi_for_pair(a.pk, b.pk), 0.0)

    def test_unknown_parent_is_zero(self):
        self.assertEqual(coi_for_pair(None, self.gd.pk), 0.0)

    def test_full_siblings_mating_gives_025(self):
        m = make_dog("m", "M", sire=self.gs, dam=self.gd)
        f = make_dog("f", "F", sire=self.gs, dam=self.gd)
        self.assertAlmostEqual(coi_for_pair(m.pk, f.pk), 0.25)
        pup = make_dog("pup", "M", sire=m, dam=f)
        self.assertAlmostEqual(coi_for_dog(pup), 0.25)

    def test_half_siblings_gives_0125(self):
        other_dam = make_dog("od", "F")
        m = make_dog("m", "M", sire=self.gs, dam=self.gd)
        f = make_dog("f", "F", sire=self.gs, dam=other_dam)
        self.assertAlmostEqual(coi_for_pair(m.pk, f.pk), 0.125)

    def test_parent_offspring_mating_gives_025(self):
        son = make_dog("son", "M", sire=self.gs, dam=self.gd)
        # مادر (gd) با پسرش جفت‌گیری کند
        self.assertAlmostEqual(coi_for_pair(son.pk, self.gd.pk), 0.25)

    def test_grandparent_grandchild_gives_0125(self):
        son = make_dog("son", "M", sire=self.gs, dam=self.gd)
        granddaughter = make_dog("gdd", "F", sire=son, dam=make_dog("x", "F"))
        self.assertAlmostEqual(coi_for_pair(self.gs.pk, granddaughter.pk), 0.125)


class TreeTests(TestCase):
    def setUp(self):
        self.gs1, self.gd1 = make_dog("GS1", "M"), make_dog("GD1", "F")
        self.sire = make_dog("Sire", "M", sire=self.gs1, dam=self.gd1)
        self.dam = make_dog("Dam", "F")
        self.dog = make_dog("Dog", "M", sire=self.sire, dam=self.dam)

    def test_build_pedigree_positions(self):
        root = build_pedigree(self.dog, 3)
        self.assertEqual(root.dog, self.dog)
        self.assertEqual(root.sire.position, 2)
        self.assertEqual(root.dam.position, 3)
        self.assertEqual(root.sire.dog, self.sire)
        self.assertEqual(root.sire.sire.dog, self.gs1)
        self.assertIsNone(root.dam.sire.dog)  # والد نامشخص

    def test_query_count_is_per_generation_not_per_dog(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as ctx:
            build_pedigree(self.dog, 3)
        # حداکثر ۲ کوئری (سگ‌ها + رسانه‌ها) برای هر نسل، مستقل از تعداد سگ‌ها
        self.assertLessEqual(len(ctx), 2 * 3)

    def test_grid_cells_cover_all_rows(self):
        root = build_pedigree(self.dog, 3)
        cells = flatten_for_grid(root, 3)
        self.assertEqual(len(cells), 1 + 2 + 4 + 8)
        self.assertEqual(sum(c.row_span for c in cells if c.generation == 3), 8)

    def test_cycle_detection(self):
        # gs1 را فرزندِ نوه‌اش کنیم: چرخه
        self.assertTrue(would_create_cycle(self.gs1.pk, self.dog.pk, None))
        self.assertTrue(would_create_cycle(self.gs1.pk, None, self.sire.pk))
        self.assertFalse(would_create_cycle(self.dog.pk, self.sire.pk, self.dam.pk))

    def test_descendants(self):
        self.assertEqual(descendant_ids(self.gs1.pk), {self.sire.pk, self.dog.pk})
