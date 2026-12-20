"""
Vistas del Refugio Ciclista (intranet).

La pantalla central es el registro de ingreso: es la herramienta de campo.
El volunteer tiene a la persona frente a sí, asi que la pantalla es el
formulario de UNA persona y no un listado. Se busca por RUT o correo, se
elige o se crea la bicicleta, y se entrega un folio.

Todo el módulo es para staff (`is_staff`), como el resto de la intranet.
"""

from django.contrib import messages
from django.db.models import Max, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.generic import DetailView, ListView, View

from accounts.views import ShelterMixin, SuperuserMixin

from .forms import (AsistenteForm, BicicletaForm, ImportarForm,
                    RegistroForm)
from .import_service import importar_inscripciones
from .models import (Actualizacion, Asistente, Bicicleta, Registro,
                     Refugio)
from .search import buscar_asistente, filtro_folio, filtro_rut


def refugio_actual():
    """El refugio en curso: el activo más reciente."""
    return (Refugio.objects.filter(activo=True)
            .order_by('-anio').first()
            or Refugio.objects.order_by('-anio').first())


class DashboardView(ShelterMixin, View):
    """
    Portada del módulo.

    Primero lo que requiere atención (quien no tiene teléfono, los teléfonos
    dudosos), después las cifras, después el acceso a las secciones. Es la
    misma lógica de la portada de la intranet: arriba, lo pendiente.
    """

    def get(self, request):
        refugio = refugio_actual()
        contexto = {'refugio': refugio}
        if refugio:
            registros = Registro.objects.filter(refugio=refugio)
            contexto.update({
                'presentes': registros.filter(
                    hora_ingreso__isnull=False,
                    hora_salida__isnull=True).count(),
                'ingresados': registros.filter(
                    hora_ingreso__isnull=False).count(),
                'retirados': registros.filter(
                    hora_salida__isnull=False).count(),
                'inscritos': registros.count(),
                'bicicletas': Bicicleta.objects.filter(
                    owner__registros__refugio=refugio).distinct().count(),
                'sin_telefono': Asistente.objects.filter(
                    phone='',
                    registros__refugio=refugio).distinct().count(),
                'telefonos_dudosos': Asistente.objects.filter(
                    telefono_dudoso=True,
                    registros__refugio=refugio).distinct().count(),
                'ocupacion_pct': refugio.ocupacion_pct,
            })
        return render(request, 'refugio/dashboard.html', contexto)


class AsistenteListView(ShelterMixin, ListView):
    """
    Listado de asistentes.

    La búsqueda es por folio, RUT o correo (las tres cosas que el volunteer
    tiene a mano). No por nombre: el nombre se escribe de varias formas.
    """

    model = Asistente
    template_name = 'refugio/asistente_list.html'
    context_object_name = 'asistentes'
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related('ultima_edicion')
        q = self.request.GET.get('q', '').strip()
        if q:
            # Por folio, RUT o correo. No por nombre: en la puerta del
            # refugio se busca con lo que la persona trae a la mano, y el
            # nombre se escribe de varias formas.
            qs = qs.filter(
                filtro_folio(q)
                | filtro_rut(q)
                | Q(email__icontains=q)
            ).distinct()
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['q'] = self.request.GET.get('q', '')
        ctx['refugio'] = refugio_actual()
        ctx['sin_telefono'] = Asistente.objects.filter(phone='').count()
        return ctx


class AsistenteDetailView(ShelterMixin, DetailView):
    """Ficha de una persona: sus datos, sus bicicletas y su historial."""

    model = Asistente
    template_name = 'refugio/asistente_detail.html'
    context_object_name = 'asistente'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['bicicletas'] = self.object.bicicletas.all()
        ctx['registros'] = self.object.registros.select_related(
            'refugio', 'bicicleta').order_by('-created_at')
        ctx['refugio'] = refugio_actual()
        return ctx


