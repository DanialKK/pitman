from django.contrib import admin

from . import models as m


class LookupAdmin(admin.ModelAdmin):
    list_display = ("name", "name_en", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "name_en")


for model in (m.Variety, m.Bloodline, m.CoatColor, m.Registry, m.HealthTestType, m.PersonalityTag, m.Interest):
    admin.site.register(model, LookupAdmin)


class RegistrationInline(admin.TabularInline):
    model = m.DogRegistration
    extra = 0


class MediaInline(admin.TabularInline):
    model = m.DogMedia
    extra = 0


@admin.register(m.Dog)
class DogAdmin(admin.ModelAdmin):
    list_display = ("name", "call_name", "sex", "variety", "status", "birth_date")
    list_filter = ("sex", "status", "variety")
    search_fields = ("name", "call_name", "microchip")
    autocomplete_fields = ("sire", "dam")
    inlines = [RegistrationInline, MediaInline]


@admin.register(m.Litter)
class LitterAdmin(admin.ModelAdmin):
    list_display = ("code", "sire", "dam", "birth_date")


admin.site.register([m.HealthRecord, m.MedicalEvent, m.WeightLog, m.DogTitle, m.TemperamentProfile, m.TemperamentTest])
