"""
Búsqueda de personas en el refugio.

La búsqueda tiene que ser tolerante con el RUT, porque en la puerta del
recinto la persona teclea lo que tiene a mano y el RUT se escribe de
muchas formas:

    17095128-K      (el que está guardado)
    17095128K
    17.095.128-k
    17095128        (sin verificador)
    17095128K 9     (con el verificador como número aparte)

El caso que más aparece es el último con el orden invertido: el
formulario pedía el número sin el "9" inicial del móvil, y la gente lo
escribe como un bloque de dígitos. Por eso, además de buscar el texto
tal cual, se normaliza la búsqueda y se busca por el cuerpo del RUT,
ignorando el verificador.

Un detalle: el cuerpo no se completa con ceros a la izquierda. El RUT
chileno tiene 8 dígitos, pero los más antiguos tienen 7, y un "0" de
more padding no corresponde a ningún RUT guardado.
"""

import re

from django.db.models import Q

from .import_service import normalizar_rut
from .models import Asistente


def filtro_rut(texto, prefijo=''):
    """
    Devuelve un `Q` que busca por RUT en cualquiera de sus formas.

    Aparte del texto tal cual (para las búsquedas parciales), se prueba
    el RUT normalizado y el cuerpo del RUT sin el verificador: así, quien
    teclea "186043758" encuentra a quien tiene "18604375-8", y también
    quien teclea el verificador equivocado.

    `prefijo` sirve para cuando el RUT no está en el modelo que se está
    filtrando sino en uno relacionado: 'asistente__' para buscar por el RUT
    de la persona desde un registro.
    """
    filtro = Q(**{f'{prefijo}rut__icontains': texto})

    normalizado = normalizar_rut(texto)
    if normalizado:
        cuerpo = normalizado.split('-')[0]
        filtro |= Q(**{f'{prefijo}rut__iexact': normalizado})
        # Sin ceros a la izquierda: los RUT de 7 dígitos no tienen ese 0.
        cuerpo = cuerpo.lstrip('0') or cuerpo
        filtro |= Q(**{f'{prefijo}rut__startswith': cuerpo})

    return filtro


def filtro_folio(texto, prefijo='registros__'):
    """
    Busca por folio.

    El folio se guarda como "T001": con guion, sin guion o con espacios. Se
    comparan los dígitos, que es lo que no cambia, así que "T001",
    "T-001" y "t001" encuentran lo mismo.

    El folio vive en el registro, no en la persona: por eso el prefijo
    por defecto es "registros__". Cuando se busca sobre el propio
    registro, se pasa "".
    """
    digitos = re.sub(r'\D', '', str(texto))
    if not digitos:
        return Q(**{f'{prefijo}codigo__icontains': texto})
    return Q(**{f'{prefijo}codigo__contains': digitos})


def buscar_asistente(texto, extra=None):
    """
    Busca una persona por folio, RUT o correo.

    **No se busca por nombre.** En la puerta del refugio se busca con lo
    que la persona trae a la mano (el folio que se le entregó, su RUT o su
    correo), no por el nombre: el nombre se escribe de varias formas
    ("Johanna lissette Diaz Gonzalez" y "Johanna lissette Diaz gonzalez"
    son la misma persona) y la búsqueda por nombre da resultados que no
    son.

    `extra` permite agregar más condiciones (por ejemplo, un refugio).
    """
    texto = (texto or '').strip()
    if not texto:
        return None

    filtro = (filtro_folio(texto)
              | filtro_rut(texto)
              | Q(email__icontains=texto))
    if extra is not None:
        filtro &= extra

    return (Asistente.objects.filter(filtro)
            .select_related('ultima_edicion')
            .first())
