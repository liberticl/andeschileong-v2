"""
Saca el casillero y deja el folio para el momento del ingreso.

- Se borra el campo `casillero`: nunca se usó en el recinto.
- `Registro.codigo` pasa a admitir NULL: el folio se asigna cuando la
  persona cruza la puerta, así que un inscrito que todavía no llegó no
  tiene folio.
- Los folios que la importación había asignado de antemano se borran: se
  entregan en la puerta, no antes.
"""

from django.db import migrations, models


def limpia_folios(apps, schema_editor):
    Registro = apps.get_model('refugio', 'Registro')

    # Los que nunca cruzaron la puerta no tienen folio.
    sin_ingreso = Registro.objects.filter(hora_ingreso__isnull=True)
    for registro in sin_ingreso:
        registro.codigo = None
        registro.numero_folio = 0
        registro.save(update_fields=['codigo', 'numero_folio'])

    # Y los que sí entraron los conservan: su folio ya fue entregado.
    con_ingreso = Registro.objects.filter(hora_ingreso__isnull=False)
    for registro in con_ingreso:
        if not registro.codigo:
            registro.codigo = None
            registro.save(update_fields=['codigo'])


class Migration(migrations.Migration):

    dependencies = [
        ('refugio', '0003_reformatea_folios'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='registro',
            name='casillero',
        ),
        migrations.AlterField(
            model_name='registro',
            name='codigo',
            field=models.CharField(
                blank=True, help_text="Código con que se identifica a la "
                                      "persona dentro del refugio. Ej: 'T001'. "
                                      "Se asigna al ingresar, no antes.",
                max_length=32, null=True, unique=True, verbose_name='Folio'),
        ),
        migrations.RunPython(limpia_folios, migrations.RunPython.noop),
    ]
