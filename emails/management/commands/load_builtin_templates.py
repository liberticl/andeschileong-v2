"""Siembra las plantillas de correo incluidas en el proyecto.

Los archivos de emails/builtins/ son la semilla inicial: se cargan en la
tabla de EmailTemplate para que el staff pueda usarlas desde el formulario
de envío y editarlas desde el admin o la intranet.

    python manage.py load_builtin_templates
    python manage.py load_builtin_templates --overwrite
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from emails.models import EmailTemplate

BUILTINS_DIR = Path(__file__).resolve().parents[2] / 'builtins'

# Metadatos de cada plantilla. Las variables que el formulario pide.
BUILTINS = {
    'libre': {
        'name': 'Texto libre',
        'description': (
            'Correo genérico: se escribe el asunto y el cuerpo a mano, '
            'sin variables.'
        ),
        'subject_default': '',
        'variables': [],
    },
    'refugio_ciclista': {
        'name': 'Refugio Ciclista',
        'description': (
            'Correo del Refugio Ciclista. Completar el año, el link de '
            'inscripción y, si cambian, los enlaces a las guías.'
        ),
        'subject_default': 'Refugio Ciclista',
        'variables': [
            {
                'name': 'year',
                'label': 'Año',
                'type': 'number',
                'required': True,
                'default': 2026,
            },
            {
                'name': 'registro_url',
                'label': 'Link de inscripción',
                'type': 'url',
                'required': True,
                'help_text': 'Formulario de inscripción previa.',
            },
            {
                'name': 'sitio_url',
                'label': 'Página del refugio en el sitio',
                'type': 'url',
                'default': 'https://andeschileong.cl/tags/refugio-ciclista/',
            },
            {
                'name': 'direccion',
                'label': 'Dirección',
                'type': 'text',
                'default': 'Avenida Argentina 747, Valparaíso',
            },
            {
                'name': 'mapa_url',
                'label': 'Link del mapa',
                'type': 'url',
                'default': 'https://maps.app.goo.gl/KJzHqVoCv2TMQaZP7',
            },
            {
                'name': 'guia_url',
                'label': 'Link de la guía de la ciudad',
                'type': 'url',
                'default': 'https://pindoor.cl/bicirefugio',
                'help_text': 'Lugares cercanos y rutas para la mañana.',
            },
            {
                'name': 'guia_desc',
                'label': 'Descripción de la guía',
                'type': 'textarea',
                'default': '',
                'help_text': 'Opcional. Si se deja vacío, va el texto por defecto.',
            },
            {
                'name': 'retorno_url',
                'label': 'Link de traslados y alojamiento',
                'type': 'url',
                'default': 'https://ontripchile.cbrain.cl/',
                'help_text': 'Opciones para volver a Santiago.',
            },
            {
                'name': 'retorno_desc',
                'label': 'Descripción de los traslados',
                'type': 'textarea',
                'default': '',
                'help_text': 'Opcional. Si se deja vacío, va el texto por defecto.',
            },
            {
                'name': 'servicios',
                'label': 'Servicios (uno por línea)',
                'type': 'lines',
                'default': [],
                'help_text': 'Opcional. Si se deja vacío, va la lista por defecto.',
            },
            {
                'name': 'reglamento',
                'label': 'Reglamento (uno por línea)',
                'type': 'lines',
                'default': [],
                'help_text': 'Opcional. Si se deja vacío, va la lista por defecto.',
            },
            {
                'name': 'nota',
                'label': 'Nota',
                'type': 'textarea',
                'default': '',
                'help_text': 'Opcional. Párrafo extra antes del botón.',
            },
        ],
    },
}


def _strip_leading_comment(body):
    """Quita el bloque {% comment %} inicial de un cuerpo semilla."""
    stripped = body.lstrip()
    if not stripped.startswith('{% comment %}'):
        return body
    end = stripped.find('{% endcomment %}')
    if end == -1:
        return body
    return stripped[end + len('{% endcomment %}'):].lstrip('\n')


class Command(BaseCommand):
    help = 'Carga las plantillas incluidas en emails/builtins/ en la base.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--overwrite',
            action='store_true',
            help=(
                'Sobrescribe el cuerpo de las plantillas que ya existen. '
                'Sin este flag, las ediciones hechas desde el admin o la '
                'intranet se conservan.'
            ),
        )

    def handle(self, *args, **options):
        overwrite = options['overwrite']

        for slug, meta in BUILTINS.items():
            body_path = BUILTINS_DIR / f'{slug}.html'
            if not body_path.exists():
                self.stderr.write(
                    self.style.ERROR(f'No se encontró {body_path}'))
                continue

            body = body_path.read_text(encoding='utf-8')
            # El comentario inicial del archivo es guía para quien lo lee en
            # el repo, no para quien edita la plantilla en la intranet.
            body = _strip_leading_comment(body)
            defaults = {
                'name': meta['name'],
                'description': meta['description'],
                'subject_default': meta['subject_default'],
                'variables': meta['variables'],
                'source_path': str(body_path.relative_to(Path.cwd()))
                if body_path.is_relative_to(Path.cwd()) else str(body_path),
                'is_active': True,
            }

            template, created = EmailTemplate.objects.get_or_create(
                slug=slug, defaults={**defaults, 'body': body})

            if created:
                self.stdout.write(self.style.SUCCESS(
                    f'Creada: {template.name} ({slug})'))
                continue

            if overwrite:
                for field, value in defaults.items():
                    setattr(template, field, value)
                template.body = body
                template.save()
                self.stdout.write(self.style.WARNING(
                    f'Sobrescrita: {template.name} ({slug})'))
            else:
                self.stdout.write(
                    f'Existente, sin cambios: {template.name} ({slug})')

        # Muestra el estado final para que el staff sepa qué hay.
        for template in EmailTemplate.objects.all():
            self.stdout.write(
                f'  - {template.slug}: {template.name} '
                f'({len(template.variable_names())} variables, '
                f'{"activa" if template.is_active else "inactiva"})')
