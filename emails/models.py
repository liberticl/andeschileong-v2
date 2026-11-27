import re
import uuid
from django.core.exceptions import ValidationError
from django.db import models
from django.conf import settings

# El slug admite solo minúsculas, números y guiones bajos. El staff
# escribe "Refugio Ciclista" y el sistema lo normaliza.
SLUG_RE = re.compile(r'^[a-z0-9_]+$')


def validate_slug(value):
    if not SLUG_RE.match(value or ''):
        raise ValidationError(
            'Use solo minúsculas, números y guiones bajos.',
            params={'value': value},
        )


class EmailTemplate(models.Model):
    """
        Plantilla de correo reutilizable para envíos masivos.

        El cuerpo (body) es un fragmento HTML con sintaxis de plantilla
        Django ({{ variable }}), que se renderiza dentro del layout
        compartido email/saved_body.html.

        'variables' declara los campos que el formulario de envío pide
        al staff. Cada entrada es un diccionario:
            {
              'name': 'year',
              'label': 'Año',
              'type': 'number',   # text | textarea | number | url | lines
              'required': True,
              'default': 2026,
              'help_text': 'Opcional',
            }
    """

    VARIABLE_TYPES = [
        ('text', 'Texto'),
        ('textarea', 'Texto largo'),
        ('number', 'Número'),
        ('url', 'Enlace'),
        ('lines', 'Lista (uno por línea)'),
    ]

    name = models.CharField(
        max_length=150, verbose_name="Nombre",
        help_text="Nombre visible para el staff, ej: Refugio Ciclista 2026")
    slug = models.SlugField(
        max_length=150, unique=True, verbose_name="Identificador",
        help_text="Se usa en la URL y para referenciar la plantilla",
        validators=[validate_slug])
    description = models.TextField(
        verbose_name="Descripción", blank=True,
        help_text="Cuándo usar esta plantilla")
    subject_default = models.CharField(
        max_length=500, verbose_name="Asunto sugerido",
        help_text="Asunto prellenado en el formulario de envío")
    body = models.TextField(
        verbose_name="Cuerpo",
        help_text="HTML con sintaxis de plantilla Django ({{ variable }})")
    variables = models.JSONField(
        default=list, blank=True, verbose_name="Variables",
        help_text="Declaración de los campos que pide el formulario")
    source_path = models.CharField(
        max_length=300, blank=True, verbose_name="Archivo de origen",
        help_text="Archivo del que se sembró la plantilla (solo informativo)")
    is_active = models.BooleanField(
        default=True, verbose_name="Activa",
        help_text="Si aparece disponible en el formulario de envío")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Plantilla de correo"
        verbose_name_plural = "Plantillas de correo"
        ordering = ['name']

    def __str__(self):
        return self.name

    def variable_names(self):
        return [v.get('name') for v in (self.variables or []) if v.get('name')]

    def default_context(self):
        """Valores por defecto declarados en 'variables'."""
        context = {}
        for variable in (self.variables or []):
            name = variable.get('name')
            if not name:
                continue
            if 'default' in variable:
                context[name] = variable['default']
        return context


class RecipientList(models.Model):
    """
        Listado de receptores reutilizable entre envíos.

        'recipients' es una lista de diccionarios {'email': ..., 'name': ...}.
        Los nombres se conservan aunque hoy el saludo sea genérico: sirven
        para segmentar y para informes.
    """

    name = models.CharField(
        max_length=200, unique=True, verbose_name="Nombre",
        help_text="Ej: Ciclistas Lo Vásquez 2026")
    description = models.TextField(verbose_name="Descripción", blank=True)
    recipients = models.JSONField(
        default=list, blank=True, verbose_name="Receptores",
        help_text="Lista de {'email': ..., 'name': ...}")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Listado de receptores"
        verbose_name_plural = "Listados de receptores"
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def recipient_count(self):
        return len(self.recipients or [])


class SenderAccount(models.Model):
    email = models.EmailField(
        unique=True, verbose_name="Correo del remitente",
        help_text="Cuenta Gmail para envío (ej: noreply@andeschileong.cl)")
    display_name = models.CharField(
        max_length=100, verbose_name="Nombre visible",
        help_text="Nombre que aparece como remitente")
    daily_limit = models.IntegerField(
        default=10000, verbose_name="Límite diario",
        help_text="Máximo de correos por día (10000 para smtp-relay)")
    is_active = models.BooleanField(
        default=True, verbose_name="Activa",
        help_text="Si está habilitada para envío")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cuenta remitente"
        verbose_name_plural = "Cuentas remitentes"
        ordering = ['-is_active', 'email']

    def __str__(self):
        return f"{self.display_name} <{self.email}>"

    def sent_today(self):
        from django.utils import timezone
        today = timezone.now().date()
        return EmailLog.objects.filter(
            sender_account=self,
            status='sent',
            sent_at__date=today
        ).count()

    def remaining_today(self):
        return max(0, self.daily_limit - self.sent_today())


class EmailLog(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pendiente'),
        ('sent', 'Enviado'),
        ('failed', 'Fallido'),
    ]

    batch_id = models.UUIDField(
        default=uuid.uuid4, db_index=True, verbose_name="ID de lote")
    batch_label = models.CharField(
        max_length=200, blank=True, verbose_name="Etiqueta del lote",
        help_text="Nombre descriptivo (ej: Boletín julio 2026)")
    recipient_email = models.EmailField(
        db_index=True, verbose_name="Correo destinatario")
    recipient_name = models.CharField(
        max_length=200, blank=True, verbose_name="Nombre destinatario")
    subject = models.CharField(
        max_length=500, verbose_name="Asunto")
    message_body = models.TextField(
        blank=True, default='', verbose_name="Cuerpo del mensaje",
        help_text="HTML del correo (se renderiza con |safe)")
    template_name = models.CharField(
        max_length=100, verbose_name="Template utilizado")
    template_context = models.JSONField(
        default=dict, blank=True, verbose_name="Variables del template",
        help_text="Valores usados al renderizar la plantilla")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending',
        db_index=True, verbose_name="Estado")
    sender_account = models.ForeignKey(
        SenderAccount, on_delete=models.SET_NULL,
        null=True, blank=True, verbose_name="Cuenta remitente")
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, verbose_name="Enviado por")
    sent_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Fecha de envío")
    error_message = models.TextField(
        blank=True, verbose_name="Mensaje de error")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Log de correo"
        verbose_name_plural = "Logs de correos"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['batch_id', 'status']),
            models.Index(fields=['status', 'created_at']),
        ]

    def __str__(self):
        return f"{self.recipient_email} - {self.get_status_display()}"
