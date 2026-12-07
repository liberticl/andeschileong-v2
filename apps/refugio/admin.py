"""
Admin del Refugio Ciclista.

El staff ajusta desde acá la configuración del folio (prefijo, largo y
correlativo) y la de la publicación en tiempo real, sin tocar código.
"""

from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse

from .models import Actualizacion, Asistente, Bicicleta, Registro, Refugio


@admin.register(Refugio)
class RefugioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'anio', 'activo', 'prefijo_folio',
                    'ultimo_folio', 'cupos', 'modo_actualizacion',
                    'intervalo_actualizacion')
    list_filter = ('activo', 'anio', 'modo_actualizacion')
    search_fields = ('nombre', 'ciudad')
    fieldsets = (
        ('Edición', {
            'fields': ('nombre', 'anio', 'ciudad', 'direccion',
                       'fecha_inicio', 'fecha_fin', 'activo', 'cupos'),
        }),
        ('Folio', {
            'fields': ('prefijo_folio', 'ancho_folio', 'ultimo_folio'),
            'description': 'El folio se arma como prefijo-año-correlativo, '
                           'por ejemplo REF-2026-0042. El correlativo avanza '
                           'solo al registrar un ingreso; si se edita a mano, '
                           'hay que ajustarlo en consecuencia.',
        }),
        ('Inscripciones', {
            'fields': ('url_inscripciones', 'intervalo_actualizacion',
                       'ultima_actualizacion_en', 'ultima_actualizacion_ok',
                       'filas_revisadas', 'rut_sin_leger',
                       'rut_repetidos'),
            'description': 'La URL es la hoja de Google Sheets con el '
                           'formulario de inscripción: de ahí se lee el '
                           'listado. Tiene que estar compartida ("cualquier '
                           'persona con el link"), si no la revisión falla. '
                           'El intervalo es cada cuántos SEGUNDOS la tarea '
                           'automática revisa esa hoja (0 la desactiva). '
                           'Solo se usa con la PUBLICACIÓN EN TIEMPO REAL '
                           'encendida: esa es la bandera de que el refugio '
                           'se está operando. "Filas revisadas" es hasta '
                           'qué fila de la hoja se llegó: la revisión '
                           'parte de la siguiente y no toca las fichas '
                           'que ya existen. Cada revisión queda anotada '
                           'en la bitácora, con su hora y su resultado.',
        }),
        ('Publicación en tiempo real', {
            'fields': ('publicar_en_vivo', 'modo_actualizacion',
                       'actualizado_en', 'mostrar_totales_inscritos',
                       'mostrar_ultimo_registro'),
            'description': 'Define qué muestra la tarjeta pública de '
                           '/recursos/. En modo "En vivo" el contador se '
                           'refresca cada minuto; en "Manual" muestra el '
                           'último dato conocido con su hora; en "Oculto" '
                           'no se publica ninguna cifra.',
        }),
    )


@admin.register(Actualizacion)
class ActualizacionAdmin(admin.ModelAdmin):
    """La bitácora de las revisiones: solo se lee, no se edita."""

    list_display = ('horario', 'gatillo', 'exito', 'resultado_texto',
                    'filas', 'nuevas', 'duracion_texto', 'mensaje')
    list_filter = ('exito', 'gatillo')
    search_fields = ('mensaje', 'error', 'url')
    readonly_fields = ('refugio', 'gatillo', 'horario', 'exito', 'mensaje',
                       'error', 'filas', 'nuevas', 'duracion_ms', 'url')
    date_hierarchy = 'horario'
    list_per_page = 50

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Asistente)
class AsistenteAdmin(admin.ModelAdmin):
    list_display = ('nombre_completo', 'rut', 'email', 'phone',
                    'telefono_dudoso', 'bicicletas_count', 'ultima_edicion')
    list_filter = ('has_stayed_before', 'telefono_dudoso', 'ultima_edicion')
    search_fields = ('rut', 'email', 'first_name', 'last_name', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 50
    actions = ['importar_inscripciones_action']

    @admin.action(description='Importar inscripciones (Google Sheets o CSV)')
    def importar_inscripciones_action(self, request, queryset):
        """
        Lleva a la pantalla de importación.

        La fuente (el link de la hoja o la ruta al CSV) se pide ahí, en un
        formulario: en el admin no hay dónde escribirla, y meterla en la
        URL sería frágil. La importación es idempotente (por RUT), así
        que correrla de más no rompe nada.
        """
        messages.info(
            request,
            "Indica el link de la hoja de Google Sheets o la ruta al "
            "archivo CSV en el formulario de importación.")
        return redirect(reverse('refugio_importar'))


@admin.register(Bicicleta)
class BicicletaAdmin(admin.ModelAdmin):
    list_display = ('descripcion', 'owner', 'created_at')
    list_filter = ('marca',)
    search_fields = ('marca', 'modelo', 'color', 'owner__first_name',
                     'owner__last_name', 'owner__rut')
    raw_id_fields = ('owner',)
    list_per_page = 50


@admin.register(Registro)
class RegistroAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'asistente', 'bicicleta', 'refugio',
                    'hora_ingreso', 'hora_salida', 'etiqueta_estado')
    list_filter = ('refugio',)
    search_fields = ('codigo', 'asistente__rut', 'asistente__first_name',
                     'asistente__last_name')
    readonly_fields = ('codigo', 'created_at')
    list_per_page = 50
    date_hierarchy = 'hora_ingreso'
