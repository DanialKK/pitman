from django.db import migrations


def links_to_media(apps, schema_editor):
    """لینک‌های قدیمی عکس «معرفی ما» و لوگو را به رسانهٔ کتابخانه تبدیل می‌کند تا چیزی از دست نرود."""
    KennelSettings = apps.get_model("core", "KennelSettings")
    Media = apps.get_model("blog", "Media")
    for ks in KennelSettings.objects.all():
        changed = []
        for url_field, fk_field, title in (
            ("about_image_url", "about_image", "عکس زمینهٔ معرفی ما"),
            ("logo_url", "logo_image", "لوگو"),
        ):
            url = (getattr(ks, url_field) or "").strip()
            if url and not getattr(ks, f"{fk_field}_id"):
                media = Media.objects.create(external_url=url, kind="image", title=title)
                setattr(ks, fk_field, media)
                changed.append(fk_field)
        if changed:
            ks.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0014_kennel_about_logo_media"),
    ]

    operations = [
        migrations.RunPython(links_to_media, migrations.RunPython.noop),
    ]