class AsistenteCreateView(ShelterMixin, View):
    """Alta manual de una persona (por ejemplo, si llega sin inscripción)."""

    def get(self, request):
        form = AsistenteForm()
        return render(request, 'refugio/asistente_form.html',
                      {'form': form, 'refugio': refugio_actual()})

    def post(self, request):
        form = AsistenteForm(request.POST)
        if form.is_valid():
            asistente = form.save()
            messages.success(request, f"Ficha creada: {asistente}")
            return redirect('refugio_asistente_detail', pk=asistente.pk)
        return render(request, 'refugio/asistente_form.html',
                      {'form': form, 'refugio': refugio_actual()})


class RegistroCreateView(ShelterMixin, View):
    """
    La pantalla de campo: registrar el ingreso de una persona.

    Por RUT o correo se encuentra la ficha. Si no existe, se crea en el
    mismo formulario. La bicicleta se elige de las que ya tiene la persona
    o se escribe una nueva.

    El folio que se asigna se muestra antes de confirmar: el volunteer ve
    el número antes de entregarlo.
    """

    template_name = 'refugio/registro_create.html'

    def _contexto(self, asistente=None, editar=False, **extra):
        # OJO: los prefijos tienen que ser los mismos que usa el POST.
        # Si el formulario se dibuja sin prefijo y se valida con prefijo,
        # el navegador manda un campo que la vista no encuentra y el
        # registro no pasa nunca (sin error visible: el formulario
        # vuelve a dibujarse como si nada).
        #
        # El teléfono se revisa al ingresar: si a la persona le falta o
        # no cumple el estándar, el bloque de edicion se abre solo, con
        # el motivo a la vista.
        problema = ''
        if asistente is not None:
            problema = asistente.telefono_problema

        ctx = {
            'refugio': refugio_actual(),
            'asistente': asistente,
            'editar': editar,
            'form_bici': BicicletaForm(prefix='bici'),
            'form_registro': RegistroForm(prefix='registro',
                                          asistente=asistente),
            'form_persona': AsistenteForm(prefix='persona',
                                          instance=asistente),
            'telefono_problema': problema,
            # Si hay errores, la ficha se muestra igual: si no, el error
            # queda escondido en el bloque de edicion y parece que no
            # paso nada.
            'mostrar_edicion': bool(editar) or bool(problema),
        }
        ctx.update(extra)
        return ctx

    def get(self, request):
        q = request.GET.get('q', '').strip()
        asistente = None
        registro = None
        if q:
            asistente = self._buscar(q)
            if asistente:
                registro = Registro.objects.filter(
                    refugio=refugio_actual(),
                    asistente=asistente,
                    hora_ingreso__isnull=False,
                    hora_salida__isnull=True).first()
        return render(request, self.template_name, self._contexto(
            asistente=asistente, q=q, registro=registro,
            folio_preview=self._folio_preview()))

    def post(self, request):
        accion = request.POST.get('accion')

        if accion == 'buscar':
            return redirect(f"{request.path}?q={request.POST.get('q', '').strip()}")

        # ---- Registro de ingreso -------------------------------------
        #
        # La persona puede venir con ficha (buscamos por RUT) o no
        # (llegó directo y hay que crearla).
        rut = request.POST.get('persona-rut', '').strip()
        asistente = self._por_rut(rut)
        editando = request.POST.get('editar-persona') == '1'

        if asistente is None:
            form_persona = AsistenteForm(request.POST, prefix='persona')
            if not form_persona.is_valid():
                return render(request, self.template_name, self._contexto(
                    form_persona=form_persona,
                    folio_preview=self._folio_preview()))
            asistente = form_persona.save()
        elif editando:
            # La persona ya tiene ficha y el volunteer quiere corregir sus
            # datos: se editan y se guardan.
            form_persona = AsistenteForm(request.POST, prefix='persona',
                                         instance=asistente)
            if not form_persona.is_valid():
                return render(request, self.template_name, self._contexto(
                    asistente=asistente, form_persona=form_persona,
                    editar=True, mostrar_edicion=True,
                    folio_preview=self._folio_preview()))
            asistente = form_persona.save()
        else:
            form_persona = None

        # La bicicleta se pide con radio. Si se elige "otra", sus tres
        # datos pasan a ser obligatorios.
        es_nueva = request.POST.get('registro-bicicleta') == RegistroForm.OPCION_NUEVA
        # El teléfono tiene que servir: es el único canal para avisarle
        # cuando su bicicleta esté lista. Si falta o no cumple el
        # estándar, no se registra el ingreso: se abre la ficha para
        # corregirlo ahí mismo.
        problema = asistente.telefono_problema
        if problema:
            messages.error(
                request,
                f"El teléfono de {asistente} no sirve: {problema}")
            return render(request, self.template_name, self._contexto(
                asistente=asistente, form_persona=form_persona,
                mostrar_edicion=True,
                folio_preview=self._folio_preview()))

        form_bici = BicicletaForm(request.POST, prefix='bici',
                                  requerida=es_nueva)
        form_registro = RegistroForm(request.POST, prefix='registro',
                                     asistente=asistente)
        if not form_registro.is_valid():
            return render(request, self.template_name, self._contexto(
                asistente=asistente, form_persona=form_persona,
                form_bici=form_bici, form_registro=form_registro,
                editar=editando, folio_preview=self._folio_preview()))

        if es_nueva and not form_bici.is_valid():
            return render(request, self.template_name, self._contexto(
                asistente=asistente, form_persona=form_persona,
                form_bici=form_bici, form_registro=form_registro,
                editar=editando, folio_preview=self._folio_preview()))

        bicicleta = self._bicicleta_de(asistente, request, form_bici,
                                       form_registro)

        refugio = refugio_actual()
        if refugio is None:
            messages.error(request, "No hay ningún refugio configurado.")
            return redirect('refugio_dashboard')

        # Una persona puede entrar y salir varias veces en la misma noche:
        # cada estancia es su propio registro y el anterior se conserva.
        abierto = Registro.objects.filter(
            refugio=refugio, asistente=asistente,
            hora_ingreso__isnull=False, hora_salida__isnull=True).first()

        if abierto is not None:
            messages.warning(
                request,
                f"{asistente} ya tiene un ingreso abierto "
                f"({abierto.codigo}).")
            return redirect(f"{request.path}?q={asistente.rut}")

        # Si hay un registro pendiente (importado del formulario, sin
        # ingresar todavía), esa es la primera estancia: se completa.
        # Si no, es una estancia nueva y se crea otro registro.
        pendiente = Registro.objects.filter(
            refugio=refugio, asistente=asistente,
            hora_ingreso__isnull=True).first()

        if pendiente is not None:
            pendiente.bicicleta = bicicleta
            pendiente.registrar_ingreso()
            nuevo = pendiente
        else:
            nuevo = Registro(
                refugio=refugio, asistente=asistente, bicicleta=bicicleta)
            nuevo.registrar_ingreso()

        if bicicleta is None:
            messages.error(
                request,
                "Falta la bicicleta: marca, modelo y color de la nueva.")
            return render(request, self.template_name, self._contexto(
                asistente=asistente, form_persona=form_persona,
                form_bici=form_bici, form_registro=form_registro,
                editar=editando, folio_preview=self._folio_preview()))

        messages.success(
            request,
            f"Ingreso registrado: {asistente} · {nuevo.codigo}")
        # Si el telefono quedo dudoso o no cumple el estandar, se avisa:
        # el ingreso igual se registra (la persona esta en la puerta), pero
        # el volunteer tiene que saber que ese numero no va a servir.
        if asistente.telefono_problema:
            messages.warning(
                request,
                f"El teléfono de {asistente} no está bien: "
                f"{asistente.telefono_problema}")
        return redirect(f"{request.path}?q={asistente.rut}")

    # ---- Utilidades ---------------------------------------------------

    @staticmethod
    def _buscar(q):
        """Busca una persona por RUT (en cualquier formato) o por correo."""
        return buscar_asistente(q)

    @staticmethod
    def _por_rut(rut):
        """Busca una persona por su RUT, como sea que lo escriban."""
        return buscar_asistente(rut)

    @staticmethod
    def _bicicleta_de(asistente, request, form_bici, form_registro):
        """
        La bicicleta con la que ingressa la persona.

        Se puede elegir una de las que ya tiene o escribir una nueva. Si
        viene una nueva, se registra como suya.
        """
        elegida = form_registro.cleaned_data.get('bicicleta', '')
        if elegida and elegida != RegistroForm.OPCION_NUEVA:
            return Bicicleta.objects.filter(
                pk=elegida, owner=asistente).first()

        if form_bici.is_valid():
            datos = form_bici.cleaned_data
            if datos.get('marca') or datos.get('modelo') or datos.get('color'):
                return Bicicleta.objects.create(
                    owner=asistente, marca=datos.get('marca', ''),
                    modelo=datos.get('modelo', ''),
                    color=datos.get('color', ''))
        return None

    @staticmethod
    def _folio_preview():
        """El folio que se asignaría en el próximo ingreso."""
        refugio = refugio_actual()
        if refugio is None:
            return ''
        # El correlativo es global (ver Refugio.generar_folios), así que
        # el folio que se ve puede no ser el siguiente de esta edición.
        maximo = Registro.objects.aggregate(
            maximo=Max('numero_folio'))['maximo'] or 0
        numero = max(refugio.ultimo_folio, maximo) + 1
        ancho = refugio.ancho_folio or 3
        return f"{refugio.prefijo_folio}{numero:0{ancho}d}"


