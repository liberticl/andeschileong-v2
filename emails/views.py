import json
import logging
import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.db.models import Count, Min, Q
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.utils import timezone

from .models import EmailLog, EmailTemplate, RecipientList, SenderAccount
from .forms import ComposeEmailForm, RecipientListForm
from .rendering import render_email_html
from .tasks import send_batch_task, retry_failed_batch


logger = logging.getLogger(__name__)


def staff_required(u):
    return u.is_active and u.is_staff


@user_passes_test(staff_required, login_url='/login/')
def compose_email(request):
    if request.method == 'POST':
        form = ComposeEmailForm(request.POST)
        if form.is_valid():
            recipients = form.get_recipients()
            batch_id = uuid.uuid4()
            batch_label = form.cleaned_data['batch_label']
            subject = form.cleaned_data['subject']
            message_body = form.cleaned_data.get('message', '')

            template = form.selected_template
            if template is not None:
                template_name = template.slug
                template_context = form.get_template_context()
            else:
                # Sin plantilla: se usa el cuerpo escrito a mano.
                template_name = 'email/generic.html'
                template_context = {}

            logs = []
            for r in recipients:
                logs.append(EmailLog(
                    batch_id=batch_id,
                    batch_label=batch_label,
                    recipient_email=r['email'],
                    recipient_name=r.get('name', ''),
                    subject=subject,
                    message_body=message_body,
                    template_name=template_name,
                    template_context=template_context,
                    status='pending',
                    sent_by=request.user,
                ))

            EmailLog.objects.bulk_create(logs)

            send_batch_task.delay(str(batch_id))

            count = len(logs)
            messages.success(
                request,
                f'Se programaron {count} correos en el lote '
                f'"{batch_label}". El envío está en progreso.')
            return redirect('email_logs')
    else:
        form = ComposeEmailForm()

    return render(request, 'emails/compose.html', {
        'form': form,
        'templates': EmailTemplate.objects.filter(is_active=True).order_by('name'),
        'template_meta': json.dumps({
            t.slug: {
                'subject': t.subject_default,
                'description': t.description,
            }
            for t in EmailTemplate.objects.filter(is_active=True)
        }, ensure_ascii=False),
    })


@user_passes_test(staff_required, login_url='/login/')
def email_preview(request):
    """Renderiza la plantilla elegida con las variables del formulario.

    Devuelve el HTML final para mostrarlo en un iframe. Es el mismo
    render que usa el envío, así que la vista previa es exacta.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido'}, status=405)

    form = ComposeEmailForm(request.POST)
    template = form.selected_template

    if template is None:
        return JsonResponse({'error': 'Plantilla no encontrada'}, status=400)

    subject = request.POST.get('subject', '') or template.subject_default
    context = {
        'subject': subject,
        'message': request.POST.get('message', ''),
    }
    context.update(form.get_template_context() if form.is_valid()
                   else template.default_context())

    try:
        html = render_email_html(template, context)
    except Exception:
        logger.exception('Error renderizando la vista previa del correo')
        return JsonResponse(
            {'error': 'No se pudo renderizar la plantilla.'}, status=400)

    return JsonResponse({'html': html})


@user_passes_test(staff_required, login_url='/login/')
def recipient_lists(request):
    """Listado de receptores guardados."""
    lists = RecipientList.objects.all().order_by('name')
    return render(request, 'emails/recipient_lists.html', {'lists': lists})


@user_passes_test(staff_required, login_url='/login/')
def recipient_list_edit(request, pk=None):
    """Alta o edición de un listado de receptores."""
    instance = RecipientList.objects.filter(pk=pk).first() if pk else None

    if request.method == 'POST':
        form = RecipientListForm(request.POST, instance=instance)
        if form.is_valid():
            recipient_list = form.save()
            messages.success(
                request,
                f'Listado "{recipient_list.name}" guardado con '
                f'{recipient_list.recipient_count} receptores.')
            return redirect('email_recipient_lists')
    else:
        form = RecipientListForm(instance=instance)

    return render(request, 'emails/recipient_list_edit.html', {
        'form': form,
        'instance': instance,
    })


@user_passes_test(staff_required, login_url='/login/')
def email_logs(request):
    batches = (
        EmailLog.objects
        .values('batch_id')
        .annotate(
            batch_label=Min('batch_label'),
            sent_by_email=Min('sent_by__email'),
            fecha=Min('created_at'),
            total=Count('id'),
            sent=Count('id', filter=Q(status='sent')),
            failed=Count('id', filter=Q(status='failed')),
            pending=Count('id', filter=Q(status='pending')),
        )
        .order_by('-fecha')
    )

    return render(request, 'emails/log_list.html', {'batches': batches})


@user_passes_test(staff_required, login_url='/login/')
def email_log_detail(request, batch_id):
    logs = EmailLog.objects.filter(batch_id=batch_id).order_by('created_at')

    stats = logs.aggregate(
        total=Count('id'),
        sent=Count('id', filter=Q(status='sent')),
        failed=Count('id', filter=Q(status='failed')),
        pending=Count('id', filter=Q(status='pending')),
    )

    batch_label = logs.first().batch_label if logs.exists() else ''
    first_log = logs.first()
    preview_subject = first_log.subject if first_log else ''
    preview_body = first_log.message_body if first_log else ''
    if first_log:
        try:
            # str(): render_to_string devuelve SafeString y el filtro
            # |escape lo dejaría sin escapar, rompiendo el srcdoc.
            context = {
                'subject': first_log.subject,
                'message': first_log.message_body,
            }
            context.update(first_log.template_context or {})
            template = EmailTemplate.objects.filter(
                slug=first_log.template_name).first()

            if template is not None:
                preview_html = str(render_email_html(template, context))
            else:
                preview_html = str(render_to_string(
                    first_log.template_name or 'email/generic.html',
                    context,
                ))
        except Exception:
            logger.exception(
                "Preview email falló para batch %s (template=%r); "
                "usando message_body como fallback",
                batch_id, first_log.template_name,
            )
            preview_html = first_log.message_body or ''
    else:
        preview_html = ''

    return render(request, 'emails/log_detail.html', {
        'logs': logs,
        'stats': stats,
        'batch_id': batch_id,
        'batch_label': batch_label,
        'preview_html': preview_html,
        'preview_body': preview_body,
        'preview_subject': preview_subject,
    })


@user_passes_test(staff_required, login_url='/login/')
def email_retry_failed(request, batch_id):
    if request.method == 'POST':
        retry_failed_batch.delay(str(batch_id))
        messages.success(
            request,
            'Reintentando envíos fallidos. '
            'El proceso comenzará en breve.')
    return redirect('email_log_detail', batch_id=batch_id)


@user_passes_test(staff_required, login_url='/login/')
def sender_accounts(request):
    accounts = SenderAccount.objects.all()
    return render(request, 'emails/sender_accounts.html', {
        'accounts': accounts,
    })
