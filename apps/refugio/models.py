"""
Modelos del Refugio Ciclista.

El refugio es un evento anual: en Valparaíso, la noche del 7 al 8 de
diciembre, con motivo del cierre de la Ruta 68 por la peregrinación de Lo
Vásquez. Ha habido siete ediciones (2017, 2018, 2019, 2023, 2024, 2025,
2026) y cada una usa un formulario de inscripción distinto, así que los
datos de cada edición se importan por separado.

Tres ideas ordenan el modelo:

1. La **edición** del evento es `Refugio`. Los registros cuelgan de ella.
2. La **persona** es `Asistente`, identificada por su RUT Es la clave
   global: una misma persona asiste a varias ediciones y conserva su ficha.
   El correo puede cambiar entre ediciones, así que no es la clave.
3. La **bicicleta** pertenece a una persona. Si una bici se vende o se
   presta, el nuevo dueño recibe una bicicleta nueva: reasignar el dueño
   mezclaría el historial de dos personas.

`Registro` es el cruce: una persona, su bicicleta, el folio asignado, la
hora de ingreso y la de salida.
"""

import time

from django.db import models, transaction
from django.db.models import Max
from django.utils import timezone

from .choices import ESTADO, GATILLO, MODO_ACTUALIZACION
from .validators import (es_telefono_valido, motivo_telefono_invalido,
                         telefono_validator)


