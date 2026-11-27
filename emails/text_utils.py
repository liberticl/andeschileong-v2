"""Utilidades compartidas para el envío de correos."""
import html
import re

from django.utils.html import strip_tags

# Bloques <style> y <script>: su contenido no es texto para el lector y
# Django's strip_tags() no lo elimina (solo quita las etiquetas).
_BLOCKS_RE = re.compile(
    r'<(style|script)\b[^>]*>.*?</\1\s*>',
    re.IGNORECASE | re.DOTALL,
)


def html_to_text(html_content):
    """Convierte un correo HTML a texto plano legible.

    A diferencia de strip_tags(), descarta el contenido de los bloques
    <style> y <script> (que de otro modo aparecería como CSS suelto) y
    decodifica las entidades HTML, para que no queden literals como
    &nbsp; o &#9679; en el cuerpo del correo.
    """
    return html.unescape(strip_tags(_BLOCKS_RE.sub('', html_content)))
