"""
Proxy del contenido del bucket.

El sitio (Hugo) y la intranet (Django) referencian los archivos con direcciones
estables (`/img/...`, `/docs/...`). Esas direcciones no pueden ser URLs firmadas
al bucket, porque el HTML de Hugo queda horneado en el build y una URL firmada
expira. La solucion es que Django haga de proxy: pide el objeto al bucket (con la
firma SigV4) y lo transmite.

Ventajas de este camino frente a servir la URL firmada:

- La direccion del sitio no cambia y no caduca.
- El bucket sigue privado (solo el servidor puede leerlo).
- Se puede revalidar con ETag: el navegador recibe un 304 sin volver a bajar el archivo.

Detalles que no son opcionales:

- La ruta que entrega Django ya viene decodificada (`%C3%ADndice3.jpeg` llega como
  `índice3.jpeg`), y la clave del bucket esta en UTF-8. boto3 se encarga de
  percent-encodear la clave al armar la peticion.
- Se respeta `Range`: sin esto los PDF no se pueden buscar ni los videos rebobinar.
"""

import logging
import mimetypes

from botocore.exceptions import ClientError
from django.conf import settings
from django.http import Http404, HttpResponseNotModified, StreamingHttpResponse

from .client import get_client, hay_bucket

logger = logging.getLogger(__name__)

# Prefijo publico del sitio -> prefijo de claves en el bucket
PREFIJOS = {
    'img': 'site/img',
    'docs': 'site/docs',
    'estudios': 'site/estudios',
}

# El contenido cambia poco (las fotos de las actividades son historicas), pero puede
# cambiar sin aviso, asi que la cache del navegador es de un dia y despues revalida
# con el ETag.
CACHE = 'public, max-age=86400'

TAMANO_BLOQUE = 64 * 1024

CODIGOS_NO_ENCONTRADO = ('NoSuchKey', '404', 'NotFound')
CODIGOS_NO_MODIFICADO = ('304', 'NotModified')


def _tipo(ruta, por_defecto):
    tipo, _ = mimetypes.guess_type(ruta)
    return tipo or por_defecto or 'application/octet-stream'


def _iterar(cuerpo):
    """Entrega el cuerpo por trozos y cierra la conexion con el bucket."""
    try:
        while True:
            trozo = cuerpo.read(TAMANO_BLOQUE)
            if not trozo:
                break
            yield trozo
    finally:
        cuerpo.close()


def archivo(request, prefijo, ruta):
    """Sirve un archivo del bucket."""
    if not hay_bucket():
        raise Http404('El bucket no esta configurado')

    destino = PREFIJOS.get(prefijo)
    if destino is None:
        raise Http404

    # La ruta ya viene decodificada. Se niegan los recorridos hacia arriba y las
    # rutas vacias, por si algun dia el proxy queda expuesto.
    partes = ruta.split('/')
    if not ruta or '..' in partes or ruta.startswith('/') or '\x00' in ruta:
        raise Http404

    clave = f'{destino}/{ruta}'

    params = {}
    rango = request.headers.get('Range')
    if rango:
        params['Range'] = rango
    etag = request.headers.get('If-None-Match')
    if etag:
        params['IfNoneMatch'] = etag

    try:
        respuesta = get_client().get_object(
            Bucket=settings.BUCKET_NAME, Key=clave, **params)
    except ClientError as exc:
        codigo = exc.response.get('Error', {}).get('Code', '')
        if codigo in CODIGOS_NO_MODIFICADO:
            return HttpResponseNotModified()
        if codigo in CODIGOS_NO_ENCONTRADO:
            raise Http404(f'No existe {clave}')
        logger.error('Error del bucket al pedir %s: %s', clave, exc)
        raise Http404(f'No se pudo leer {clave}')

    cuerpo = respuesta['Body']
    estado = respuesta.get('ResponseMetadata', {}).get('HTTPStatusCode', 200)

    contenido = StreamingHttpResponse(_iterar(cuerpo), status=estado)
    contenido['Content-Type'] = _tipo(ruta, respuesta.get('ContentType'))
    contenido['Content-Length'] = respuesta.get('ContentLength', 0)
    contenido['Cache-Control'] = CACHE
    contenido['Accept-Ranges'] = 'bytes'
    contenido['X-Content-Type-Options'] = 'nosniff'
    if respuesta.get('ETag'):
        contenido['ETag'] = respuesta['ETag']
    if respuesta.get('LastModified'):
        contenido['Last-Modified'] = respuesta['LastModified']
    if respuesta.get('ContentRange'):
        contenido['Content-Range'] = respuesta['ContentRange']

    return contenido