class ActualizarInscripcionesView(ShelterMixin, View):
    """
    Revisa el formulario de inscripción y trae lo que haya nuevo.

    La revisión la hace el modelo (`Refugio.actualizar`), que además deja
    anotada la ejecución en la bitácora. El gatillo queda distinguido:
    desde esta pantalla es manual; la tarea periódica la llama por su
    cuenta.

    La respuesta es distinta según quién pregunta: el JavaScript de la
    pantalla de ingreso pide JSON, y un botón de navegador (el del
    listado de actualizaciones) recibe una redirección con el mensaje.
    """

    def get(self, request):
        refugio = refugio_actual()
        if refugio is None:
            return JsonResponse({'error': 'No hay ningún refugio.'}, status=400)

        resultado = refugio.actualizar(gatillo='manual')
        log = getattr(resultado, 'log', None)

        datos = {
            'ok': not resultado.error,
            'error': resultado.error,
            'nuevas': resultado.nuevas,
            'filas': resultado.filas_en_la_hoja,
            'mensaje': resultado.resumen_corto(),
            'desglose': resultado.desglose(),
            # Las personas que no se pudieron importar, con su RUT tal
            # como lo escribieron: hay que corregirlas a mano.
            'sin_importar': [
                {'nombre': nombre, 'rut': valor}
                for nombre, valor in resultado.omitidas
            ],
            'repetidos': [
                {'rut': valor, 'personas': ', '.join(nombres)}
                for valor, nombres in resultado.repetidos
            ],
            # Qué la dejó en marcha y cuánto tarda: sirve para ver si la
            # revisión se está fallando o tardando más de lo debido.
            'gatillo': 'manual',
            'horario': resultado.log.horario.isoformat() if log else None,
            'duracion_ms': log.duracion_ms if log else 0,
            'log_id': log.pk if log else None,
        }

        if _es_json(request):
            return JsonResponse(datos)

        # Un botón de navegador: no hay a dónde volver con un JSON, así
        # que se avisa con un mensaje y se vuelve al listado.
        if resultado.error:
            messages.error(request, resultado.error)
        else:
            messages.success(request, resultado.resumen_corto())
        return redirect('refugio_actualizaciones')

    def post(self, request):
        return self.get(request)


