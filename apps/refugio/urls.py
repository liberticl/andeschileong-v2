from django.urls import path

from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='refugio_dashboard'),
    path('registro/', views.RegistroCreateView.as_view(),
         name='refugio_registro_create'),
    path('registros/', views.RegistroListView.as_view(),
         name='refugio_registro_list'),
    path('registros/<int:pk>/', views.RegistroDetailView.as_view(),
         name='refugio_registro_detail'),
    path('asistentes/', views.AsistenteListView.as_view(),
         name='refugio_asistente_list'),
    path('asistentes/nuevo/', views.AsistenteCreateView.as_view(),
         name='refugio_asistente_create'),
    path('asistentes/<int:pk>/', views.AsistenteDetailView.as_view(),
         name='refugio_asistente_detail'),
    path('refugios/', views.RefugioListView.as_view(),
         name='refugio_refugio_list'),
    path('importar/', views.ImportarView.as_view(),
         name='refugio_importar'),
    path('actualizar/', views.ActualizarInscripcionesView.as_view(),
         name='refugio_actualizar'),
    path('estado-actualizacion/', views.EstadoActualizacionView.as_view(),
         name='refugio_estado_actualizacion'),
    path('actualizaciones/', views.ActualizacionListView.as_view(),
         name='refugio_actualizaciones'),
]
