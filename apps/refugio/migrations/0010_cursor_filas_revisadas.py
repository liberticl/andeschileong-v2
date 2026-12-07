"""El cursor de filas revisadas y el intervalo atado a la publicación en vivo.

El campo `inscripciones_importadas` pasa a llamarse `filas_revisadas`: lo
que cuenta no es cuántas personas se importaron, sino hasta qué fila de la
hoja se llegó. Con ese cursor, la revisión parte de la fila siguiente y
las fichas que ya existen no se vuelven a escribir.

El intervalo de actualización se ata a la publicación en tiempo real: la
revisión automática solo corre con esa bandera encendida.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('refugio', '0009_url_inscripciones_intervalo_y_bitacora'),
    ]

    operations = [
        # El rename conserva el dato: el cursor arranca donde quedó (las
        # 298 filas de la hoja de 2026 ya revisadas).
        migrations.RenameField(
            model_name='refugio',
            old_name='inscripciones_importadas',
            new_name='filas_revisadas',
        ),
        migrations.AlterField(
            model_name='refugio',
            name='filas_revisadas',
            field=models.PositiveIntegerField(default=0, help_text='Cuántas filas de la hoja se han revisado ya. La revisión parte de la fila siguiente, así que las fichas que ya existen no se vuelven a tocar.', verbose_name='Filas revisadas de la hoja'),
        ),
        migrations.AlterField(
            model_name='refugio',
            name='intervalo_actualizacion',
            field=models.PositiveIntegerField(default=60, help_text='Cada cuántos segundos la tarea automática revisa la hoja de inscripciones. Solo se usa con la publicación en tiempo real activada. 0 desactiva la revisión automática.', verbose_name='Intervalo de actualización (segundos)'),
        ),
    ]
