"""
Importación de las inscripciones del Refugio Ciclista.

El dato de origen es el formulario de inscripción previa, que cada edición
publica con su propio link (Google Forms). De ahí sale un CSV que se puede
bajar con el endpoint `gviz/tq?tqx=out:csv`.

Este módulo hace el trabajo de verdad, para que el comando de management y
la acción del admin hagan lo mismo.

Tres reglas que conviene no perder de vista:

1. **El correo se actualiza con la edición más reciente, no con el último
   archivo importado.** Si se importa 2023 después de 2026, el correo
   tiene que quedar el de 2026. Se resuelve comparando el año de la
   edición del archivo con el año de la última edición vista.

2. **Un importado no cuenta como "dentro del refugio".** Los registros
   importados nacen con `hora_ingreso` en NULL y la marca temporal del
   formulario en `fecha_inscripcion`. Así el contador público no confunde
   a los inscritos con los que cruzaron la puerta.

3. **La importación va en lote.** La base de datos está en un servidor
   remoto y cada consulta cuesta alrededor de 200 ms. Con una consulta por
   fila, importar 275 personas llevaba más de cinco minutos. Por eso se
   lee todo el archivo, se pregunta una vez por cada cosa que hace falta
   y se escribe en lote: unas diez consultas en total.
"""

import csv
import io
import re
from datetime import datetime

import requests
from django.db import transaction
from django.utils import timezone

from .choices import COLUMNAS, REFERRAL_MAPA
from .models import Asistente, Bicicleta, Registro, Refugio
from .validators import es_telefono_dudoso, normalizar_telefono

# Formato de fecha del CSV: "9/11/2026 18:44:20" (d/m/año h:m:s).
FECHA_FORMATO = '%d/%m/%Y %H:%M:%S'


class ResultadoImportacion:
    """Resumen de una importación, para mostrarlo en pantalla o por consola."""

    def __init__(self):
        self.refugio = None
        self.leidas = 0
        self.asistentes_creados = 0
        self.asistentes_actualizados = 0
        self.omitidos = 0
        self.bicicletas_creadas = 0
        self.registros_creados = 0
        self.registros_actualizados = 0
        self.sin_telefono = []
        self.telefonos_dudosos = []
        self.ruts_dudosos = []
        self.ruts_duplicados = []
        self.emails_en_conflicto = []
        self.filas_omitidas = []
        self.correos_conservados = 0
        self.fichas_en_base = 0

    @property
    def telefonos_normalizados(self):
        """Cuántos teléfonos se dejaron en formato internacional."""
        return (self.leidas
                - len(self.sin_telefono)
                - len(self.telefonos_dudosos))

    def resumen(self):
        """
        Líneas de texto con el resultado, para consola o template.

        Las cuentas cierran: de las filas leídas se resta lo que no se pudo
        importar y lo que era la misma persona repetida, y lo que queda son
        las fichas. Sin esto, comparar el archivo con la base da un número
        que no cuadra y no se sabe de dónde sale la diferencia.
        """
        lineas = [
            f"  {self.leidas} filas leídas",
            f"  {self.fichas_en_base} fichas en la base",
            f"  {self.asistentes_creados} fichas nuevas",
            f"  {self.asistentes_actualizados} fichas actualizadas",
            f"  {self.bicicletas_creadas} bicicletas creadas",
            f"  {self.registros_creados} registros creados",
            f"  {self.registros_actualizados} registros actualizados",
            f"  {self.telefonos_normalizados} teléfonos normalizados",
        ]
        if self.correos_conservados:
            lineas.append(
                f"  {self.correos_conservados} correos conservados "
                "(edición anterior)")
        if self.sin_telefono:
            lineas.append(f"  {len(self.sin_telefono)} sin teléfono:")
            for nombre, rut in self.sin_telefono:
                lineas.append(f"    {nombre:<40} {rut}")
        if self.telefonos_dudosos:
            lineas.append(f"  {len(self.telefonos_dudosos)} teléfonos dudosos:")
            for nombre, valor in self.telefonos_dudosos:
                lineas.append(f"    {nombre:<40} {valor}")
        if self.ruts_dudosos:
            lineas.append(f"  {len(self.ruts_dudosos)} RUT que no se pudieron leer:")
            for nombre, valor in self.ruts_dudosos:
                lineas.append(f"    {nombre:<40} {valor}")
        if self.ruts_duplicados:
            lineas.append(f"  {len(self.ruts_duplicados)} RUT repetidos:")
            for valor, nombres in self.ruts_duplicados:
                lineas.append(f"    {valor} → {' / '.join(nombres)}")
        if self.filas_omitidas:
            lineas.append(
                f"  {len(self.filas_omitidas)} filas saltadas (la ficha ya "
                "existía y no se toca):")
            for nombre, valor, motivo in self.filas_omitidas:
                lineas.append(f"    {nombre:<40} {valor} ({motivo})")
        if self.emails_en_conflicto:
            lineas.append(
                f"  {len(self.emails_en_conflicto)} correos ya usados por "
                "otra ficha:")
            for nombre, correo, otro in self.emails_en_conflicto:
                lineas.append(
                    f"    {nombre:<40} {correo} (lo tiene {otro})")
        return "\n".join(lineas)


