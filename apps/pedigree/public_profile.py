"""
Everything the public dog page is allowed to show, in one place.

The template only reads what this module returns (plus a few basic Dog fields), so a new model
field is never exposed by accident. Deliberately NOT included anywhere:
owners/buyers/Person data, prices, phone numbers, microchip/tattoo numbers, `notes`, `role_note`,
`created_by`, mating records, lab names, vet names, document links, free-text notes of any
health/temperament record, and the incident/behaviour/training logs of the temperament profile.
"""
from __future__ import annotations

from .models import (
    Dog, DogDisease, DogRegistration, DogTitle, HealthRecord, MedicalEvent, TemperamentProfile, TemperamentTest,
)
from .selectors import breeding_summary, public_offspring
from .services.tree import build_pedigree, flatten_for_grid

# 1..5 scales shown on the public page, in display order. Labels come from the model's verbose_name.
TEMPERAMENT_SCALES = (
    "energy_level", "trainability", "confidence", "stranger_friendliness", "child_friendliness",
    "dog_sociability", "dog_aggression", "human_aggression", "prey_drive", "protectiveness",
    "handling_tolerance", "separation_anxiety", "barking",
)

# Result -> visual tone used by the template ("ok", "warn", "bad", "muted").
HEALTH_TONES = {
    "clear": "ok", "normal": "ok", "carrier": "warn", "abnormal": "bad", "affected": "bad",
    "pending": "muted", "unknown": "muted",
}
DISEASE_TONES = {"active": "bad", "chronic": "bad", "suspected": "warn", "recovered": "ok"}


def _label(model, name):
    return str(model._meta.get_field(name).verbose_name)


def _appearance(dog):
    rows = []

    def add(name, value):
        if value not in (None, "", []):
            rows.append((_label(Dog, name), value))

    add("coat_color", dog.coat_color.name if dog.coat_color_id else "")
    add("coat_pattern", dog.get_coat_pattern_display() if dog.coat_pattern else "")
    add("nose_color", dog.get_nose_color_display() if dog.nose_color else "")
    add("eye_color", dog.eye_color)
    add("markings", dog.markings)
    add("ear_type", dog.get_ear_type_display() if dog.ear_type else "")
    add("tail_type", dog.get_tail_type_display() if dog.tail_type else "")
    if dog.weight_kg:
        add("weight_kg", f"{dog.weight_kg.normalize():f} کیلوگرم")
    if dog.height_cm:
        add("height_cm", f"{dog.height_cm.normalize():f} سانتی‌متر")
    return rows


def _temperament(dog):
    profile = (
        TemperamentProfile.objects.filter(dog=dog).prefetch_related("personality_tags", "interests").first()
    )
    if profile is None:
        return None
    scales = []
    for name in TEMPERAMENT_SCALES:
        value = getattr(profile, name, None)
        if value:
            scales.append({
                "label": _label(TemperamentProfile, name),
                "value": value,
                "dots": [i < value for i in range(5)],
            })
    data = {
        "scales": scales,
        "tags": [t.name for t in profile.personality_tags.all()],
        "interests": [i.name for i in profile.interests.all()],
        "summary": profile.personality_summary,
        "likes": profile.likes,
        "assessed_on": profile.last_assessed_on,
    }
    if not (scales or data["tags"] or data["interests"] or data["summary"] or data["likes"]):
        return None
    return data


def _health(dog):
    tests = [
        {
            "name": r.test_type.name,
            "result": r.get_result_display(),
            "tone": HEALTH_TONES.get(r.result, "muted"),
            "grade": r.grade,
            "tested_on": r.tested_on,
        }
        for r in HealthRecord.objects.filter(dog=dog).select_related("test_type").order_by("-tested_on", "pk")
    ]
    diseases = [
        {
            "name": d.disease.name,
            "status": d.get_status_display(),
            "tone": DISEASE_TONES.get(d.status, "muted"),
            "severity": d.get_severity_display() if d.severity else "",
            "diagnosed_on": d.diagnosed_on,
            "resolved_on": d.resolved_on,
        }
        for d in DogDisease.objects.filter(dog=dog).select_related("disease").order_by("-diagnosed_on", "pk")
    ]
    vaccines = [
        {"title": e.title, "performed_on": e.performed_on, "next_due": e.next_due}
        for e in MedicalEvent.objects.filter(dog=dog, kind="vaccine").order_by("-performed_on", "pk")
    ]
    behaviour_tests = [
        {"name": t.test_name, "result": t.get_result_display(), "score": t.score, "tested_on": t.tested_on}
        for t in TemperamentTest.objects.filter(dog=dog).order_by("-tested_on", "pk")
    ]
    return {"tests": tests, "diseases": diseases, "vaccines": vaccines, "behaviour_tests": behaviour_tests}


def _recognition(dog):
    titles = [
        {"title": t.title, "category": t.get_category_display(), "awarded_on": t.awarded_on, "event": t.event_name}
        for t in DogTitle.objects.filter(dog=dog).order_by("-awarded_on", "pk")
    ]
    registrations = [
        {"registry": r.registry.name, "number": r.number, "registered_on": r.registered_on}
        for r in DogRegistration.objects.filter(dog=dog).select_related("registry").order_by("pk")
    ]
    return titles, registrations


def public_pedigree_cells(dog, generations):
    """
    Grid cells for the pedigree chart with only what is safe to render.

    Every ancestor's NAME is shown; only public dogs get a `pk`/`slug` (and therefore a link).
    A non-public ancestor is reduced to its name: no id, no photo, nothing else.
    """
    root = build_pedigree(dog, generations, with_media=False)
    cells = []
    for c in flatten_for_grid(root, generations):
        item = {"generation": c.generation, "row_start": c.row_start, "row_span": c.row_span,
                "name": "", "pk": None, "slug": None, "is_self": c.generation == 0}
        if c.dog is not None:
            item["name"] = c.dog.name
            if c.generation > 0 and c.dog.is_public:
                item["pk"] = c.dog.pk
                item["slug"] = c.dog.slug
        cells.append(item)
    return cells


def build_public_profile(dog, generations=3):
    """Whitelisted, ready-to-render data for the public dog page."""
    generations = max(1, min(int(generations), 4))
    titles, registrations = _recognition(dog)
    health = _health(dog)
    breeding = breeding_summary(dog)
    offspring = list(public_offspring(dog))
    return {
        "appearance": _appearance(dog),
        "temperament": _temperament(dog),
        "health": health,
        "has_health": any(health.values()),
        "breeding": breeding,
        "offspring": offspring,
        "titles": titles,
        "registrations": registrations,
        "pedigree_cells": public_pedigree_cells(dog, generations),
        "pedigree_generations": generations,
        "pedigree_rows": 2 ** generations,
        "pedigree_columns": generations + 1,
        # columns are at least 8rem wide with 0.5rem gaps; the chart scrolls sideways inside its own box
        "pedigree_min_rem": (generations + 1) * 8 + generations * 0.5,
    }
