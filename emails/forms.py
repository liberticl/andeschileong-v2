from django import forms
from accounts.models import Account, Organization

from .models import EmailTemplate, RecipientList
from .recipients import parse_recipient_lines


class ComposeEmailForm(forms.Form):
    RECIPIENTS_CHOICES = [
        ('individual', 'Usuarios específicos'),
        ('all_active', 'Todos los usuarios activos'),
        ('organization', 'Usuarios de una organización'),
        ('custom_list', 'Lista de correos (no usuarios)'),
        ('saved_list', 'Listado de receptores guardado'),
    ]

    recipients_type = forms.ChoiceField(
        choices=RECIPIENTS_CHOICES,
        label='Destinatarios',
        widget=forms.Select(attrs={
            'class': 'mc-select',
            'id': 'recipients-type',
        }))

    users = forms.ModelMultipleChoiceField(
        queryset=Account.objects.filter(is_active=True).order_by('email'),
        required=False,
        label='Seleccionar usuarios',
        widget=forms.SelectMultiple(attrs={
            'class': 'mc-select',
            'size': '8',
        }))

    organization = forms.ModelChoiceField(
        queryset=Organization.objects.filter(is_active=True).order_by('name'),
        required=False,
        label='Organización',
        widget=forms.Select(attrs={
            'class': 'mc-select',
        }))

    custom_emails = forms.CharField(
        required=False,
        label='Lista de correos',
        widget=forms.Textarea(attrs={
            'class': 'mc-textarea',
            'rows': 7,
            'placeholder': 'Un correo por línea.\nOpcionalmente: correo@ejemplo.com, Nombre Apellido',
        }),
        help_text='Un correo por línea. Opcionalmente separar nombre con coma.')

    recipient_list = forms.ModelChoiceField(
        queryset=RecipientList.objects.all().order_by('name'),
        required=False,
        label='Listado guardado',
        widget=forms.Select(attrs={
            'class': 'mc-select',
        }),
        help_text='Listado de receptores creado previamente.')

    batch_label = forms.CharField(
        max_length=200,
        label='Nombre del lote',
        widget=forms.TextInput(attrs={
            'class': 'mc-input',
            'placeholder': 'Ej: Boletín julio 2026, Invitación evento...',
        }),
        help_text='Nombre descriptivo para identificar este envío en el historial.')

    template = forms.ChoiceField(
        required=False,
        label='Plantilla',
        choices=[],
        widget=forms.Select(attrs={
            'class': 'mc-select',
            'id': 'template-select',
        }),
        help_text='Elige "Texto libre" para escribir todo a mano.')

    subject = forms.CharField(
        max_length=500,
        label='Asunto',
        widget=forms.TextInput(attrs={
            'class': 'mc-input',
            'id': 'subject',
        }))

    message = forms.CharField(
        required=False,
        label='Mensaje',
        widget=forms.Textarea(attrs={
            'class': 'mc-textarea',
            'rows': 10,
            'id': 'message',
        }),
        help_text='Cuerpo del correo. Se enviará como HTML. Solo para la plantilla "Texto libre".')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.all_templates = list(
            EmailTemplate.objects.filter(is_active=True).order_by('name'))
        self.fields['template'].choices = [
            (t.slug, t.name) for t in self.all_templates]

        # La plantilla elegida. Al postear viene en los datos. Sin datos
        # (GET), se parte con 'libre' si existe, para que el formulario
        # de texto libre sea el punto de partida.
        slug = None
        if self.is_bound:
            slug = self.data.get('template')
        else:
            slug = 'libre' if any(
                t.slug == 'libre' for t in self.all_templates) else None

        # El select y el estado interno deben coincidir: si no, el staff
        # veria una plantilla seleccionada y el render usaria otra.
        if slug:
            self.initial['template'] = slug

        self.selected_slug = slug
        self.selected_template = next(
            (t for t in self.all_templates if t.slug == slug), None)

        # Se crean los campos de TODAS las plantillas para que el staff
        # pueda cambiar de plantilla en el dropdown sin recargar la
        # pagina. Cada campo lleva el slug como prefijo para que dos
        # plantillas puedan usar el mismo nombre de variable.
        self._add_variable_fields()

    def _add_variable_fields(self):
        """Agrega un campo del form por cada variable de cada plantilla."""
        for template in self.all_templates:
            for variable in template.variables or []:
                name = variable.get('name')
                if not name:
                    continue

                field_name = self.field_name(template.slug, name)
                if field_name in self.fields:
                    continue

                field_type = variable.get('type', 'text')
                default = variable.get('default', '')
                label = variable.get('label') or name

                # Un default de lista se muestra como texto (uno por
                # linea) en los campos de tipo 'lines'.
                if isinstance(default, (list, tuple)):
                    default = '\n'.join(str(item) for item in default)

                if field_type == 'textarea':
                    widget = forms.Textarea(attrs={
                        'class': 'mc-textarea', 'rows': 4})
                elif field_type == 'lines':
                    widget = forms.Textarea(attrs={
                        'class': 'mc-textarea', 'rows': 5})
                elif field_type == 'number':
                    widget = forms.TextInput(attrs={
                        'class': 'mc-input', 'type': 'number'})
                elif field_type == 'url':
                    widget = forms.TextInput(attrs={
                        'class': 'mc-input', 'type': 'url'})
                else:
                    widget = forms.TextInput(attrs={'class': 'mc-input'})

                # El campo no se marca como required en el form: la
                # obligatoriedad se valida en clean() segun la plantilla
                # elegida, porque los campos de las otras plantillas
                # estan ocultos.
                self.fields[field_name] = forms.CharField(
                    required=False,
                    label=label,
                    initial=default,
                    widget=widget,
                )

    @staticmethod
    def field_name(slug, variable_name):
        """Nombre interno del campo para una variable de una plantilla."""
        return f'{slug}__{variable_name}'

    @property
    def template_variable_groups(self):
        """Grupos de variables por plantilla, para renderizarlos.

        Cada grupo: {'slug', 'name', 'variables': [{'field', 'label',
        'help_text'}]}.
        """
        groups = []
        for template in self.all_templates:
            variables = []
            for variable in template.variables or []:
                name = variable.get('name')
                if not name:
                    continue
                field_name = self.field_name(template.slug, name)
                if field_name not in self.fields:
                    continue
                variables.append({
                    'field': self[field_name],
                    'label': variable.get('label') or name,
                    'help_text': variable.get('help_text', ''),
                })
            if variables:
                groups.append({
                    'slug': template.slug,
                    'name': template.name,
                    'variables': variables,
                })
        return groups

    def clean_custom_emails(self):
        data = self.cleaned_data.get('custom_emails', '')
        if self.data.get('recipients_type') != 'custom_list':
            return data
        if not data.strip():
            raise forms.ValidationError('Ingresa al menos un correo electrónico.')

        recipients, errors = parse_recipient_lines(data)
        if errors:
            raise forms.ValidationError(errors)
        if not recipients:
            raise forms.ValidationError('Ingresa al menos un correo electrónico.')
        return recipients

    def clean(self):
        cleaned_data = super().clean()
        recipients_type = cleaned_data.get('recipients_type')

        if recipients_type == 'individual':
            if not cleaned_data.get('users'):
                raise forms.ValidationError('Selecciona al menos un usuario.')
        elif recipients_type == 'organization':
            if not cleaned_data.get('organization'):
                raise forms.ValidationError('Selecciona una organización.')
        elif recipients_type == 'custom_list':
            if not cleaned_data.get('custom_emails'):
                raise forms.ValidationError('Ingresa la lista de correos.')
        elif recipients_type == 'saved_list':
            if not cleaned_data.get('recipient_list'):
                raise forms.ValidationError('Selecciona un listado guardado.')

        # El mensaje solo se exige para la plantilla de texto libre o
        # cuando no hay plantilla.
        template = self.selected_template
        if template is None or template.slug == 'libre':
            if not (cleaned_data.get('message') or '').strip():
                raise forms.ValidationError('Escribe el mensaje del correo.')
            if not (cleaned_data.get('subject') or '').strip():
                raise forms.ValidationError('Escribe el asunto del correo.')

        # Las variables obligatorias se validan segun la plantilla elegida:
        # los campos de las demas plantillas estan ocultos.
        if template is not None:
            for variable in template.variables or []:
                name = variable.get('name')
                if not name or not variable.get('required'):
                    continue
                field_name = self.field_name(template.slug, name)
                value = cleaned_data.get(field_name)
                if value is None or not str(value).strip():
                    self.add_error(
                        field_name,
                        f'Este campo es obligatorio para la plantilla '
                        f'"{template.name}".')

        return cleaned_data

    def get_template_context(self):
        """Variables a pasar al template, en el formato que espera el cuerpo.

        Lee los valores enviados, no los validados: la vista previa debe
        reflejar lo que el staff está escribiendo aunque el formulario
        todavía tenga errores (por ejemplo, aún no eligió destinatarios).
        Lo que no se envió se completa con el valor por defecto de la
        plantilla.

        Las de tipo 'lines' se convierten en listas de strings; el resto
        se pasan como texto.
        """
        context = {}
        template = self.selected_template
        if template is None:
            return context

        defaults = template.default_context()

        for variable in template.variables or []:
            name = variable.get('name')
            if not name:
                continue

            field_name = self.field_name(template.slug, name)
            value = self.data.get(field_name)

            if value is None or (isinstance(value, str) and not value.strip()):
                # Sin valor escrito: se usa el de la plantilla.
                if name not in defaults:
                    continue
                value = defaults[name]
                if isinstance(value, (list, tuple)):
                    value = ', '.join(str(item) for item in value)

            if variable.get('type') == 'lines':
                if isinstance(value, (list, tuple)):
                    context[name] = [str(item).strip() for item in value if str(item).strip()]
                else:
                    context[name] = [
                        line.strip() for line in str(value).splitlines()
                        if line.strip()
                    ]
            else:
                context[name] = value
        return context

    def get_recipients(self):
        recipients_type = self.cleaned_data['recipients_type']
        results = []

        if recipients_type == 'individual':
            for user in self.cleaned_data['users']:
                results.append({
                    'email': user.email,
                    'name': user.get_fullname(),
                })

        elif recipients_type == 'all_active':
            for user in Account.objects.filter(is_active=True):
                results.append({
                    'email': user.email,
                    'name': user.get_fullname(),
                })

        elif recipients_type == 'organization':
            org = self.cleaned_data['organization']
            for user in org.users.filter(is_active=True):
                results.append({
                    'email': user.email,
                    'name': user.get_fullname(),
                })

        elif recipients_type == 'custom_list':
            results = self.cleaned_data['custom_emails']

        elif recipients_type == 'saved_list':
            results = self.cleaned_data['recipient_list'].recipients or []

        return results