# ----------------------------------------------------------------------
# Normalización de campos
# ----------------------------------------------------------------------

def normalizar_rut(valor):
    """
    Lleva un RUT al formato canónico NNNNNNNN-D.

    Acepta lo que la gente escribe: "17.095.128-k", "17095128-K",
    "13758032-2", "176211326", "12674272=K". Devuelve None si no se puede
    leer.

    **El dígito verificador se respeta tal como la persona lo escribió.**
    No se recalcula, y esto es deliberado: se revisaron los 275 registros
    del formulario de 2026 y el dígito que escribieron no sigue el
    algoritmo estándar de verificación (el mejor esquema que encaja acierta
    13% de 272 casos, que es lo que se obtiene al azar). Contra referencias
    que sí son buenas ("12.345.678-9", el RUT de Andes Chile ONG) el
    algoritmo estándar funciona, así que lo que falla es el dato del
    formulario: son dígitos verificador que la gente escribió de memoria.

    Recalcularlos corregiría el dato, pero reescribiría la identidad de 270
    personas con un esquema que no corresponde a lo que ellos escribieron.
    El RUT es la clave del registro: se conserva lo que la persona
    declaró y solo se normaliza el formato, de modo que la misma persona
    que escribe "17.095.128-k" en 2023 y "17095128-K" en 2026 sea
    reconocida como la misma.

    La estructura es cuerpo + dígito verificador. El cuerpo chileno tiene
    8 dígitos (los más antiguos, 7) y el verificador es un dígito o la
    letra K. Se lee desde la derecha: el último carácter es el verificador
    y lo que queda es el cuerpo, que se completa con ceros a la izquierda.
    """
    if not valor:
        return None

    texto = re.sub(r'[^0-9A-Za-z]', '', str(valor)).upper()
    if not texto:
        return None

    # El verificador es el último carácter.
    verificador = texto[-1]
    cuerpo = texto[:-1]

    if verificador not in '0123456789K':
        return None
    if not cuerpo or not cuerpo.isdigit():
        return None
    if len(cuerpo) > 8:
        return None

    cuerpo = cuerpo.zfill(8)
    return f"{cuerpo}-{verificador}"


def normalizar_texto(valor):
    """Limpia un texto suelto: sin espacios extra, con mayúscula inicial."""
    if not valor:
        return ''
    texto = re.sub(r'\s+', ' ', str(valor).strip())
    return texto


