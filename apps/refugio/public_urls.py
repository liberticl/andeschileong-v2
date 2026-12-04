"""
Rutas públicas del Refugio Ciclista.

Se montan en /recursos/refugio/ y no requieren login: la tarjeta de
ocupación es pública a propósito, porque solo muestra cifras agregadas.
Ningún dato personal sale de aquí.
"""

from django.urls import path

from . import views

urlpatterns = [
    path('', views.estado_publico_html, name='refugio_estado'),
    path('estado/', views.estado_publico, name='refugio_estado_json'),
]
