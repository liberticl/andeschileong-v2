from django.contrib import admin

from .models import SenderAccount, EmailLog, EmailTemplate, RecipientList


@admin.register(SenderAccount)
class SenderAccountAdmin(admin.ModelAdmin):
    list_display = [
        'email', 'display_name', 'daily_limit',
        'is_active', 'created_at',
    ]
    list_filter = ['is_active']
    search_fields = ['email', 'display_name']


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    """Edición de las plantillas de correo.

    El cuerpo es HTML con sintaxis de plantilla Django ({{ variable }}).
    Para ver el resultado exacto, usar la vista previa del formulario
    de envío en la intranet.
    """
    list_display = [
        'name', 'slug', 'is_active', 'variable_count', 'updated_at',
    ]
    list_filter = ['is_active']
    search_fields = ['name', 'slug', 'description']
    prepopulated_fields = {'slug': ('name',)}

    @admin.display(description='Variables')
    def variable_count(self, obj):
        return len(obj.variable_names())


@admin.register(RecipientList)
class RecipientListAdmin(admin.ModelAdmin):
    list_display = ['name', 'recipient_count', 'updated_at']
    search_fields = ['name', 'description']

    @admin.display(description='Receptores')
    def recipient_count(self, obj):
        return obj.recipient_count


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = [
        'recipient_email', 'recipient_name', 'subject',
        'status', 'batch_label', 'sender_account',
        'sent_at', 'created_at',
    ]
    list_filter = ['status', 'created_at']
    search_fields = [
        'recipient_email', 'recipient_name', 'subject', 'batch_label']
    readonly_fields = [
        'batch_id', 'recipient_email', 'recipient_name', 'subject',
        'message_body', 'template_name', 'template_context', 'status',
        'sender_account', 'sent_by', 'sent_at', 'error_message', 'created_at',
    ]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