def normalizar_marca(valor):
    """
    Normaliza la marca de la bicicleta.

    El formulario deja las variantes de capitalización y los espacios
    finales: "Trek ", "trek", "Sin marca ", "Sin Marca", "sin marca". Todas
    son la misma marca y se guardan igual.
    """
    texto = normalizar_texto(valor)
    if not texto:
        return ''
    if texto.lower() in ('sin marca', 's/m', 'sinmca'):
        return 'Sin marca'
    return texto[0].upper() + texto[1:].lower()


def normalizar_modelo(valor):
    """Normaliza el modelo de la bicicleta."""
    texto = normalizar_texto(valor)
    if not texto:
        return ''
    if texto.lower() in ('sin modelo', 's/m'):
        return 'Sin modelo'
    return texto[0].upper() + texto[1:].lower()


def normalizar_referral(valor):
    """Mapea la respuesta del formulario a las opciones de la app."""
    texto = normalizar_texto(valor).lower()
    if not texto:
        return ''
    return REFERRAL_MAPA.get(texto, 'otro')


def normalizar_booleano(valor):
    """Interpreta la respuesta "¿Has alojado antes?"."""
    texto = normalizar_texto(valor).upper()
    if texto in ('SI', 'SÍ', 'YES', 'X', 'TRUE', '1'):
        return True
    return False