def _es_json(request):
    """True si quien pregunta espera un JSON (y no una página)."""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return True
    accept = request.headers.get('Accept', '')
    return 'application/json' in accept


class EstadoActualizacionView(ShelterMixin, View):
    """
    El estado de la última revisión, sin bajar la hoja.

    La pantalla de ingreso lo consulta cada tanto para mostrar cómo va.
    Preguntar el estado es barato: leer la hoja, no.
    """

    def get(self, request):
        refugio = refugio_actual()
        if refugio is None:
            return JsonResponse({
                'hay_registro': False,
                'mensaje': 'No hay ningún refugio.',
            })

        log = refugio.actualizaciones.first()
        if log is None:
            return JsonResponse({
                'hay_registro': False,
                'exito': False,
                'mensaje': 'Todavía no se ha revisado la hoja.',
                'error': '',
                'nuevas': 0,
                'filas': 0,
                'horario': None,
                'gatillo': '',
                'duracion_ms': 0,
            })

        return JsonResponse({
            'hay_registro': True,
            'exito': log.exito,
            'mensaje': log.mensaje,
            'error': log.error,
            'nuevas': log.nuevas,
            'filas': log.filas,
            'horario': log.horario.isoformat(),
            'gatillo': log.gatillo,
            'duracion_ms': log.duracion_ms,
        })


