"""
Direcciones del contenido del bucket.

Se montan en la raiz del proyecto (`/img/...`) porque asi son las que ya usan los
templates de Hugo, los .md de las actividades y las plantillas de la intranet.
"""

from django.urls import path

from . import views

urlpatterns = [
    path('img/<path:ruta>', views.archivo, {'prefijo': 'img'}, name='archivo_img'),
    path('docs/<path:ruta>', views.archivo, {'prefijo': 'docs'}, name='archivo_docs'),
    path('estudios/<path:ruta>', views.archivo, {'prefijo': 'estudios'},
         name='archivo_estudios'),
]
