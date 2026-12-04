"""
Revisión periódica de las inscripciones.

Durante la noche del refugio, el formulario de inscripción sigue
recibiendo gente. Alguien tiene que enterarse sin estar refrescando la
pantalla a mano.

La idea es simple: se baja el CSV, se cuentan las filas y se compara con
cuántas se habían importado. Si no hay nada nuevo, no se importa nada.
Si hay, se importa (que es idempotente por RUT).

Esto solo tiene sentido mientras el refugio está en vivo: por eso la
revisión se activa únicamente cuando `Refugio.en_vivo` es verdadero.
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

    Devuelve un `ResultadoRevision`. Si hay filas nuevas, las importa.
    """
    resultado = ResultadoRevision()
    resultado.refugio = refugio

    fuente = (refugio.fuente_inscripciones or '').strip()
    if not fuente:
        resultado.error = ('No hay una fuente de inscripciones configurada '
                           'para este refugio.')
        return resultado

    try:
        filas = leer_csv(fuente)
    except Exception as exc:  # noqa: BLE001
        resultado.error = f"No se pudo leer el formulario: {exc}"
        return resultado

    resultado.filas_en_la_hoja = len(filas)
    ya_importadas = refugio.inscripciones_importadas or 0

    if len(filas) <= ya_importadas:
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

    try:
        importacion = importar_inscripciones(fuente, refugio=refugio)
    except Exception as exc:  # noqa: BLE001
        resultado.error = f"No se pudo importar: {exc}"
        return resultado

    resultado.resultado = importacion
    resultado.importado = True
    resultado.fichas_en_base = importacion.fichas_en_base
    resultado.omitidas = importacion.ruts_dudosos
    resultado.repetidos = importacion.ruts_duplicados
    # Cuantas personas se inscritron de verdad: las filas que no estaban
    # en la hoja la ultima vez. Los que ya estaban y solo se actualizaron
    # no cuentan como nuevos.
    resultado.nuevas = max(0, len(filas) - ya_importadas)

    # Cuantas filas tiene la hoja, para la proxima revision. Se cuentan
    # las filas del formulario, no los registros: hay filas que no se
    # importan (RUT ilegible) y personas que se inscribieron dos veces.
    refugio.inscripciones_importadas = resultado.filas_en_la_hoja
    refugio.save(update_fields=['inscripciones_importadas'])

    return resultado


def registrar_fuente(refugio, fuente, total_filas):
    """Deja anotada la fuente y cuantas filas se importaron."""
    refugio.fuente_inscripciones = fuente
    refugio.inscripciones_importadas = total_filas
    refugio.save(update_fields=['fuente_inscripciones',
                                'inscripciones_importadas'])
