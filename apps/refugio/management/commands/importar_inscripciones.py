"""
Importa las inscripciones del Refugio Ciclista.

    python manage.py importar_inscripciones <url|archivo.csv>
        [--refugio ID] [--anio N] [--dry-run] [--todo]

La fuente puede ser el link de la hoja de Google Sheets o un CSV local. El
comando es idempotente: los asistentes se emparejan por RUT, así que
volver a correrlo actualiza en vez de duplicar.

Conviene importar las ediciones en orden cronológico (2023, 2024, 2025,
2026). El correo de cada persona se actualiza con la edición más reciente,
no con el último archivo importado, así que el orden no altera el
resultado.

`--todo` reprocesa la hoja entera: se vuelve a leer todas las filas y se
actualizan las fichas que ya existen. Sin esa opción, la importación
parte de la fila siguiente a la última revisada y no toca lo que ya está
cargado (que es lo que hace la revisión automática).
"""

from django.core.management.base import BaseCommand, CommandError

from apps.refugio.import_service import (importar_inscripciones,
                                         obtener_refugio)


class Command(BaseCommand):
    help = ('Importa las inscripciones del Refugio Ciclista desde un CSV de '
            'Google Sheets o desde un archivo local.')

    def add_arguments(self, parser):
        parser.add_argument(
            'fuente',
            help='Link de la hoja de Google Sheets o ruta a un archivo CSV.')
        parser.add_argument(
            '--refugio', type=int, default=None,
            help='Id del refugio destino. Sin esto se usa el refugio activo '
                 'más reciente.')
        parser.add_argument(
            '--anio', type=int, default=None,
            help='Año del refugio destino. Se crea si no existe.')
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Cuenta qué haría la importación sin escribir nada.')
        parser.add_argument(
            '--todo', action='store_true',
            help='Reprocesa la hoja entera, incluidas las filas ya '
                 'revisadas (y actualiza las fichas que ya existen).')

    def handle(self, *args, **options):
        fuente = options['fuente']
        try:
            refugio = obtener_refugio(
                refugio_id=options['refugio'], anio=options['anio'])
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"No se pudo resolver el refugio: {exc}")

        # Sin `--todo` solo se procesan las filas que faltan: las que ya
        # se revisaron no se vuelven a escribir.
        solo_nuevas = not options['todo']

        try:
            resultado = importar_inscripciones(
                fuente, refugio=refugio, dry_run=options['dry_run'],
                solo_nuevas=solo_nuevas)
        except FileNotFoundError:
            raise CommandError(f"No se encontró el archivo: {fuente}")
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"No se pudo leer el archivo: {exc}")

        prefijo = ' (simulación)' if options['dry_run'] else ''
        self.stdout.write(self.style.SUCCESS(
            f"Importación a {resultado.refugio.nombre}{prefijo}"))
        self.stdout.write(resultado.resumen())

        if resultado.ruts_duplicados:
            self.stdout.write(self.style.WARNING(
                "\nRevisa los RUT repetidos: pueden ser la misma persona "
                "inscrita dos veces."))
        if resultado.telefonos_dudosos:
            self.stdout.write(self.style.WARNING(
                "\nRevisa los teléfonos dudosos: se importaron tal cual, "
                "pero no se pudieron normalizar con confianza."))
        if resultado.ruts_dudosos:
            self.stdout.write(self.style.WARNING(
                "\nHay RUT que no se pudieron leer: esas filas se omitieron."))