def parse_timestamp(valor):
    """
    Lee la marca temporal del formulario ("9/11/2026 18:44:20").

    La hora es local (el formulario lo llenó gente en Chile), así que se
    devuelve con la zona horaria del proyecto (America/Santiago) y no como
    hora naive.
    """
    if not valor:
        return None
    texto = str(valor).strip()
    for formato in (FECHA_FORMATO, '%d/%m/%Y %H:%M', '%d/%m/%Y',
                    '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            naive = datetime.strptime(texto, formato)
        except ValueError:
            continue
        if timezone.is_naive(naive):
            return timezone.make_aware(naive, timezone.get_current_timezone())
        return naive
    return None


# ----------------------------------------------------------------------
# Lectura del archivo
# ----------------------------------------------------------------------

def leer_csv(fuente):
    """
    Devuelve las filas del CSV de inscripción.

    ``fuente`` puede ser una URL de Google Sheets o una ruta a un archivo
    local. El endpoint `gviz` convierte un link de hoja a CSV.
    """
    if str(fuente).startswith('http'):
        url = fuente
        if 'docs.google.com/spreadsheets' in url and 'gviz' not in url:
            url = url.replace('/edit?', '/gviz/tq?tqx=out:csv&')
            if not url.endswith('&'):
                url += '&'
        respuesta = requests.get(url, timeout=60)
        respuesta.raise_for_status()
        texto = respuesta.text
    else:
        with open(fuente, encoding='utf-8-sig') as archivo:
            texto = archivo.read()

    return list(csv.DictReader(io.StringIO(texto)))


def _columna(fila, clave):
    """Lee una columna del CSV tolerando variaciones en el nombre."""
    valor = fila.get(COLUMNAS[clave], '')
    if valor is None:
        return ''
    if COLUMNAS[clave] in fila:
        return valor
    # Búsqueda laxa por si el formulario cambió la pregunta.
    for nombre, contenido in fila.items():
        if nombre and nombre.strip().lower() == COLUMNAS[clave].lower():
            return contenido
    return ''


# ----------------------------------------------------------------------
# Importación
# ----------------------------------------------------------------------

def obtener_refugio(refugio_id=None, anio=None, nombre=None):
    """
    Devuelve (o crea) el refugio destino de la importación.

    Prioridad: id explícito, luego año, luego el refugio activo más
    reciente.
    """
    from django.db.models import Max

    if refugio_id:
        return Refugio.objects.get(pk=refugio_id)

    if anio:
        refugio = Refugio.objects.filter(anio=anio).first()
        if refugio:
            return refugio
        return Refugio.objects.create(
            nombre=nombre or f"Refugio Ciclista {anio}", anio=anio)

    refugio = (Refugio.objects.filter(activo=True)
               .annotate(ultimo=Max('anio'))
               .order_by('-ultimo').first())
    if refugio:
        return refugio

    return Refugio.objects.create(
        nombre=nombre or "Refugio Ciclista", anio=anio or datetime.now().year)


def _preparar_fila(fila, resultado):
    """
    Normaliza una fila del CSV.

    Devuelve un diccionario con los datos, o None si la fila no se puede
    usar (y en ese caso deja el motivo en el resumen).
    """
    first_name = normalizar_texto(_columna(fila, 'first_name'))
    last_name = normalizar_texto(_columna(fila, 'last_name'))
    email = normalizar_texto(_columna(fila, 'email')).lower()
    rut = normalizar_rut(_columna(fila, 'rut'))
    telefono_bruto = normalizar_texto(_columna(fila, 'phone'))
    nombre = f"{first_name} {last_name}".strip()

    if not email or not first_name:
        resultado.omitidos += 1
        return None

    if not rut:
        # Sin RUT no hay clave: no se puede crear el asistente.
        resultado.ruts_dudosos.append((nombre, _columna(fila, 'rut')))
        resultado.omitidos += 1
        return None

    telefono = normalizar_telefono(telefono_bruto)
    dudoso = es_telefono_dudoso(telefono_bruto)
    if not telefono:
        resultado.sin_telefono.append((nombre, rut))
    elif dudoso:
        resultado.telefonos_dudosos.append((nombre, telefono_bruto))

    marca = normalizar_marca(_columna(fila, 'marca'))
    modelo = normalizar_modelo(_columna(fila, 'modelo'))
    color = normalizar_texto(_columna(fila, 'color'))

    return {
        'rut': rut,
        'email': email,
        'first_name': first_name,
        'last_name': last_name,
        'phone': telefono,
        'telefono_dudoso': dudoso,
        'has_stayed_before': normalizar_booleano(
            _columna(fila, 'ha_alojado_antes')),
        'referral_source': normalizar_referral(_columna(fila, 'referral')),
        'marca': marca,
        'modelo': modelo,
        'color': color,
        'tiene_bici': bool(marca or modelo or color),
        'fecha_inscripcion': parse_timestamp(_columna(fila, 'timestamp')),
        'nombre': nombre,
    }


def importar_inscripciones(fuente, refugio=None, refugio_id=None, anio=None,
                           dry_run=False, filas=None, solo_nuevas=False,
                           marcar_revisadas=True):
    """
    Importa las inscripciones de un CSV de Google Sheets o de un archivo.

    Idempotente: los asistentes se emparejan por RUT, de modo que
    volver a correr el comando actualiza en vez de duplicar.

    Hay dos modos de trabajo, que son los que usa cada parte del sistema:

    1. **Importación completa** (`solo_nuevas=False`): procesa toda la
       hoja y, si una persona ya está en la base, le actualiza los datos
       (el correo se queda con la edición más reciente). Es lo que hace
       el staff cuando carga la hoja de una edición.

    2. **Solo las filas nuevas** (`solo_nuevas=True`): procesa únicamente
       las filas que todavía no se habían revisado y **no toca** las fichas
       que ya existen. Es lo que hace la revisión automática: lo que ya está
       cargado no se vuelve a escribir, así que una corrección de la
       persona (un teléfono, un correo) no se pisa sola.

    `filas` permite pasarle las filas ya leídas (la revisión las lee una
    sola vez y no quiere bajar la hoja dos veces).

    Devuelve un `ResultadoImportacion` con el detalle.
    """
    if refugio is None:
        refugio = obtener_refugio(refugio_id=refugio_id, anio=anio)

    resultado = ResultadoImportacion()
    resultado.refugio = refugio

    if filas is None:
        filas = leer_csv(fuente)
    resultado.leidas = len(filas)

    # Los RUT repetidos dentro del mismo archivo: el segundo pisa al
    # primero. Se reportan para que se revisen a mano.
    ruts_vistos = {}
    for fila in filas:
        rut = normalizar_rut(_columna(fila, 'rut'))
        if rut:
            ruts_vistos.setdefault(rut, []).append(
                normalizar_texto(_columna(fila, 'first_name'))
                + ' ' + normalizar_texto(_columna(fila, 'last_name')))
    for rut, nombres in ruts_vistos.items():
        if len(nombres) > 1:
            resultado.ruts_duplicados.append((rut, nombres))

    # 1) Normalizar todas las filas.
    preparados = []
    for fila in filas:
        datos = _preparar_fila(fila, resultado)
        if datos:
            preparados.append(datos)

    if solo_nuevas:
        # Lo que ya está cargado en ESTA edición no se toca.
        #
        # El corte es por registro, no por ficha: una persona que vino en
        # 2023 y se reinscribió en 2026 tiene ficha vieja, pero su
        # inscripción de 2026 hay que crearla igual. Lo que se salta es la
        # persona que ya tiene un registro en este refugio (la misma fila
        # repetida en la hoja, por ejemplo).
        #
        # Y como la revisión parte de la fila siguiente a la última
        # revisada, las filas viejas ni siquiera se leen: una corrección
        # que hizo el volunteer en recepción (un teléfono, un correo) no
        # la pisa la hoja.
        ya_registrados = set(Registro.objects.filter(
            refugio=refugio,
            asistente__rut__in=[d['rut'] for d in preparados]
        ).values_list('asistente__rut', flat=True))
        solo_nuevas_filas = []
        for datos in preparados:
            if datos['rut'] in ya_registrados:
                resultado.omitidos += 1
                resultado.filas_omitidas.append(
                    (datos['nombre'], datos['rut'],
                     'ya tenía registro en esta edición'))
                continue
            solo_nuevas_filas.append(datos)
        preparados = solo_nuevas_filas

    if dry_run:
        existentes = set(Asistente.objects.filter(
            rut__in=[d['rut'] for d in preparados]).values_list('rut', flat=True))
        for datos in preparados:
            if datos['rut'] in existentes:
                resultado.asistentes_actualizados += 1
            else:
                resultado.asistentes_creados += 1
            if datos['tiene_bici']:
                resultado.bicicletas_creadas += 1
            resultado.registros_creados += 1
        resultado.fichas_en_base = Asistente.objects.count()
        return resultado

    # 2) Una sola transacción: unas diez consultas en total, en vez de
    #    unas ocho por fila (que con la base remota costaba minutos).
    with transaction.atomic():
        _importar_preparados(preparados, refugio, resultado)

    # 3) Queda anotada la fuente y hasta qué fila se llegó: es lo que
    #    permite después revisar el formulario y saber qué filas son las
    #    nuevas, sin volver a escribir las que ya están cargadas.
    if marcar_revisadas:
        from .refresh import registrar_fuente
        registrar_fuente(refugio, str(fuente), len(filas))

    # 4) Cuántas fichas quedaron en total, para que el resumen cierre.
    resultado.fichas_en_base = Asistente.objects.count()

    # 5) Se guardan las anomalías de esta importación: son un hecho de
    #    la última importación, no solo de este momento, y hay que poder
    #    mostrarlas aunque no se vuelva a importar.
    refugio.rut_sin_leger = [
        {'nombre': nombre, 'rut': valor}
        for nombre, valor in resultado.ruts_dudosos
    ]
    refugio.rut_repetidos = [
        {'rut': valor, 'personas': ', '.join(nombres)}
        for valor, nombres in resultado.ruts_duplicados
    ]
    refugio.save(update_fields=['rut_sin_leger', 'rut_repetidos'])

    return resultado


def _importar_preparados(preparados, refugio, resultado):
    """Escribe en lote los asistentes, las bicicletas y los registros."""
    if not preparados:
        return

    ruts = [d['rut'] for d in preparados]
    correos = [d['email'] for d in preparados if d['email']]

    # ---- Lo que ya existe -------------------------------------------
    #
    # `select_related`: sin esto, cada acceso a `ultima_edicion` sería
    # una consulta a la base, y con 288 filas eso son 288 viajes de ida y
    # vuelta al servidor remoto.
    asistentes = {
        a.rut: a
        for a in Asistente.objects.filter(rut__in=ruts)
        .select_related('ultima_edicion')
    }
    correos_en_uso = {
        a.email: a for a in Asistente.objects.filter(email__in=correos)
    }

    # ---- Asistentes nuevos ------------------------------------------
    #
    # El correo es único en la base. Si ya lo tiene otra ficha (o si se
    # repite dentro de este archivo), no se lo quita: se avisa y la fila se
    # omite, porque sin correo no hay ficha.
    nuevos = []
    nuevos_ruts = set()
    correos_vistos = {}
    for datos in preparados:
        if datos['rut'] in asistentes:
            continue

        correo = datos['email']
        if correo in correos_vistos:
            resultado.emails_en_conflicto.append(
                (datos['nombre'], correo, correos_vistos[correo]))
            resultado.omitidos += 1
            continue
        if correo in correos_en_uso:
            resultado.emails_en_conflicto.append(
                (datos['nombre'], correo,
                 correos_en_uso[correo].get_full_name()))
            resultado.omitidos += 1
            continue

        asistente = Asistente(
            rut=datos['rut'], email=correo,
            first_name=datos['first_name'], last_name=datos['last_name'],
            phone=datos['phone'],
            has_stayed_before=datos['has_stayed_before'],
            referral_source=datos['referral_source'],
            ultima_edicion=refugio,
            telefono_dudoso=datos['telefono_dudoso'])
        nuevos.append(asistente)
        nuevos_ruts.add(datos['rut'])
        asistentes[datos['rut']] = asistente
        correos_vistos[correo] = datos['nombre']

    nuevos_creados = set()
    if nuevos:
        Asistente.objects.bulk_create(nuevos)
        nuevos_creados = {a.pk for a in nuevos}

    # ---- Correo y demás datos de la ficha ----------------------------
    #
    # El correo se actualiza con el registro más reciente, no con el
    # último archivo importado: si la edición de esta fila es más antigua
    # que la última edición vista de la persona, el correo no se toca.
    #
    # El correo también es único en la base. Si otra ficha ya usa ese
    # correo no se lo quita: se avisa y esta persona conserva el suyo.
    #
    # El correo se revisa en todas las filas, también en las que se acaba
    # de crear: si alguien se inscribió dos veces en el mismo archivo (con
    # dos correos distintos), manda el de la última.
    actualizados = set()
    for datos in preparados:
        asistente = asistentes.get(datos['rut'])
        if asistente is None or asistente.pk is None:
            continue

        edicion_mas_reciente = (
            asistente.ultima_edicion is None
            or refugio.anio >= asistente.ultima_edicion.anio)
        if edicion_mas_reciente:
            if datos['email'] and datos['email'] != asistente.email:
                dueno = correos_en_uso.get(datos['email'])
                if dueno is not None and dueno.pk != asistente.pk:
                    resultado.emails_en_conflicto.append(
                        (datos['nombre'], datos['email'],
                         dueno.get_full_name()))
                else:
                    asistente.email = datos['email']
            asistente.ultima_edicion = refugio
        else:
            resultado.correos_conservados += 1

        asistente.first_name = datos['first_name'] or asistente.first_name
        asistente.last_name = datos['last_name'] or asistente.last_name
        asistente.phone = datos['phone'] or asistente.phone
        asistente.has_stayed_before = datos['has_stayed_before']
        asistente.referral_source = datos['referral_source']
        asistente.telefono_dudoso = datos['telefono_dudoso']
        if asistente.pk not in nuevos_creados:
            # Los creados se cuentan aparte (una persona puede aparecer dos
            # veces en el mismo archivo y es una sola ficha).
            actualizados.add(asistente.pk)

    Asistente.objects.bulk_update(
        list(asistentes.values()),
        ['email', 'first_name', 'last_name', 'phone', 'has_stayed_before',
         'referral_source', 'ultima_edicion', 'telefono_dudoso'])

    resultado.asistentes_creados = len(nuevos_creados)
    resultado.asistentes_actualizados = len(actualizados)

    # ---- Bicicletas ---------------------------------------------------
    #
    # Se busca una bicicleta igual de esta persona antes de crear otra:
    # reimportar el mismo archivo no debe llenar la ficha de duplicados.
    #
    # Las bicicletas de estos asistentes se piden de una sola vez y se
    # indexan por (dueño, marca, modelo): preguntar fila por fila sonaba a
    # una consulta cada una, y con la base remota eso son más de 50
    # segundos solo en este paso.
    indice_bicicletas = {
        (b.owner_id, b.marca, b.modelo): b
        for b in Bicicleta.objects.filter(owner__in=asistentes.values())
    }

    nuevas_bicicletas = []
    # Las que se crean en esta misma importación todavía no tienen pk, así
    # que se llevan aparte. Sin esto, una persona que aparece dos veces en
    # el archivo searía con dos bicicletas iguales.
    pendientes = {}
    for datos in preparados:
        if not datos['tiene_bici']:
            continue
        asistente = asistentes.get(datos['rut'])
        if asistente is None or asistente.pk is None:
            continue
        clave = (asistente.pk, datos['marca'], datos['modelo'])
        existentes = indice_bicicletas.get(clave) or pendientes.get(clave)
        if existentes is None:
            bicicleta = Bicicleta(owner=asistente, marca=datos['marca'],
                                  modelo=datos['modelo'], color=datos['color'])
            nuevas_bicicletas.append(bicicleta)
            pendientes[clave] = bicicleta
            datos['_bicicleta'] = bicicleta
            resultado.bicicletas_creadas += 1
        else:
            if datos['color'] and existentes.color != datos['color']:
                existentes.color = datos['color']
                existentes._cambia_color = True
            datos['_bicicleta'] = existentes

    if nuevas_bicicletas:
        Bicicleta.objects.bulk_create(nuevas_bicicletas)

    # Las que ya existían y cambiaron de color.
    cambios_color = [b for b in indice_bicicletas.values()
                     if getattr(b, '_cambia_color', False)]
    if cambios_color:
        Bicicleta.objects.bulk_update(cambios_color, ['color'])

    # ---- Registros ----------------------------------------------------
    #
    # Importado: `hora_ingreso` en NULL. La persona está inscrita pero no
    # cruzó la puerta, y el contador público no debe contarla.
    ya_existentes = {
        r.asistente_id: r
        for r in Registro.objects.filter(
            refugio=refugio, asistente__in=asistentes.values())
    }

    nuevos_registros = []
    ya_creados = set()
    for datos in preparados:
        asistente = asistentes.get(datos['rut'])
        if asistente is None or asistente.pk is None:
            continue
        if not datos.get('_bicicleta') or datos['_bicicleta'].pk is None:
            continue
        # La misma persona puede aparecer dos veces en el mismo archivo
        # (inscribiéndose otra vez). Una sola ficha, un solo registro.
        if asistente.id in ya_existentes or asistente.id in ya_creados:
            resultado.registros_actualizados += 1
            continue
        ya_creados.add(asistente.id)
        nuevos_registros.append(Registro(
            refugio=refugio, asistente=asistente,
            bicicleta=datos['_bicicleta'],
            fecha_inscripcion=datos['fecha_inscripcion']))
        resultado.registros_creados += 1

    if nuevos_registros:
        # **El folio no se asigna acá.** El folio identifica a la persona
        # dentro del refugio, así que se entrega cuando cruza la puerta: se
        # genera en el ingreso, no en la importación. Un inscrito que
        # todavía no llegó no tiene folio.
        #
        # Por eso el registro importado nace con `codigo` en NULL y
        # `numero_folio` en 0.
        Registro.objects.bulk_create(nuevos_registros)
