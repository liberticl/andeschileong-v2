from django import forms

from .models import SLUG_RE, EmailTemplate

# Tipos que el editor de variables ofrece al staff.
VARIABLE_TYPES = [
    ('text', 'Texto'),
    ('textarea', 'Texto largo'),
    ('number', 'Número'),
    ('url', 'Enlace'),
    ('lines', 'Lista (uno por línea)'),
]

_TYPE_BY_LABEL = {label: value for value, label in VARIABLE_TYPES}


def variables_to_text(variables):
    """Vuelca las variables a un formato de una línea por variable.

    Formato: nombre | etiqueta | tipo | * | valor por defecto
    El asterisco marca la variable como obligatoria.
    """
    lines = []
    for variable in variables or []:
        name = (variable.get('name') or '').strip()
        if not name:
            continue
        label = (variable.get('label') or name).strip()
        type_value = variable.get('type', 'text')
        type_label = dict(VARIABLE_TYPES).get(type_value, 'Texto')
        required = '*' if variable.get('required') else ''
        default = variable.get('default', '')
        if isinstance(default, (list, tuple)):
            default = ', '.join(str(item) for item in default)
        default = '' if default is None else str(default)
        lines.append(f'{name} | {label} | {type_label} | {required} | {default}')
    return '\n'.join(lines)


def parse_variables(text):
    """Interpreta el formato de una línea por variable.

    Devuelve (variables, errors). Las líneas vacías se ignoran y las que
    no tienen al menos nombre y etiqueta se reportan como error.
    """
    variables = []
    errors = []

    for number, raw_line in enumerate((text or '').splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        parts = [part.strip() for part in line.split('|')]
        name = parts[0] if parts else ''
        label = parts[1] if len(parts) > 1 else ''
        type_label = parts[2] if len(parts) > 2 else ''
        required = parts[3] if len(parts) > 3 else ''
        default = parts[4] if len(parts) > 4 else ''

        if not name:
            errors.append(f'Línea {number}: falta el nombre de la variable.')
            continue
        if not label:
            errors.append(
                f'Línea {number}: "{name}" no tiene etiqueta.')
            continue

        type_value = _TYPE_BY_LABEL.get(type_label)
        if type_value is None:
            type_value = 'text'
            if type_label:
                errors.append(
                    f'Línea {number}: tipo "{type_label}" desconocido, '
                    f'se usó "Texto".')

        variable = {
            'name': name,
            'label': label,
            'type': type_value,
            'required': required == '*',
        }
        if default:
            if type_value == 'lines':
                variable['default'] = [
                    item.strip() for item in default.split(',')
                    if item.strip()
                ]
            elif type_value == 'number':
                variable['default'] = default
            else:
                variable['default'] = default

        variables.append(variable)

    return variables, errors


class EmailTemplateForm(forms.ModelForm):
    """Edición de una plantilla de correo desde la intranet."""

    # Se declara explícitamente para no heredar los validadores del
    # modelo: el slug se normaliza en clean_slug(), que corre después.
    slug = forms.CharField(
        max_length=150,
        label='Identificador',
        help_text='Se usa para identificarla. Ej: refugio_ciclista',
    )

    variables_text = forms.CharField(
        required=False,
        label='Datos que pide la plantilla',
        widget=forms.Textarea(attrs={
            'class': 'mc-textarea',
            'rows': 6,
            'placeholder': 'year | Año | Número | * | 2026',
        }),
        help_text=(
            'Una variable por línea: nombre | etiqueta | tipo | * si es '
            'obligatoria | valor por defecto. Tipos: Texto, Texto largo, '
            'Número, Enlace, Lista (uno por línea).'
        ),
    )

    class Meta:
        model = EmailTemplate
        fields = ['name', 'slug', 'description', 'subject_default', 'body']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'mc-input'}),
            'description': forms.Textarea(attrs={
                'class': 'mc-textarea', 'rows': 3}),
            'subject_default': forms.TextInput(attrs={'class': 'mc-input'}),
            'body': forms.Textarea(attrs={
                'class': 'mc-textarea',
                'rows': 18,
                'style': 'font-family: monospace; font-size: 0.82rem;',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = kwargs.get('instance')
        if instance is not None and not self.is_bound:
            self.initial['variables_text'] = variables_to_text(
                instance.variables)

    def clean_slug(self):
        slug = self.cleaned_data.get('slug', '').strip()
        if not slug:
            raise forms.ValidationError('El identificador no puede estar vacío.')

        # Slug legible: minúsculas, números y guiones bajos. El staff
        # escribe "Refugio Ciclista" y esto lo deja "refugio_ciclista".
        slug = slug.lower().replace(' ', '_').replace('-', '_')
        slug = ''.join(ch for ch in slug if ch.isalnum() or ch == '_')

        if not slug:
            raise forms.ValidationError(
                'El identificador no puede quedar vacío. Usa letras o números.')
        if not SLUG_RE.match(slug):
            raise forms.ValidationError(
                'Usa solo minúsculas, números y guiones bajos.')

        return slug

    def clean_variables_text(self):
        text = self.cleaned_data.get('variables_text', '')
        variables, errors = parse_variables(text)
        if errors:
            raise forms.ValidationError(errors)
        return variables

    def clean_body(self):
        body = self.cleaned_data.get('body', '')
        if not body.strip():
            raise forms.ValidationError('El cuerpo del correo no puede estar vacío.')
        return body

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.variables = self.cleaned_data['variables_text']
        if commit:
            instance.save()
        return instance