class Refugio(models.Model):
    """
    Una edición del Refugio Ciclista.

    También guarda la configuración del folio (prefijo, ancho y correlativo)
    y la de la publicación en tiempo real, de modo que el staff puede
    ajustarlas desde el admin sin tocar código.
    """

    nombre = models.CharField(
        "Nombre", max_length=200,
        help_text="Ej: 'Refugio Ciclista 2026'.")
    anio = models.PositiveIntegerField(
        "Año", help_text="Año de la edición.")
    ciudad = models.CharField("Ciudad", max_length=100, default="Valparaíso")
    direccion = models.CharField(
        "Dirección", max_length=255, blank=True, default='',
        help_text="Recinto del refugio. Ej: 'Instituto Superior de Comercio, "
                  "Av. Argentina 747, Valparaíso'.")
    fecha_inicio = models.DateField("Fecha de inicio", null=True, blank=True)
    fecha_fin = models.DateField("Fecha de fin", null=True, blank=True)
    activo = models.BooleanField(
        "Activo", default=True,
        help_text="Indica si la edición está en curso o es la vigente.")

    # ---- Configuración del folio -------------------------------------
    prefijo_folio = models.CharField(
        "Prefijo del folio", max_length=20, default="T",
        help_text="Letra (o letras) que abre el folio. Ej: 'T' da 'T001'; "
                  "si quieres el guion, escribe 'T-' y da 'T-001'.")
    ancho_folio = models.PositiveIntegerField(
        "Largo del folio", default=3,
        help_text="Cuántos dígitos lleva el número. 3 da 'T001'.")
    ultimo_folio = models.PositiveIntegerField(
        "Último folio emitido", default=0,
        help_text="Correlativo del último folio entregado. No editar a mano: "
                  "se actualiza al registrar un ingreso.")

    # ---- Inscripciones ------------------------------------------------
    url_inscripciones = models.CharField(
        "URL de las inscripciones", max_length=500, blank=True,
        default='',
        help_text="URL de la hoja de Google Sheets con las inscripciones (o "
                  "ruta a un CSV). De aquí se lee el listado cada vez que se "
                  "actualiza.")
    intervalo_actualizacion = models.PositiveIntegerField(
        "Intervalo de actualización (segundos)", default=60,
        help_text="Cada cuántos segundos la tarea automática revisa la hoja "
                  "de inscripciones. Solo se usa con la publicación en "
                  "tiempo real activada. 0 desactiva la revisión automática.")
    ultima_actualizacion_en = models.DateTimeField(
        "Última revisión de inscripciones", null=True, blank=True,
        help_text="Cuándo se revisó la hoja por última vez, sin importar si "
                  "salió bien o mal.")
    ultima_actualizacion_ok = models.BooleanField(
        "La última revisión salió bien", default=True,
        help_text="Si la última revisión pudo leer la hoja. Sirve para "
                  "avisar de que algo se está rompiendo.")
    filas_revisadas = models.PositiveIntegerField(
        "Filas revisadas de la hoja", default=0,
        help_text="Cuántas filas de la hoja se han revisado ya. La revisión "
                  "parte de la fila siguiente, así que las fichas que ya "
                  "existen no se vuelven a tocar.")
    rut_sin_leger = models.JSONField(
        "RUT que no se pudieron leer", default=list, blank=True,
        help_text="Personas cuya fila no se pudo importar porque su RUT no "
                  "se entendió. Cada uno: {nombre, rut}. Se corrigen a mano.")
    rut_repetidos = models.JSONField(
        "RUT repetidos", default=list, blank=True,
        help_text="Personas que se inscribieron dos veces. Cada uno: "
                  "{rut, personas}.")

    # ---- Configuración de publicación --------------------------------
    publicar_en_vivo = models.BooleanField(
        "Publicar en tiempo real", default=False,
        help_text="Si la tarjeta de ocupación aparece en /recursos/.")
    modo_actualizacion = models.CharField(
        "Modo de actualización", max_length=10, choices=MODO_ACTUALIZACION,
        default='oculto',
        help_text="'En vivo' refresca el contador cada minuto. 'Manual' "
                  "muestra el último dato conocido con su hora. 'Oculto' "
                  "no publica cifras.")
    actualizado_en = models.DateTimeField(
        "Última actualización", null=True, blank=True,
        help_text="Cuándo se midió el contador por última vez.")
    mostrar_totales_inscritos = models.BooleanField(
        "Mostrar total de inscritos", default=True,
        help_text="Si el total de inscritos aparece en la tarjeta pública.")
    mostrar_ultimo_registro = models.BooleanField(
        "Mostrar último registro", default=True,
        help_text="Si, en modo manual, se muestra el último dato conocido "
                  "junto con su hora.")

    # ---- Capacidad ----------------------------------------------------
    cupos = models.PositiveIntegerField(
        "Cupos", null=True, blank=True,
        help_text="Capacidad del recinto. Históricamente 281 (2017), 400 "
                  "(2018), 500 (2019).")

    class Meta:
        verbose_name = "Refugio"
        verbose_name_plural = "Refugios"
        ordering = ["-anio"]

    def __str__(self):
        return self.nombre

    # ---- Folio --------------------------------------------------------

    def generar_folios(self, cantidad):
        """
        Devuelve `cantidad` folios como pares (código, número).

        El folio es letra + número ("T001", o "T-001" si el prefijo trae el
        guion).

        **La unicidad está garantizada por dos cosas a la vez:**

        1. Un bloqueo de fila. Se bloquean **todas** las ediciones del
           refugio, no solo la que se está usando, y siempre en el mismo
           orden (por id). Como el correlativo es global, dos ediciones
           distintas asignando folios al mismo tiempo se serializan igual.
           Sin este bloqueo, dos personas en la intranet podrían leer el
           mismo correlativo y sacar el mismo folio.

        2. La restricción `unique` de `Registro.codigo`. Aunque la lógica
           fallara, la base no acepta dos registros con el mismo folio: el
           ingreso se cae con un error en vez de duplicar el folio.

        En lote: una sola transacción y un solo bloqueo para todos.
        """
        if cantidad <= 0:
            return []

        with transaction.atomic():
            # Se bloquean todas las ediciones, en orden por id. El orden
            # fijo es lo que evita un deadlock entre dos asignaciones.
            bloqueadas = list(
                Refugio.objects.select_for_update().order_by('pk'))
            refugio = next(r for r in bloqueadas if r.pk == self.pk)

            # El número es global: nunca se repite, ni entre ediciones.
            maximo = (Registro.objects.aggregate(
                maximo=Max('numero_folio'))['maximo'] or 0)
            primero = max(refugio.ultimo_folio, maximo) + 1
            numeros = list(range(primero, primero + cantidad))
            refugio.ultimo_folio = numeros[-1]
            refugio.save(update_fields=['ultimo_folio'])
            ancho = refugio.ancho_folio or 3
            return [
                (f"{refugio.prefijo_folio}{n:0{ancho}d}", n)
                for n in numeros
            ]

    # ---- Contadores ---------------------------------------------------

    @property
    def presentes(self):
        """Personas dentro del refugio ahora."""
        return self.registros.filter(
            hora_ingreso__isnull=False,
            hora_salida__isnull=True,
        ).values('asistente').distinct().count()

    @property
    def ingresados(self):
        """Personas que han cruzado la puerta en total."""
        return self.registros.filter(
            hora_ingreso__isnull=False).values('asistente').distinct().count()

    @property
    def retirados(self):
        """Personas que ya se fueron."""
        return self.registros.filter(
            hora_salida__isnull=False).values('asistente').distinct().count()

    @property
    def inscritos(self):
        """Personas inscritas, estén o no dentro."""
        return self.registros.values('asistente').distinct().count()

    @property
    def estancias(self):
        """Cuantas veces han entrado en total (una por estancia)."""
        return self.registros.filter(hora_ingreso__isnull=False).count()

    @property
    def ocupacion_pct(self):
        """Ocupación del recinto en porcentaje, si hay cupos definidos."""
        if not self.cupos:
            return None
        return round(self.presentes * 100 / self.cupos, 1)

    @property
    def cupos_display(self):
        """
        Los cupos, como se muestran.

        En 0 significa que no hay una cantidad estimada: se muestra como
        infinito, no como un cero (que se leería como "no cabe nadie").
        """
        if self.cupos is None:
            return "—"
        if self.cupos == 0:
            return "∞"
        return str(self.cupos)

    @property
    def hay_cupos(self):
        """True si hay una capacidad estimada."""
        return bool(self.cupos)

    @property
    def en_vivo(self):
        """
        True si el refugio se está operando ahora.

        La bandera es la publicación en tiempo real: es lo que el staff
        enciende cuando empieza la noche del refugio y lo que apaga
        cuando termina. Es lo que habilita la revisión periódica de las
        inscripciones: mientras el refugio no está en vivo, no tiene
        sentido estar preguntando cada minuto si se inscribió alguien.
        """
        return self.publicar_en_vivo

    @property
    def revision_automatica(self):
        """
        True si la revisión automática de la hoja está corriendo.

        Son las dos cosas a la vez: que el refugio esté en vivo (la
        publicación en tiempo real encendida) y que el intervalo no esté
        en cero (la revisión activada).
        """
        return bool(self.en_vivo and (self.intervalo_actualizacion or 0) > 0)

    @property
    def clase_estado(self):
        """Clase CSS del estado de la edición, para la tarjeta pública."""
        if self.modo_actualizacion == 'minuto':
            return 'vivo'
        if self.modo_actualizacion == 'manual':
            return 'manual'
        return 'oculto'

    def limpiar_contador(self):
        """Deja el contador en cero (lo usa el comando de importación)."""
        self.actualizado_en = None
        self.save(update_fields=['actualizado_en'])

    # ---- Revisión de las inscripciones --------------------------------

    @property
    def tiene_url_inscripciones(self):
        """
        True si hay de dónde leer las inscripciones.

        Sin URL no hay nada que revisar: la tarea periódica no tiene a quién
        preguntar y el botón "Actualizar" no tiene sentido.
        """
        return bool((self.url_inscripciones or '').strip())

    @property
    def intervalo_actualizacion_texto(self):
        """
        El ritmo de la revisión, en palabras.

        Para la pantalla: "cada 60 s" se lee mejor que "60", y
        "desactivada" deja claro que la revisión automática no está corriendo.
        """
        if not self.intervalo_actualizacion:
            return "desactivada"
        return f"cada {self.intervalo_actualizacion} s"

    def limpiar_bitacora(self, maximo=200):
        """
        Deja solo las últimas revisiones.

        Con el refugio en vivo la revisión ocurre cada minuto: sin este
        recorte la bitácora crece sin parar (mil y pico filas al día).
        Lo que se necesita para detectar un problema son las últimas, no
        el histórico completo.
        """
        sobrantes = list(self.actualizaciones.order_by('-horario')
                         .values_list('pk', flat=True)[maximo:])
        if sobrantes:
            Actualizacion.objects.filter(pk__in=sobrantes).delete()

    def actualizar(self, gatillo='manual'):
        """
        Revisa la hoja de inscripciones y deja anotado qué pasó.

        La revisión en sí la hace `refresh.revisar_inscripciones`, que no
        lanza excepciones: si algo sale mal, lo cuenta en `resultado.error`.
        Acá se le pone la bitácora alrededor, para que cada intento quede
        registrado y se pueda ver cuándo empezó a fallar.

        El import de `refresh` va dentro del método a propósito: `refresh`
        importa a `import_service`, que importa a los modelos. Importarlo
        arriba cerraría el círculo.

        Devuelve el `ResultadoRevision` de la revisión, con el atributo
        `log` apuntando a la fila de `Actualizacion` recién escrita, para
        que quien la llamó pueda mostrar el número de registro.
        """
        from .refresh import revisar_inscripciones

        inicio = time.monotonic()
        resultado = revisar_inscripciones(self)
        duracion_ms = int((time.monotonic() - inicio) * 1000)

        # El mensaje es el resumen legible y el error el texto crudo: se
        # guardan por separado para que la bitácora pueda filtrar por
        # error sin tener que leer el mensaje.
        log = Actualizacion.objects.create(
            refugio=self,
            gatillo=gatillo,
            exito=not resultado.error,
            mensaje='' if resultado.error else resultado.resumen_corto(),
            error=resultado.error,
            filas=resultado.filas_en_la_hoja,
            nuevas=resultado.nuevas,
            duracion_ms=duracion_ms,
            url=self.url_inscripciones or '',
        )

        # El refugio también guarda cómo le fue: así la pantalla puede
        # avisar sin tener que buscar la última fila de la bitácora.
        self.ultima_actualizacion_en = timezone.now()
        self.ultima_actualizacion_ok = not resultado.error
        self.save(update_fields=['ultima_actualizacion_en',
                                 'ultima_actualizacion_ok'])

        # La bitácora no crece sin parar: con el refugio en vivo la
        # revisión es cada minuto.
        self.limpiar_bitacora()

        resultado.log = log
        return resultado


