"""
Formularios del Refugio Ciclista.

El teléfono se normaliza a formato internacional (E.164) y es obligatorio
cuando la persona se registra en el refugio: puede haber venido vacío del
formulario de inscripción previa, pero en la puerta del recinto hay que
poder avisarle cuando su bicicleta esté lista.

El modelo acepta el teléfono vacío (para los 14 asistentes del formulario de
2026 que no lo entregaron); la obligatoriedad vive en el formulario, que es
donde se pide.
"""

from django import forms
from django.core.exceptions import ValidationError

from .models import Asistente, Bicicleta, Refugio
from .validators import (es_telefono_dudoso, es_telefono_valido,
                         motivo_telefono_invalido, normalizar_telefono)


def _estilo_campos(formulario):
    """
    Le pone a los campos la clase del sistema visual (`mc-input`).

    Sin esto, los inputs salen con el tamaño y el relleno del navegador:
    son los campos chicos de las capturas, con la letra menuda. El módulo
    usa el sistema compartido, así que los campos tienen que llevar su
    clase.

    Los botones de radio y las casillas quedan aparte: tienen su propio
    estilo (`.mc-bici__opciones` y `.mc-check`).
    """
    for campo in formulario.fields.values():
        widget = campo.widget
        if isinstance(widget, (forms.CheckboxInput,
                               forms.CheckboxSelectMultiple,
                               forms.RadioSelect)):
            continue
        clases = widget.attrs.get('class', '').split()
        if 'mc-input' not in clases:
            clases.append('mc-input')
        widget.attrs['class'] = ' '.join(clases).strip()


