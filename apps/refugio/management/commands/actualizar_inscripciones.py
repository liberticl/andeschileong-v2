"""
Revisa la hoja de inscripciones del refugio desde la consola.

Es el mismo trabajo que hacen la tarea periódica y el botón "Revisar
ahora", pero a mano: sirve para probar la URL antes de dejar que corra
solo, y para forzar una revisión cuando el staff necesita el dato ya.

Uso:
    python manage.py actualizar_inscripciones
    python manage.py actualizar_inscripciones --refugio 3
"""

from django.core.management.base import BaseCommand

from apps.refugio.models import Refugio


class Command(BaseCommand):
    help = ('Revisa la hoja de inscripciones del refugio y muestra el '
            'resultado. Es lo mismo que hace la tarea automática, pero '
            'a mano.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--refugio', type=int, default=None,
            help='ID del refugio. Por omisión, el activo más reciente.')

    def handle(self, *args, **options):
        refugio = self._refugio(options.get('refugio'))
        if refugio is None:
            self.stderr.write('No hay ningún refugio configurado.')
            return

        self.stdout.write(f'Revisando las inscripciones de {refugio}...')
        resultado = refugio.actualizar(gatillo='manual')
        log = getattr(resultado, 'log', None)

        if resultado.error:
            self.stderr.write(f'Falló: {resultado.error}')
        else:
            self.stdout.write(resultado.resumen_corto())
            self.stdout.write(
                f'  {resultado.filas_en_la_hoja} filas en la hoja')
            self.stdout.write(f'  {resultado.nuevas} personas nuevas')
            self.stdout.write(
                f'  {log.duracion_texto if log else "?"} de duración')

        desglose = resultado.desglose()
        self.stdout.write(
            '  {del_archivo} personas del formulario'
            '{recepcion} = {fichas} fichas en la base'.format(
                del_archivo=desglose['del_archivo'],
                recepcion=(f' y {desglose["de_la_recepcion"]} que llegaron '
                           f'directo a la recepción'
                           if desglose['de_la_recepcion'] else ''),
                fichas=desglose['fichas_en_base']))

    @staticmethod
    def _refugio(refugio_id):
        if refugio_id:
            return Refugio.objects.filter(pk=refugio_id).first()
        return (Refugio.objects.filter(activo=True)
                .order_by('-anio').first())
