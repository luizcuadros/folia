"""Crea el esquema `sgd` a partir del SQL versionado en db/esquema.

El SQL es la fuente de verdad: reglas del AGN como CHECK, triggers de
inmutabilidad, validador, auditoría encadenada y RLS. Los modelos de Django
son no gestionados (managed = False) y solo lo leen y escriben.
"""
from django.conf import settings
from django.db import migrations


def _sql():
    return settings.FOLIA_ESQUEMA_SQL.read_text(encoding="utf-8") + "\nRESET search_path;\n"


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.RunSQL(sql=_sql(), reverse_sql="DROP SCHEMA IF EXISTS sgd CASCADE;"),
    ]
