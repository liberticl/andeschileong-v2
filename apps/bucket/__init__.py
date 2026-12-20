"""
Bucket de archivos del sitio (S3-compatible).

Sirve el contenido que vive en el bucket de Railway a través del sitio, con
direcciones estables (`/img/...`, `/docs/...`) en vez de URLs firmadas que expiran.

El bucket es privado: cada peticion se firma con SigV4 contra el endpoint S3.
"""

default_app_config = 'apps.bucket.apps.BucketConfig'