class TelefonoField(forms.CharField):
    """
    Campo de teléfono que normaliza a E.164.

    Acepta lo que la persona escriba (+56 9 1234 5678, 56912345678,
    912345678) y lo guarda como +56912345678.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('max_length', 20)
        kwargs.setdefault('required', True)
        kwargs.setdefault(
            'label', 'Teléfono')
        kwargs.setdefault(
            'help_text', 'Formato internacional. Ej: +56912345678.')
        kwargs.setdefault('error_messages', {
            'required': 'El teléfono es obligatorio: sin él no se '
                        'puede avisar cuando la bicicleta esté lista.',
        })
        super().__init__(*args, **kwargs)

    def clean(self, value):
        valor = super().clean(value)
        if not valor:
            return valor
        normalizado = normalizar_telefono(valor)
        if not normalizado:
            raise ValidationError("No se pudo leer el teléfono.")
        # El teléfono tiene que cumplir el estándar E.164. Se aceptan
        # números de cualquier país: lo que se exige es la forma
        # internacional, no que sean chilenos.
        if not es_telefono_valido(normalizado):
            raise ValidationError(motivo_telefono_invalido(normalizado))
        # Queda anotado si el número se ve raro, para revisarlo después.
        self.dudoso = es_telefono_dudoso(valor)
        return normalizado


class AsistenteForm(forms.ModelForm):
    """
    Alta o edición de la ficha de una persona.

    `phone` es obligatorio: el registro en el refugio exige poder avisar.
    """

    class Meta:
        model = Asistente
        fields = ['first_name', 'last_name', 'rut', 'email', 'phone',
                  'has_stayed_before', 'referral_source']
        labels = {
            'first_name': 'Nombres',
            'last_name': 'Apellidos',
            'rut': 'RUT / DNI',
            'email': 'Correo electrónico',
            'has_stayed_before': 'Ya ha alojado en el refugio antes',
            'referral_source': '¿Cómo se enteró del refugio?',
        }
        error_messages = {
            'first_name': {'required': 'Los nombres son obligatorios.'},
            'last_name': {'required': 'Los apellidos son obligatorios.'},
            'rut': {'required': 'El RUT es obligatorio: es la clave '
                                'de la persona.'},
            'email': {'required': 'El correo es obligatorio.'},
        }

    phone = TelefonoField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_campos(self)
        # Al dar de alta una persona, el teléfono viene prellenado con el
        # prefijo de Chile: la persona solo tiene que escribir el número.
        if not self.instance.pk and not self.initial.get('phone'):
            self.initial['phone'] = '+569'
        # Para saber si el teléfono cambió: si no cambió, se conserva la
        # marca de "dudoso" que le puso la importación.
        self._telefono_original = (
            self.instance.phone if self.instance.pk else None)

    def save(self, commit=True):
        instancia = super().save(commit=False)
        # El campo de teléfono deja anotado si el número quedó dudoso. Ojo:
        # lo guarda el campo, no el formulario.
        #
        # Se recalcula siempre: si alguien está en la pantalla de ingreso
        # y el número está a la vista, lo que hizo fue confirmarlo. La
        # marca de "dudoso" servía para avisar de que el número llegó
        # desde el formulario de una forma que no se pudo verificar.
        campo = self.fields.get('phone')
        if campo is not None and hasattr(campo, 'dudoso'):
            instancia.telefono_dudoso = campo.dudoso
        if commit:
            instancia.save()
        return instancia

    def clean_rut(self):
        from .import_service import normalizar_rut

        valor = self.cleaned_data.get('rut')
        if not valor:
            raise ValidationError("El RUT es obligatorio.")
        normalizado = normalizar_rut(valor)
        if not normalizado:
            raise ValidationError(
                "No se pudo leer el RUT Formato: 17095128-K.")
        ya_existe = Asistente.objects.filter(rut=normalizado)
        if self.instance.pk:
            ya_existe = ya_existe.exclude(pk=self.instance.pk)
        if ya_existe.exists():
            raise ValidationError(
                f"Ya existe una ficha con el RUT {normalizado}.")
        return normalizado

    def clean_email(self):
        valor = self.cleaned_data.get('email', '').strip().lower()
        ya_existe = Asistente.objects.filter(email=valor)
        if self.instance.pk:
            ya_existe = ya_existe.exclude(pk=self.instance.pk)
        if ya_existe.exists():
            raise ValidationError("Ese correo ya está en otra ficha.")
        return valor


class BicicletaForm(forms.ModelForm):
    """Alta de una bicicleta a una persona."""

    class Meta:
        model = Bicicleta
        fields = ['marca', 'modelo', 'color']
        labels = {
            'marca': 'Marca',
            'modelo': 'Modelo',
            'color': 'Color',
        }
        widgets = {
            'marca': forms.TextInput(attrs={'placeholder': 'Specialized'}),
            'modelo': forms.TextInput(attrs={'placeholder': 'Tarmac'}),
            'color': forms.TextInput(attrs={'placeholder': 'Gris con negro'}),
        }
        error_messages = {
            'marca': {'required': 'La marca de la bicicleta es obligatoria.'},
            'modelo': {'required': 'El modelo de la bicicleta es obligatorio.'},
            'color': {'required': 'El color de la bicicleta es obligatorio.'},
        }

    def __init__(self, *args, **kwargs):
        # `requerida=True` cuando la bicicleta es nueva: en ese caso los
        # tres datos son obligatorios.
        self.requerida = kwargs.pop('requerida', False)
        super().__init__(*args, **kwargs)
        _estilo_campos(self)
        if self.requerida:
            for campo in self.fields.values():
                campo.required = True


class BicicletaRadio(forms.RadioSelect):
    """
    El radio de las bicicletas, con los datos de cada una.

    La pantalla de ingreso muestra la bicicleta elegida en el mismo
    formato que los datos de la persona (marca, modelo, color). Para
    eso el navegador necesita tener esos datos, y viajan en los
    atributos `data-*` de cada opción.
    """

    # Los datos los pone el formulario, que es quien sabe qué
    # bicicletas tiene la persona.
    datos_bicicletas = None

    def create_option(self, name, value, label, selected, index,
                      subindex=None, attrs=None):
        opcion = super().create_option(name, value, label, selected, index,
                                       subindex=subindex, attrs=attrs)
        datos = (self.datos_bicicletas or {}).get(value, {})
        opcion['attrs']['data-marca'] = datos.get('marca', '')
        opcion['attrs']['data-modelo'] = datos.get('modelo', '')
        opcion['attrs']['data-color'] = datos.get('color', '')
        return opcion


class RegistroForm(forms.Form):
    """
    El ingreso de una persona con su bicicleta.

    La bicicleta se elige de las que ya tiene la persona, o se marca
    "otra" para escribir una. Se muestra como una lista de opciones (radio)
    y no como un desplegable: el desplegable escondía la información y
    obligaba a abrirlo para ver qué bicicletas tenía la persona.
    """

    OPCION_NUEVA = 'nueva'

    bicicleta = forms.ChoiceField(
        label='Bicicleta',
        choices=[],
        widget=BicicletaRadio,
        help_text='Elige una de las que ya tiene o escribe una nueva.',
        error_messages={
            'required': 'Falta elegir la bicicleta de la persona.',
        })

    def __init__(self, *args, **kwargs):
        asistente = kwargs.pop('asistente', None)
        super().__init__(*args, **kwargs)
        opciones = []
        # Los datos de cada bicicleta viajan con la opción: el panel de
        # la bicicleta elegida se arma en el navegador.
        datos = {}
        if asistente is not None:
            for b in asistente.bicicletas.all():
                opciones.append(
                    (str(b.pk), b.descripcion_completa or f"Bicicleta {b.pk}"))
                datos[str(b.pk)] = {
                    'marca': b.marca,
                    'modelo': b.modelo,
                    'color': b.color,
                }
        opciones.append((self.OPCION_NUEVA, 'Otra bicicleta (escribir)'))
        datos[self.OPCION_NUEVA] = {'marca': '', 'modelo': '', 'color': ''}
        self.fields['bicicleta'].choices = opciones
        self.fields['bicicleta'].widget.datos_bicicletas = datos

        # Se preselecciona cuando no hay nada que decidir: si la persona
        # tiene una sola bicicleta, esa es; si no tiene ninguna, la que
        # hay que escribir. Con dos o más, no se preselecciona ninguna:
        # la elección es del volunteer y el registro se guarda mal si se
        # deja la primera de adorno.
        if not self.is_bound:
            if len(opciones) == 1:
                # Solo la opción de escribir una nueva.
                self.initial['bicicleta'] = self.OPCION_NUEVA
            elif len(opciones) == 2:
                # Una sola bicicleta: esa es.
                self.initial['bicicleta'] = opciones[0][0]


class SalidaForm(forms.Form):
    """Registro de salida: se busca por folio."""

    codigo = forms.CharField(
        label='Folio',
        max_length=32,
        help_text='El folio que se entregó al ingresar. Ej: REF-2026-0042.',
        widget=forms.TextInput(attrs={'placeholder': 'REF-2026-0042',
                                      'autocomplete': 'off'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_campos(self)


class ImportarForm(forms.Form):
    """
    Importación desde el admin.

    Mismos parámetros que el comando de management, para que el staff no
    tenga que entrar a la consola en la noche del evento.
    """

    fuente = forms.CharField(
        label='Link de Google Sheets o ruta al CSV',
        max_length=500,
        help_text='El link de la hoja de inscripción, o la ruta a un '
                  'archivo CSV en el servidor.')
    refugio = forms.ModelChoiceField(
        label='Refugio destino',
        queryset=Refugio.objects.all(),
        required=False,
        help_text='Si lo dejas vacío, se usa el refugio activo más reciente.')
    dry_run = forms.BooleanField(
        label='Simular sin escribir nada',
        required=False,
        initial=True,
        help_text='Cuenta qué haría la importación sin tocar la base.')
    todo = forms.BooleanField(
        label='Reprocesar toda la hoja',
        required=False,
        initial=False,
        help_text='Sin esto solo se importan las filas que faltan: las '
                  'que ya se revisaron no se vuelven a escribir. Con esto '
                  'se lee la hoja entera y se actualizan las fichas que '
                  'ya existen.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_campos(self)
        # El refugio por defecto es el activo más reciente.
        if not self.initial.get('refugio'):
            activo = Refugio.objects.filter(activo=True).order_by('-anio').first()
            if activo:
                self.initial['refugio'] = activo.pk
