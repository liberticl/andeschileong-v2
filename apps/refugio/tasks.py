"""
Tarea periódica que revisa la hoja de inscripciones del refugio.

La revisión del formulario era del navegador: cada pantalla abierta tenía
su propio temporizador bajando el CSV de Google Sheets. Eso significaba
que la hoja se bajaba una vez por cada volunteer con la pantalla abierta,
y que nadie podía decir cuándo se había revisado por última vez.

Ahora la baja la hoja el servidor, con una sola tarea para todo el refugio.
Cada ejecución deja una fila en la bitácora (`Actualizacion`), así que
queda registrado qué se revisó, cuándo y si salió bien.

La tarea es deliberadamente perezosa: si no hay nada que hacer, no hace
nada. Preguntar por inscripciones nuevas cuando el refugio no se está
operando es descargar la hoja al pedo.
"""

import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name='refugio.actualizar_inscripciones')
def actualizar_inscripciones_task(refugio_id=None):
    """
    Revisa las inscripciones del refugio y anota el resultado.

    Se salta en tres casos, y en ninguno se baja la hoja:

    1. No hay refugio configurado (o el que se pidió no existe).
    2. El refugio no está en vivo: la publicación en tiempo real está
       apagada, así que no se está operando ahora y no hay nadie más
       que pueda haberse inscrito en la hoja.
    3. La revisión automática está desactivada (`intervalo_actualizacion`
       en 0) o la última revisión fue hace muy poco.

    El tercer caso es la protección contra descargas repetidas: aunque la
    tarea se dispare por otro motivo (un deploy, un reinicio del worker),
    la hoja no se baja dos veces seguidas.

    Devuelve un diccionario con el resultado, para poder revisarlo desde
    la consola de Celery sin mirar la base.
    """
    refugio = _resolver_refugio(refugio_id)
    if refugio is None:
        return {
            'ok': False,
            'motivo': 'No hay ningún refugio configurado.',
            'accion': 'nada',
        }

    if not refugio.en_vivo:
        return {
            'ok': True,
            'motivo': ('El refugio no está en vivo: no tiene sentido '
                       'preguntar por inscripciones nuevas.'),
            'accion': 'nada',
        }

    if not refugio.tiene_url_inscripciones:
        return {
            'ok': False,
            'motivo': 'El refugio no tiene URL de inscripciones.',
            'accion': 'nada',
        }

    if refugio.intervalo_actualizacion <= 0:
        return {
            'ok': True,
            'motivo': 'La revisión automática está desactivada.',
            'accion': 'nada',
        }

    # La protección contra bajar la hoja dos veces seguidas.
    if not _tocaba_ya(refugio):
        return {
            'ok': True,
            'motivo': 'Todavía no tocaba: la última revisión fue hace poco.',
            'accion': 'nada',
        }

    resultado = refugio.actualizar(gatillo='periodico')
    log = getattr(resultado, 'log', None)

    resumen = {
        'ok': not resultado.error,
        'nuevas': resultado.nuevas,
        'filas': resultado.filas_en_la_hoja,
        'mensaje': resultado.resumen_corto(),
        'error': resultado.error,
        'log_id': log.pk if log else None,
        'duracion_ms': log.duracion_ms if log else 0,
        'accion': 'revisado',
    }

    if resultado.error:
        logger.warning(
            'Revisión de inscripciones fallida (refugio %s): %s',
            refugio.pk, resultado.error)
    else:
        logger.info(
            'Revisión de inscripciones (refugio %s): %s',
            refugio.pk, resumen['mensaje'])

    return resumen


def _resolver_refugio(refugio_id):
    """
    El refugio que hay que revisar.

    Si viene el id, es ese (aunque no esté activo: puede que alguien esté
    probando una edición vieja a mano). Si no, es el activo más reciente.
    """
    from .models import Refugio

    if refugio_id:
        return Refugio.objects.filter(pk=refugio_id).first()

    return (Refugio.objects.filter(activo=True)
            .order_by('-anio').first())


def _tocaba_ya(refugio):
    """
    True si ya pasó el intervalo desde la última revisión.

    Se mira la última revisión, no la última importación: una revisión que
    falló también cuenta, porque igual así no se bajó la hoja.
    """
    ultima = refugio.ultima_actualizacion_en
    if ultima is None:
        return True

    transcurrido = (timezone.now() - ultima).total_seconds()
    return transcurrido >= refugio.intervalo_actualizacion