class Actualizacion(models.Model):
    """
    La bitácora de las revisiones de las inscripciones.

    Cada intento de leer la hoja deja una fila: la automática (la que hace la
    tarea de Celery) y la manual (la del botón). Sin esto, una revisión que
    viene fallando hace un rato es indistinguible de una que nunca corrió.

    Es de solo lectura: las filas las escribe el código, no una persona. Por
    eso el admin no deja editarlas.
    """

    refugio = models.ForeignKey(
        Refugio, on_delete=models.CASCADE, related_name="actualizaciones",
        verbose_name="Refugio")
    gatillo = models.CharField(
        "Gatillo", max_length=10, choices=GATILLO, default='manual',
        help_text="Qué pidió la revisión: la tarea automática o el botón.")
    horario = models.DateTimeField(
        "Horario", default=timezone.now, db_index=True,
        help_text="Cuándo se ejecutó la revisión.")
    exito = models.BooleanField(
        "Salió bien", default=False,
        help_text="Si la revisión pudo leer la hoja sin errores.")
    mensaje = models.TextField(
        "Mensaje", blank=True, default='',
        help_text="El resumen legible de lo que pasó.")
    error = models.TextField(
        "Error", blank=True, default='',
        help_text="El texto del error, si lo hubo.")
    filas = models.PositiveIntegerField(
        "Filas", default=0,
        help_text="Cuántas filas tenía la hoja.")
    nuevas = models.PositiveIntegerField(
        "Nuevas", default=0,
        help_text="Cuántas personas nuevas se importaron.")
    duracion_ms = models.PositiveIntegerField(
        "Duración (ms)", default=0,
        help_text="Cuánto tarda la revisión, en milisegundos.")
    url = models.CharField(
        "URL", max_length=500, blank=True, default='',
        help_text="La URL que se usó en esta revisión.")

    class Meta:
        verbose_name = "Actualización"
        verbose_name_plural = "Actualizaciones"
        ordering = ['-horario']

    def __str__(self):
        marca = "ok" if self.exito else "error"
        return (f"{self.horario:%d/%m %H:%M} · "
                f"{self.get_gatillo_display()} · {marca}")

    @property
    def duracion_texto(self):
        """La duración, en palabras: milisegundos o segundos."""
        if self.duracion_ms < 1000:
            return f"{self.duracion_ms} ms"
        return f"{self.duracion_ms / 1000:.1f} s"

    @property
    def resultado_texto(self):
        """Lo que pasó, en una frase corta para la tabla."""
        if not self.exito:
            return "Error"
        if self.nuevas:
            return f"{self.nuevas} nuevas"
        return "Sin novedades"


