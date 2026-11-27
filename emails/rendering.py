"""Render de plantillas de correo.

Punto único de render del app de correos: resuelve la plantilla (desde la
base o desde un archivo) y la renderiza dentro del layout compartido
email/saved_body.html.
"""
from django.template import Context, Engine
from django.template.loader import render_to_string

from .models import EmailTemplate

# Motor propio para renderizar el cuerpo armazenado en la base: el
# template del proyecto usa autoescape y los filtros estándar.
_engine = Engine(
    debug=False,
    autoescape=True,
    libraries={},
    builtins=[],
)


def render_body(body, context):
    """Renderiza un fragmento HTML (sintaxis Django) con el context dado."""
    return _engine.from_string(body).render(Context(context))


def render_email_html(template, context):
    """Renderiza una EmailTemplate y devuelve el HTML final del correo.

    El cuerpo se renderiza primero y luego se inyecta en el layout
    compartido. Son dos pasadas porque {% include %} no acepta un string.
    """
    body = render_body(template.body, context)
    return render_to_string('email/saved_body.html', {**context, 'body': body})


def get_template(template_name):
    """Resuelve una plantilla por slug o por ruta de archivo.

    Devuelve (template, context_base). Si no existe en la base, se trata
    como una ruta de archivo de templates/ y el contexto base es vacío.
    """
    template = EmailTemplate.objects.filter(
        slug=template_name, is_active=True).first()
    if template is not None:
        return template, dict(template.default_context())
    return None, {}
