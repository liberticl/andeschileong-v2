"""
Cliente S3 del bucket de archivos.

La configuración viene del entorno (ver `settings.py`):

    AWS_STORAGE_BUCKET_NAME   nombre del bucket
    AWS_S3_ENDPOINT_URL        endpoint S3 (Tigris en Railway, emulador local)
    AWS_S3_REGION_NAME         región (sjc en Railway, us-east-1 en el emulador)
    AWS_S3_ADDRESSING_STYLE    virtual-host (Railway) o path (emulador local)

`AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY` los toma boto3 del entorno por su cuenta.

La misma configuracion sirve para el bucket de verdad y para uno de prueba, por eso
nada de esto esta cableado a mano.
"""

import threading

import boto3
from botocore.config import Config
from django.conf import settings

_lock = threading.Lock()
_cliente = None


def hay_bucket():
    """True si hay un bucket configurado."""
    return bool(settings.BUCKET_NAME)


def get_client():
    """Cliente S3 perezoso (se crea una sola vez por proceso)."""
    global _cliente
    if _cliente is None:
        with _lock:
            if _cliente is None:
                _cliente = boto3.client(
                    's3',
                    endpoint_url=settings.BUCKET_ENDPOINT or None,
                    region_name=settings.BUCKET_REGION,
                    config=Config(
                        signature_version='s3v4',
                        s3={'addressing_style': settings.BUCKET_ADDRESSING_STYLE},
                        retries={'max_attempts': 3, 'mode': 'standard'},
                    ),
                )
    return _cliente