class Asistente(models.Model):
    """
    La persona: una inscrita del refugio.

    El RUT es la clave única global. Es lo que permite que la misma
    persona se registre de nuevo en la edición siguiente conservando su
    ficha y sus bicicletas. El correo también es único, pero puede
    cambiar: por eso la búsqueda de la intranet usa los dos.
    """

    rut = models.CharField(
        "RUT / DNI", max_length=20, unique=True,
        help_text="Identificador de la persona. Formato NNNNNNNN-K.")
    email = models.EmailField(
        "Correo electrónico", max_length=255, unique=True, db_index=True,
        help_text="Puede cambiar entre ediciones; el RUT es la clave.")
    first_name = models.CharField("Nombre(s)", max_length=100)
    last_name = models.CharField("Apellido(s)", max_length=100)
    phone = models.CharField(
        "Teléfono", max_length=20, blank=True, default='',
        validators=[telefono_validator],
        help_text="Formato internacional, ej: +56912345678. Puede quedar "
                  "vacío si la persona no lo entregó; al registrarse en el "
                  "refugio es obligatorio.")
    has_stayed_before = models.BooleanField(
        "¿Ha alojado antes?", default=False,
        help_text="Lo responds en el formulario de inscripción previa.")
    referral_source = models.CharField(
        "¿Cómo se enteró?", max_length=100, blank=True, default='',
        help_text="Instagram, un amigo, un aviso anterior, etc.")
    ultima_edicion = models.ForeignKey(
        Refugio, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="asistentes_ultima",
        verbose_name="Última edición",
        help_text="La edición más reciente en la que se vio a esta persona. "
                  "Sirve para decidir con qué correo se actualiza la ficha.")
    telefono_dudoso = models.BooleanField(
        "Teléfono dudoso", default=False,
        help_text="Marca los teléfonos que no se pudieron normalizar con "
                  "confianza, para revisarlos a mano.")
    created_at = models.DateTimeField("Fecha de creación", auto_now_add=True)
    updated_at = models.DateTimeField("Fecha de actualización", auto_now=True)

    class Meta:
        verbose_name = "Asistente"
        verbose_name_plural = "Asistentes"
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def nombre_completo(self):
        return self.get_full_name()

    @property
    def telefono_valido(self):
        """
        True si el teléfono sirve para avisarle a esta persona.

        Se revisa en dos niveles: que cumpla el estándar E.164 y que no
        haya quedado dudoso de la importación.
        """
        if not self.phone:
            return False
        if self.telefono_dudoso:
            return False
        return es_telefono_valido(self.phone)

    @property
    def telefono_problema(self):
        """
        Por qué el teléfono no sirve, en palabras. '' si está bien.

        Es lo que se muestra en la pantalla de ingreso: el volunteer ve
        qué corregir en vez de un "inválido" sin más.
        """
        if not self.phone:
            return 'Falta el teléfono.'
        # Primero el motivo preciso: si el número no cumple el estándar,
        # eso es lo que hay que corregir.
        motivo = motivo_telefono_invalido(self.phone)
        if motivo:
            return motivo
        # Y si la forma está bien pero el número se importó dudoso, se
        # avisa igual: no se pudo verificar.
        if self.telefono_dudoso:
            return ('El número se importó del formulario y no se pudo '
                    'verificar: parece que le falta el código de país o '
                    'un dígito. Revísalo.')
        return ''

    @property
    def estado(self):
        """
        Estado actual de la persona dentro del refugio.

        Una persona puede entrar y salir varias veces en la misma noche:
        cada estancia es su propio registro. El estado mira si tiene
        alguna estancia abierta.
        """
        if self.registros_activos.exists():
            return 'presente'
        if self.registros.filter(hora_ingreso__isnull=False).exists():
            return 'retirada'
        return 'inscrito'

    @property
    def etiqueta_estado(self):
        return dict(ESTADO).get(self.estado, 'Inscrito')

    @property
    def bicicletas_count(self):
        return self.bicicletas.count()

    @property
    def registros_activos(self):
        """Registros en los que cruzó la puerta y todavía no salió."""
        return self.registros.filter(
            hora_ingreso__isnull=False, hora_salida__isnull=True)


