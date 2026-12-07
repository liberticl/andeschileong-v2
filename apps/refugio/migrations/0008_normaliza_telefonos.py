"""
Vuelve a normalizar los teléfonos que ya estaban guardados.

El normalizador sumaba el "56" dos veces en los móviles chilenos completos
("56973353660" se guardaba como "+5656973353660"). Un solo dígito de más,
en 225 fichas.

Se vuelve a pasar el normalizador sobre lo que hay. Es idempotente: un
teléfono ya normalizado no cambia.
"""

from django.db import migrations


def normaliza_telefonos(apps, schema_editor):
    from apps.refugio.validators import (es_telefono_dudoso,
                                         normalizar_telefono)

    Asistente = apps.get_model('refugio', 'Asistente')

    for asistente in Asistente.objects.exclude(phone=''):
        crudo = asistente.phone
        if not crudo:
            continue

        nuevo = normalizar_telefono(crudo)
        if nuevo == crudo:
            continue

        asistente.phone = nuevo
        asistente.telefono_dudoso = es_telefono_dudoso(crudo)
        asistente.save(update_fields=['phone', 'telefono_dudoso'])


class Migration(migrations.Migration):

    dependencies = [
        ('refugio', '0007_refugio_rut_repetidos_refugio_rut_sin_leger'),
    ]

    operations = [
        migrations.RunPython(normaliza_telefonos, migrations.RunPython.noop),
    ]
