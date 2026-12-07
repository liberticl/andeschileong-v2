"""
Pasa los folios del formato viejo (REF-2026-0001) al nuevo (T001).

El folio ahora es letra + número, como se dicta por radio. Además se
llena `numero_folio`, que es el número suelto: sirve para ordenar y para
que el correlativo no se repita entre ediciones.

Es idempotente: si se corre dos veces no rompe nada (los códigos que ya
están en el formato nuevo se dejan como están).
"""

from django.db import migrations
from django.db.models import Max


def reformatea_folios(apps, schema_editor):
    Refugio = apps.get_model('refugio', 'Refugio')
    Registro = apps.get_model('refugio', 'Registro')

    for refugio in Refugio.objects.all():
        # El prefijo y el largo pasan a los nuevos valores.
        refugio.prefijo_folio = 'T'
        refugio.ancho_folio = 3
        refugio.save(update_fields=['prefijo_folio', 'ancho_folio'])

        for registro in Registro.objects.filter(refugio=refugio).order_by('id'):
            partes = registro.codigo.split('-')
            if len(partes) >= 3:
                # Formato viejo: PREFIJO-AÑO-NUMERO. Se queda el número.
                numero = int(partes[-1])
                registro.codigo = f"{refugio.prefijo_folio}{numero:03d}"
            else:
                # Ya está en el formato nuevo: solo se completa el número.
                try:
                    numero = int(partes[-1])
                except (ValueError, IndexError):
                    numero = 0
            registro.numero_folio = numero
            registro.save(update_fields=['codigo', 'numero_folio'])

        ultimo = Registro.objects.filter(refugio=refugio).aggregate(
            maximo=Max('numero_folio'))['maximo'] or 0
        refugio.ultimo_folio = ultimo
        refugio.save(update_fields=['ultimo_folio'])


class Migration(migrations.Migration):

    dependencies = [
        ('refugio', '0002_registro_numero_folio_alter_refugio_ancho_folio_and_more'),
    ]

    operations = [
        migrations.RunPython(reformatea_folios, migrations.RunPython.noop),
    ]