class Bicicleta(models.Model):
    """
    La bicicleta de una persona.

    Si la bicicleta se vende o se presta, el nuevo dueño registra una
    bicicleta nueva: reasignar el dueño mezclaría el historial de dos
    personas y rompería la trazabilidad de "quién dejó qué".
    """

    owner = models.ForeignKey(
        Asistente, on_delete=models.CASCADE, related_name="bicicletas",
        verbose_name="Dueño")
    marca = models.CharField("Marca", max_length=100, blank=True, default='')
    modelo = models.CharField("Modelo", max_length=100, blank=True, default='')
    color = models.CharField("Color", max_length=150, blank=True, default='')
    created_at = models.DateTimeField("Fecha de creación", auto_now_add=True)

    class Meta:
        verbose_name = "Bicicleta"
        verbose_name_plural = "Bicicletas"
        ordering = ["marca", "modelo"]

    def __str__(self):
        partes = [p for p in (self.marca, self.modelo) if p]
        return " · ".join(partes) if partes else f"Bicicleta de {self.owner}"

    @property
    def descripcion(self):
        """Marca y modelo, sin el color."""
        partes = [p for p in (self.marca, self.modelo) if p]
        return " · ".join(partes)

    @property
    def descripcion_completa(self):
        """Marca, modelo y color."""
        partes = [p for p in (self.marca, self.modelo, self.color) if p]
        return " · ".join(partes)


