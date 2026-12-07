"""
El ritmo de la revisión automática de las inscripciones.

Celery Beat necesita saber cada cuánto despertar. Ese número no está en
el código sino en el modelo: el campo `intervalo_actualizacion` de la
edición del refugio. Así el staff ajusta la frecuencia desde el admin, sin
tocar código ni reiniciar nada.

Este módulo se importa desde `settings.py`, antes de que Django haya
cargado las apps. Por eso los modelos se importan **dentro** de la
función: importarlos arriba exigiría que la app estuviera lista, y en el
momento de leer la configuración no lo está.

Además, la función nunca debe romper el arranque de Celery: si la base no
está disponible, se devuelve el intervalo por defecto y se sigue. Una base
caída no puede impedir que el worker levante.
"""

from datetime import datetime, timedelta, timezone as dt_timezone

from celery.schedules import BaseSchedule, schedstate

# Si no se puede leer el intervalo, se usa este. Es lo bastante corto para
# no perder mucho tiempo esperando y lo bastante largo para no martillear
# la hoja de Google Sheets.
INTERVALO_POR_DEFECTO = 60

# Nadie revisa más seguido que esto. La hoja de Google Sheets es un
# servicio externo: bajarla cada segundo no sirve de nada y carga el
# servicio por nada.
INTERVALO_MINIMO = 10

# Cuando el refugio no está en vivo no hay nada que preguntar: la tarea
# se sale sin hacer nada. Pero el ritmo sigue siendo corto, porque así
# el beat no duerme cinco minutos con la decisión tomada: si el staff
# enciende la publicación en tiempo real, la revisión automática empieza
# a trabajar en el disparo siguiente (dentro de un minuto, no de cinco).
INTERVALO_SIN_OPERAR = 60


def proxima_revision():
    """
    Cuántos segundos deben pasar hasta la próxima revisión automática.

    El intervalo sale del refugio activo: el que el staff configuró. Si no
    hay refugio, o la base no contesta, se devuelve el intervalo por
    defecto en vez de fallar, porque esta función se corre en cada disparo
    del beat y una excepción ahí dejaría el worker sin ritmo.
    """
    try:
        from .models import Refugio

        refugio = (Refugio.objects.filter(activo=True)
                   .order_by('-anio').first())
    except Exception:  # noqa: BLE001
        # La base puede no estar lista todavía, o puede estar caída. El
        # beat no puede dejar de funcionar por eso.
        return INTERVALO_POR_DEFECTO

    if refugio is None:
        return INTERVALO_POR_DEFECTO

    # Fuera de la noche del evento no hay inscripciones nuevas que
    # buscar: se pregunta de vez en cuando, no cada minuto. La bandera
    # es la publicación en tiempo real: es lo que el staff enciende
    # cuando empieza la noche del refugio.
    if not refugio.en_vivo:
        return INTERVALO_SIN_OPERAR

    intervalo = refugio.intervalo_actualizacion or 0

    # Intervalo 0 significa "revisión automática desactivada". No se
    # puede apagar del todo el disparo (Celery Beat no sabe pausar una
    # tarea), así que se deja el intervalo por defecto y es la tarea la
    # que se sale sin hacer nada.
    if intervalo <= 0:
        return INTERVALO_POR_DEFECTO

    return max(intervalo, INTERVALO_MINIMO)


class RitmoRefugio(BaseSchedule):
    """
    El ritmo de la revisión, leído del modelo en cada disparo.

    Celery Beat solo entiende objetos de calendario; una función pelada
    no sirve. Esta clase es la que traduce "el refugio dice que cada 60
    segundos" a algo que el beat sabe usar.

    El intervalo se lee en cada chequeo, así que cambiarlo en el admin
    surte efecto en el siguiente disparo, sin reiniciar el beat.
    """

    def remaining_estimate(self, last_run_at):
        """
        Cuántos segundos faltan para la próxima revisión.

        Se calcula desde la última ejecución: la revisión toca cuando ya
        pasó el intervalo que dice el modelo. El intervalo se lee en cada
        chequeo, así que cambiarlo en el admin surte efecto enseguida.
        """
        intervalo = proxima_revision()
        ahora = self.now()
        if last_run_at.tzinfo is None:
            last_run_at = last_run_at.replace(tzinfo=dt_timezone.utc)
        return (last_run_at + timedelta(seconds=intervalo) - ahora).total_seconds()

    def is_due(self, last_run_at):
        """
        Le dice al beat si toca revisar y cuándo volver a preguntarlo.

        Devuelve el estado que Celery espera: si toca, y en cuántos
        segundos conviene volver a mirar.
        """
        restante = self.remaining_estimate(last_run_at)
        if restante <= 0:
            return schedstate(is_due=True, next=self.seconds)
        return schedstate(is_due=False, next=restante)

    @property
    def seconds(self):
        """El intervalo, como número (Celery lo usa para los esperos)."""
        return proxima_revision()

    def now(self):
        """
        La hora actual.

        El beat guarda las entradas en un archivo y las vuelve a leer al
        arrancar: al leerlas, el schedule queda sin la app de Celery
        asociada. Por eso la hora se pide a la app si la hay, y si no, al
        reloj del sistema.
        """
        if getattr(self, 'app', None) is not None:
            return self.app.now()
        return datetime.now(dt_timezone.utc)

    def __repr__(self):
        return f"<ritmo del refugio: {proxima_revision()} s>"

    def __reduce__(self):
        # El archivo del beat guarda las entradas en disco: la app de
        # Celery no se puede serializar, así que solo se guarda la clase.
        return (self.__class__, ())
