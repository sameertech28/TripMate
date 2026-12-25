"""Seed default TripMate travel interests idempotently via versioned migration."""

from django.db import migrations


DEFAULT_INTERESTS = [
    ("Trekking", "trekking"),
    ("Culture", "culture"),
    ("Food", "food"),
    ("Photography", "photography"),
    ("Temples", "temples"),
    ("Cycling", "cycling"),
    ("Wildlife", "wildlife"),
    ("Rafting", "rafting"),
    ("History", "history"),
]


def seed_interests(apps, schema_editor) -> None:
    Interest = apps.get_model("profiles", "Interest")
    for name, slug in DEFAULT_INTERESTS:
        Interest.objects.get_or_create(slug=slug, defaults={"name": name})


def remove_seeded_interests(apps, schema_editor) -> None:
    Interest = apps.get_model("profiles", "Interest")
    slugs = []
    for _, slug in DEFAULT_INTERESTS:
        slugs.append(slug)
    Interest.objects.filter(slug__in=slugs).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("profiles", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_interests, reverse_code=remove_seeded_interests),
    ]