class RecipientListForm(forms.ModelForm):
    """Alta y edición de listados de receptores."""

    recipients_text = forms.CharField(
        required=False,
        label='Receptores',
        widget=forms.Textarea(attrs={
            'class': 'mc-textarea',
            'rows': 12,
            'placeholder': 'Un correo por línea.\nOpcionalmente: correo@ejemplo.cl, Nombre Apellido',
        }),
        help_text=(
            'Un correo por línea. Opcionalmente separar el nombre con coma '
            'o tabulador.'
        ),
    )

    class Meta:
        model = RecipientList
        fields = ['name', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = kwargs.get('instance')
        if instance is not None and not self.is_bound:
            from .recipients import recipients_to_text
            self.initial['recipients_text'] = recipients_to_text(
                instance.recipients)

    def clean_recipients_text(self):
        text = self.cleaned_data.get('recipients_text', '')
        if not text.strip():
            raise forms.ValidationError('Ingresa al menos un correo electrónico.')

        recipients, errors = parse_recipient_lines(text)
        if errors:
            raise forms.ValidationError(errors)
        if not recipients:
            raise forms.ValidationError('Ingresa al menos un correo electrónico.')
        return recipients

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.recipients = self.cleaned_data['recipients_text']
        if commit:
            instance.save()
        return instance
