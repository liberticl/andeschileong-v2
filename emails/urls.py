from django.urls import path
from . import views

urlpatterns = [
    path('intranet/correos/', views.email_logs, name='email_logs'),
    path('intranet/correos/nuevo/', views.compose_email, name='email_compose'),
    path('intranet/correos/vista-previa/',
         views.email_preview, name='email_preview'),
    path('intranet/correos/cuentas/',
         views.sender_accounts, name='email_sender_accounts'),
    path('intranet/correos/receptores/',
         views.recipient_lists, name='email_recipient_lists'),
    path('intranet/correos/receptores/nuevo/',
         views.recipient_list_edit, name='email_recipient_list_create'),
    path('intranet/correos/receptores/<int:pk>/',
         views.recipient_list_edit, name='email_recipient_list_edit'),
    path('intranet/correos/plantillas/',
         views.email_templates, name='email_templates'),
    path('intranet/correos/plantillas/nueva/',
         views.email_template_edit, name='email_template_create'),
    path('intranet/correos/plantillas/<int:pk>/',
         views.email_template_edit, name='email_template_edit'),
    path('intranet/correos/<uuid:batch_id>/',
         views.email_log_detail, name='email_log_detail'),
    path('intranet/correos/<uuid:batch_id>/reintentar/',
         views.email_retry_failed, name='email_retry_failed'),
]