class Registro(models.Model):
    """
    El ingreso y la salida de una persona con su bicicleta.

    ``hora_ingreso`` en NULL significa que la persona nunca cruzó la
    puerta: está inscrita pero no estuvo. Los registros importados del
    formulario nacen así, con la marca temporal en ``fecha_inscripcion``.

    Esa distinción es lo que permite que el contador público sea honesto:
    "dentro del refugio" son los que tienen ``hora_ingreso``.
    """

    refugio = models.ForeignKey(
        Refugio, on_delete=models.CASCADE, related_name="registros",
        verbose_name="Refugio")
    asistente = models.ForeignKey(
        Asistente, on_delete=models.PROTECT, related_name="registros",
        verbose_name="Asistente")
    bicicleta = models.ForeignKey(
        Bicicleta, on_delete=models.PROTECT, related_name="registros",
        verbose_name="Bicicleta")
    codigo = models.CharField(
        "Folio", max_length=32, unique=True, null=True, blank=True,
        help_text="Código con que se identifica a la persona dentro del "
                  "refugio. Ej: 'T001'. Se asigna al ingresar, no antes.")
    numero_folio = models.PositiveIntegerField(
        "Número de folio", default=0,
        help_text="El número del folio, sin la letra. Se usa para ordenar y "
                  "para que el correlativo no se repita entre ediciones.")
    hora_ingreso = models.DateTimeField(
        "Hora de ingreso", null=True, blank=True,
        help_text="Cuándo cruzó la puerta. Vacío significa que no ha "
                  "ingresado.")
    hora_salida = models.DateTimeField(
        "Hora de salida", null=True, blank=True)
    fecha_inscripcion = models.DateTimeField(
        "Fecha de inscripción", null=True, blank=True,
        help_text="Cuándo se inscribió en el formulario previo. Distinto "
                  "del ingreso: son cosas diferentes.")
    created_at = models.DateTimeField("Fecha de creación", auto_now_add=True)

    class Meta:
        verbose_name = "Registro"
        verbose_name_plural = "Registros"
        ordering = ["-hora_ingreso", "-created_at"]

    def __str__(self):
        if self.codigo:
            return f"{self.codigo} · {self.asistente}"
        return f"{self.asistente} (sin folio)"

    @property
    def estado(self):
        if self.hora_ingreso is None:
            return 'inscrito'
        if self.hora_salida:
            return 'retirada'
        return 'presente'

    @property
    def etiqueta_estado(self):
        return dict(ESTADO).get(self.estado, 'Inscrito')

    @property
    def duracion(self):
        """Tiempo que estuvo dentro, si es que ya salió."""
        if not self.hora_ingreso or not self.hora_salida:
            return None
        return self.hora_salida - self.hora_ingreso

    @property
    def duracion_texto(self):
        """Duración en texto corto, para la ficha."""
        duracion = self.duracion
        if duracion is None:
            return ''
        minutos = int(duracion.total_seconds() // 60)
        horas, resto = divmod(minutos, 60)
        if horas:
            return f"{horas}h {resto:02d}m"
        return f"{resto}m"

    def registrar_ingreso(self, momento=None):
        """
        Marca el ingreso y le asigna folio si aún no tiene.

        Se bloquea el registro **antes** que el refugio (siempre en ese
        orden, para no deadlockear): si dos personas registran a la misma
        persona a la vez, la segunda ve que la estancia ya está abierta y
        no gasta un folio al aire.

        Devuelve el registro tal como quedó. Si ya estaba abierto, se
        devuelve sin cambios y el folio se conserva.
        """
        with transaction.atomic():
            if self.pk is None:
                # Todavia no existe: se guarda sin folio para poder
                # bloquearlo (un registro nuevo no tiene pk que bloquear).
                self.save()

            registro = Registro.objects.select_for_update().get(pk=self.pk)

            if (registro.hora_ingreso is not None
                    and registro.hora_salida is None):
                # Ya está dentro: no se abre otra vez ni se gasta folio.
                self.codigo = registro.codigo
                self.numero_folio = registro.numero_folio
                self.hora_ingreso = registro.hora_ingreso
                return registro

            if not registro.codigo:
                codigo, numero = registro.refugio.generar_folios(1)[0]
                registro.codigo = codigo
                registro.numero_folio = numero
            if registro.hora_ingreso is None:
                registro.hora_ingreso = momento or timezone.now()
            registro.save()

            self.codigo = registro.codigo
            self.numero_folio = registro.numero_folio
            self.hora_ingreso = registro.hora_ingreso
            return registro

    def registrar_salida(self, momento=None):
        """Marca la salida."""
        self.hora_salida = momento or timezone.now()
        self.save(update_fields=['hora_salida'])
        return self
