"""
Revisión periódica de las inscripciones.

Durante la noche del refugio, el formulario de inscripción sigue
recibiendo gente. Alguien tiene que enterarse sin estar refrescando la
pantalla a mano.

La idea es simple: se baja el CSV, se cuentan las filas y se compara con
cuántas se habían revisado. Si no hay nada nuevo, no se importa nada.
Si hay, se importa (que es idempotente por RUT).

La revisión parte de la fila siguiente a la última revisada: lo que ya
está cargado no se vuelve a escribir.

Esto solo tiene sentido mientras el refugio está en vivo (la publicación
en tiempo real encendida): por eso la revisión se activa únicamente
cuando `Refugio.en_vivo` es verdadero.
"""

from .import_service import importar_inscripciones, leer_csv


class ResultadoRevision:
    """Qué pasó en una revisión de las inscripciones."""

    def __init__(self):
        self.refugio = None
        self.filas_en_la_hoja = 0
        self.nuevas = 0
        self.importado = False
        self.error = ''
        self.resultado = None
        # La fila de la bitácora en la que quedó anotada esta revisión.
        # La pone `Refugio.actualizar`, que es quien escribe el log.
        self.log = None
        # El desglose, para que las cuentas cierren y se entienda de
        # donde sale la diferencia entre el archivo y la base.
        self.fichas_en_base = 0
        self.omitidas = []
        self.repetidos = []

    @property
    def hay_nuevas(self):
        return self.nuevas > 0

    def resumen_corto(self):
        if self.error:
            return self.error
        if self.hay_nuevas:
            if self.nuevas == 1:
                return "1 persona nueva inscrita."
            return f"{self.nuevas} personas nuevas inscritas."
        return "Sin inscripciones nuevas."

    def desglose(self):
        """
        Las cuentas, para que el archivo y la base cuadren.

        De las filas del archivo se resta lo que no se pudo importar (RUT
        ilegible) y lo que era la misma persona repetida. Lo que queda son
        las fichas del archivo; y a eso hay que sumarle las fichas que
        vinieron de la recepcion (las que llegaron sin inscripción).
        """
        # Cuantas personas del archivo: las filas menos las que no se
        # pudieron importar, menos las que eran la misma persona repetida.
        del_archivo = (self.filas_en_la_hoja
                       - len(self.omitidas) - len(self.repetidos))
        # Las que hay de mas son las que llegaron directo al refugio,
        # sin pasar por el formulario.
        de_la_recepcion = self.fichas_en_base - del_archivo
        return {
            'filas': self.filas_en_la_hoja,
            'fichas_en_base': self.fichas_en_base,
            'del_archivo': max(0, del_archivo),
            'de_la_recepcion': max(0, de_la_recepcion),
            'omitidas': len(self.omitidas),
            'repetidos': len(self.repetidos),
        }


def revisar_inscripciones(refugio):
    """
    Revisa la fuente de inscripciones del refugio.

    Solo procesa las filas que faltan: la hoja se lee completa, pero la
    importación parte de la fila siguiente a la última que ya se había
    revisado (`Refugio.filas_revisadas`). Así lo que ya está cargado no
    se vuelve a escribir: si el volunteer corrigió el teléfono de alguien
    en recepción, la revisión no lo pisa.

    Devuelve un `ResultadoRevision`. Si hay filas nuevas, las importa.
    """
    resultado = ResultadoRevision()
    resultado.refugio = refugio

    fuente = (refugio.url_inscripciones or '').strip()
    if not fuente:
        resultado.error = ('No hay una URL de inscripciones configurada '
                           'para este refugio.')
        return resultado

    try:
        filas = leer_csv(fuente)
    except Exception as exc:  # noqa: BLE001
        resultado.error = f"No se pudo leer el formulario: {exc}"
        return resultado

    resultado.filas_en_la_hoja = len(filas)
    revisadas = refugio.filas_revisadas or 0

    if len(filas) < revisadas:
        # La hoja tiene menos filas que las que ya se habían revisado:
        # alguien borró filas. No se reprocesa nada (reprocesar podría
        # volver a escribir fichas que ya están), pero queda dicho en el
        # registro, porque es una anomalía.
        from .models import Asistente
        resultado.fichas_en_base = Asistente.objects.count()
        resultado.error = (
            f'La hoja tiene {len(filas)} filas y ya se habían revisado '
            f'{revisadas}: no se procesó nada. Si la hoja se reparó, '
            'hay que reimportarla a mano.')
        return resultado

    if len(filas) == revisadas:
        # No hay nada nuevo: no se importa nada. Pero las anomalias de la
        # ultima importacion siguen siendo ciertas, asi que se reportan.
        from .models import Asistente
        resultado.fichas_en_base = Asistente.objects.count()
        resultado.omitidas = [
            (item.get('nombre', ''), item.get('rut', ''))
            for item in (refugio.rut_sin_leger or [])
        ]
        resultado.repetidos = [
            (item.get('rut', ''), [item.get('personas', '')])
            for item in (refugio.rut_repetidos or [])
        ]
        return resultado

    # Las filas nuevas: las que van después de la última revisada.
    nuevas_filas = filas[revisadas:]

    try:
        importacion = importar_inscripciones(
            fuente, refugio=refugio, filas=nuevas_filas, solo_nuevas=True,
            marcar_revisadas=False)
    except Exception as exc:  # noqa: BLE001
        resultado.error = f"No se pudo importar: {exc}"
        return resultado

    resultado.resultado = importacion
    resultado.importado = True
    resultado.fichas_en_base = importacion.fichas_en_base
    resultado.omitidas = importacion.ruts_dudosos
    resultado.repetidos = importacion.ruts_duplicados
    # Cuantas personas se inscritron de verdad: las filas que no estaban
    # en la hoja la ultima vez.
    resultado.nuevas = max(0, len(nuevas_filas))

    # Hasta que fila se llego: es el cursor de la proxima revision.
    refugio.filas_revisadas = resultado.filas_en_la_hoja
    refugio.save(update_fields=['filas_revisadas'])

    return resultado


def registrar_fuente(refugio, fuente, total_filas):
    """Deja anotada la fuente y hasta qué fila se llegó."""
    refugio.url_inscripciones = fuente
    refugio.filas_revisadas = total_filas
    refugio.save(update_fields=['url_inscripciones',
                                'filas_revisadas'])
