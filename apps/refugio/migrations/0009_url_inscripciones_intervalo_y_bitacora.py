"""La URL de las inscripciones, el intervalo de revisión y la bitácora.

El campo `fuente_inscripciones` pasa a llamarse `url_inscripciones`: lo que
guardaba era siempre el link de la hoja de Google Sheets (o la ruta a un
CSV), y el nombre viejo era más ambiguo que el nuevo.

Se renombra en vez de borrar y crear: la URL de la edición 2026 ya está
en la base y no se puede perder (es la hoja con las 298 inscripciones).
"""

from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('refugio', '0008_normaliza_telefonos'),
    ]

    operations = [
        # El rename conserva los datos: la URL que ya estaba anotada en la
        # edición vigente sigue ahí.
        migrations.RenameField(
            model_name='refugio',
            old_name='fuente_inscripciones',
            new_name='url_inscripciones',
        ),
        migrations.AlterField(
            model_name='refugio',
            name='url_inscripciones',
            field=models.CharField(blank=True, default='', help_text='URL de la hoja de Google Sheets con las inscripciones (o ruta a un CSV). De aquí se lee el listado cada vez que se actualiza.', max_length=500, verbose_name='URL de las inscripciones'),
        ),
        migrations.AddField(
            model_name='refugio',
            name='intervalo_actualizacion',
            field=models.PositiveIntegerField(default=60, help_text='Cada cuántos segundos la tarea automática revisa la hoja de inscripciones. 0 desactiva la revisión automática.', verbose_name='Intervalo de actualización (segundos)'),
        ),
        migrations.AddField(
            model_name='refugio',
            name='ultima_actualizacion_en',
            field=models.DateTimeField(blank=True, help_text='Cuándo se revisó la hoja por última vez, sin importar si salió bien o mal.', null=True, verbose_name='Última revisión de inscripciones'),
        ),
        migrations.AddField(
            model_name='refugio',
            name='ultima_actualizacion_ok',
            field=models.BooleanField(default=True, help_text='Si la última revisión pudo leer la hoja. Sirve para avisar de que algo se está rompiendo.', verbose_name='La última revisión salió bien'),
        ),
        migrations.CreateModel(
            name='Actualizacion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('gatillo', models.CharField(choices=[('periodico', 'Periódica (tarea automática)'), ('manual', 'Manual (botón)')], default='manual', help_text='Qué pidió la revisión: la tarea automática o el botón.', max_length=10, verbose_name='Gatillo')),
                ('horario', models.DateTimeField(db_index=True, default=django.utils.timezone.now, help_text='Cuándo se ejecutó la revisión.', verbose_name='Horario')),
                ('exito', models.BooleanField(default=False, help_text='Si la revisión pudo leer la hoja sin errores.', verbose_name='Salió bien')),
                ('mensaje', models.TextField(blank=True, default='', help_text='El resumen legible de lo que pasó.', verbose_name='Mensaje')),
                ('error', models.TextField(blank=True, default='', help_text='El texto del error, si lo hubo.', verbose_name='Error')),
                ('filas', models.PositiveIntegerField(default=0, help_text='Cuántas filas tenía la hoja.', verbose_name='Filas')),
                ('nuevas', models.PositiveIntegerField(default=0, help_text='Cuántas personas nuevas se importaron.', verbose_name='Nuevas')),
                ('duracion_ms', models.PositiveIntegerField(default=0, help_text='Cuánto tarda la revisión, en milisegundos.', verbose_name='Duración (ms)')),
                ('url', models.CharField(blank=True, default='', help_text='La URL que se usó en esta revisión.', max_length=500, verbose_name='URL')),
                ('refugio', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='actualizaciones', to='refugio.refugio', verbose_name='Refugio')),
            ],
            options={
                'verbose_name': 'Actualización',
                'verbose_name_plural': 'Actualizaciones',
                'ordering': ['-horario'],
            },
        ),
    ]