class ActualizacionListView(ShelterMixin, ListView):
    """
    La bitácora de las revisiones.

    Es lo que permite ver si la revisión automática viene fallando: cada
    intento queda anotado con su hora, su gatillo y su resultado.
    """

    model = Actualizacion
    template_name = 'refugio/actualizaciones.html'
    context_object_name = 'actualizaciones'
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset()
        refugio = refugio_actual()
        if refugio:
            qs = qs.filter(refugio=refugio)
        if self.request.GET.get('estado') == 'errores':
            qs = qs.filter(exito=False)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['estado'] = self.request.GET.get('estado', '')
        ctx['refugio'] = refugio_actual()
        return ctx


class RegistroListView(ShelterMixin, ListView):
    """Listado de ingresos y salidas."""

    model = Registro
    template_name = 'refugio/registro_list.html'
    context_object_name = 'registros'
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'asistente', 'bicicleta', 'refugio')
        refugio = refugio_actual()
        if refugio:
            qs = qs.filter(refugio=refugio)
        estado = self.request.GET.get('estado', '')
        if estado == 'presentes':
            qs = qs.filter(hora_ingreso__isnull=False, hora_salida__isnull=True)
        elif estado == 'retirados':
            qs = qs.filter(hora_salida__isnull=False)
        elif estado == 'inscritos':
            qs = qs.filter(hora_ingreso__isnull=True)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                filtro_folio(q, '')
                | filtro_rut(q, 'asistente__')
                | Q(asistente__email__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['q'] = self.request.GET.get('q', '')
        ctx['estado'] = self.request.GET.get('estado', '')
        ctx['refugio'] = refugio_actual()
        return ctx


class RegistroDetailView(ShelterMixin, DetailView):
    """
    La ficha de una estancia.

    Es donde se verifica la informacion de la persona y su bicicleta, y
    desde donde se registra la salida. La salida no se registra desde la
    pantalla de ingreso: se busca el folio en la seccion de Registros, se
    comprueba que sea la persona correcta y se anota que se fue.
    """

    model = Registro
    template_name = 'refugio/registro_detail.html'
    context_object_name = 'registro'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['refugio'] = refugio_actual()
        ctx['abierto'] = (self.object.hora_ingreso is not None
                          and self.object.hora_salida is None)
        return ctx

    def post(self, request, pk=None):
        registro = self.get_object()
        if registro.hora_ingreso is None:
            messages.error(
                request,
                f"{registro.asistente} todavia no ingreso: no hay salida "
                "que registrar.")
            return redirect('refugio_registro_detail', pk=registro.pk)
        if registro.hora_salida is not None:
            messages.warning(
                request,
                f"La salida de {registro.asistente} ya estaba registrada.")
            return redirect('refugio_registro_detail', pk=registro.pk)

        registro.registrar_salida()
        messages.success(
            request,
            f"Salida registrada: {registro.asistente} ({registro.codigo}).")
        return redirect('refugio_registro_detail', pk=registro.pk)


class RefugioListView(SuperuserMixin, ListView):
    """Las ediciones del refugio y su configuración."""

    model = Refugio
    template_name = 'refugio/refugio_list.html'
    context_object_name = 'refugios'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['refugio_actual'] = refugio_actual()
        return ctx


class ImportarView(SuperuserMixin, View):
    """
    Importación desde la intranet.

    Es la misma lógica que el comando de management, para que el staff no
    tenga que entrar a la consola en la noche del evento.
    """

    template_name = 'refugio/importar.html'

    def get(self, request):
        return render(request, self.template_name, {
            'form': ImportarForm(),
            'refugio': refugio_actual(),
            'resultado': None,
        })

    def post(self, request):
        form = ImportarForm(request.POST)
        resultado = None
        if form.is_valid():
            try:
                resultado = importar_inscripciones(
                    form.cleaned_data['fuente'].strip(),
                    refugio=form.cleaned_data.get('refugio') or refugio_actual(),
                    dry_run=form.cleaned_data.get('dry_run', True),
                    # Sin "reprocesar toda la hoja", solo entran las filas
                    # que faltan: lo que ya está cargado no se toca.
                    solo_nuevas=not form.cleaned_data.get('todo', False))
            except FileNotFoundError:
                messages.error(request, "No se encontró ese archivo.")
            except Exception as exc:  # noqa: BLE001
                messages.error(request, f"No se pudo leer el archivo: {exc}")
            else:
                if form.cleaned_data.get('dry_run', True):
                    messages.info(
                        request, "Simulación terminada. Revisa el resumen.")
                else:
                    messages.success(
                        request, "Importación terminada. Revisa el resumen.")
        return render(request, self.template_name, {
            'form': form, 'refugio': refugio_actual(),
            'resultado': resultado})


# ----------------------------------------------------------------------
# Parte pública: el estado del refugio en /recursos/
# ----------------------------------------------------------------------

def estado_publico(request):
    """
    Estado del refugio en JSON.

    Es público a propósito: solo devuelve cifras agregadas, ningún dato
    personal. Un folio, un RUT o una hora exacta de entrada permitirían
    identificar a una persona, así que no se exponen.
    """
    refugio = (Refugio.objects.filter(publicar_en_vivo=True)
               .order_by('-anio').first())

    if refugio is None or refugio.modo_actualizacion == 'oculto':
        return JsonResponse({'activo': False})

    registros = Registro.objects.filter(refugio=refugio)
    datos = {
        'activo': True,
        'refugio': refugio.nombre,
        'modo': refugio.modo_actualizacion,
        'presentes': registros.filter(
            hora_ingreso__isnull=False,
            hora_salida__isnull=True).count(),
        'ingresados': registros.filter(hora_ingreso__isnull=False).count(),
        'salidos': registros.filter(hora_salida__isnull=False).count(),
        'actualizado_en': refugio.actualizado_en.isoformat()
        if refugio.actualizado_en else None,
        # 0 cupos significa que no hay una cantidad estimada: se publica
        # como null (sin límite), no como un cero.
        'cupos': refugio.cupos if refugio.cupos else None,
    }
    if refugio.mostrar_totales_inscritos:
        datos['inscritos'] = registros.count()
    if refugio.cupos:
        datos['ocupacion_pct'] = round(
            datos['presentes'] * 100 / refugio.cupos, 1)

    respuesta = JsonResponse(datos)
    # Sin caché: un contador viejo en el navegador o en un CDN es peor que
    # ningún dato.
    respuesta['Cache-Control'] = 'no-store'
    return respuesta


def estado_publico_html(request):
    """La tarjeta de ocupación que se muestra en /recursos/."""
    refugio = (Refugio.objects.filter(publicar_en_vivo=True)
               .order_by('-anio').first())
    contexto = {'refugio': refugio}
    if refugio and refugio.modo_actualizacion != 'oculto':
        registros = Registro.objects.filter(refugio=refugio)
        contexto.update({
            'presentes': registros.filter(
                hora_ingreso__isnull=False,
                hora_salida__isnull=True).count(),
            'ingresados': registros.filter(hora_ingreso__isnull=False).count(),
            'salidos': registros.filter(hora_salida__isnull=False).count(),
            'inscritos': registros.count(),
            'ocupacion_pct': refugio.ocupacion_pct,
        })
    return render(request, 'refugio/estado_publico.html', contexto)
