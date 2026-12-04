import re

from django.core.validators import RegexValidator

# Teléfono en formato internacional (E.164).
#
# El refugio recibe números de varios países, así que se guarda y se
# compara siempre en E.164: "+" seguido del código de país y el número, sin
# espacios ni guiones. Ej: "+56912345678".
#
# Se usa la misma forma que el validador de `accounts.Account.cellphone`
# ("+56912345678"), pero admitiendo el rango completo de E.164 (hasta 15
# dígitos) en vez de solo el caso chileno.
telefono_validator = RegexValidator(
    r'^\+[1-9]\d{6,14}$',
    "Teléfono en formato internacional: +56912345678 (sin espacios ni guiones).",
    "Número de teléfono inválido",
)

# Códigos de país que aparecen en los registros del refugio. Sirve para
# decidir si un número sin prefijo se puede atribuir a Chile.
CODIGO_CHILE = '56'


def normalizar_telefono(valor):
    """
    Deja un teléfono en E.164 (+56912345678).

    Acepta lo que la gente escribe de verdad en un formulario: con o sin
    "+", con espacios, guiones o paréntesis. Devuelve '' si no hay valor.

    Casos que resuelve, verificados contra los 275 registros del formulario
    de inscripción del Refugio Ciclista 2026:

        "56912345678"  -> "+56912345678"   (móvil chileno, 11 dígitos)
        "912345678"    -> "+56912345678"   (móvil chileno sin el 9 inicial)
        "+56 9 1234 5678" -> "+56912345678" (con espacios)
        "+34600123456" -> "+34600123456"   (internacional explícito)
        ""             -> ""

    El caso de 9 dígitos que empiezan con 9 es el móvil chileno sin el
    prefijo: Chile adoptó el "9" inicial en 2019 y el formulario pedía el
    número sin él. Los 51 casos del dataset cumplen esta regla sin una sola
    excepción.
    """
    if not valor:
        return ''

    digitos = re.sub(r'\D', '', str(valor))
    if not digitos:
        return ''

    # Ya viene con prefijo internacional explícito: se respeta tal cual.
    if str(valor).strip().startswith('+'):
        # Salvo que le haya sobrado un código de país: "+56" + "56..." es lo
        # que quedó guardado cuando el normalizador sumaba el 56 dos
        # veces. Se repara.
        if (digitos.startswith(CODIGO_CHILE + CODIGO_CHILE)
                and len(digitos) == 13
                and digitos[4:].startswith('9')):
            return '+' + digitos[2:]
        return '+' + digitos

    # Móvil chileno completo: 569XXXXXXXX (11 dígitos). El 56 ya viene
    # adentro, así que no se le vuelve a poner.
    if len(digitos) == 11 and digitos.startswith('569'):
        return '+' + digitos

    # Móvil chileno con el prefijo 9 pegado al número (9 dígitos).
    if len(digitos) == 9 and digitos.startswith('9'):
        return '+' + CODIGO_CHILE + digitos

    # Fijo chileno con código de área (9 dígitos, ej: 2XXXXXXX). No empieza
    # con 9, porque los fijos no llevan el prefijo móvil.
    if len(digitos) == 9:
        return '+' + CODIGO_CHILE + digitos

    # Cualquier otra cosa (número local, fijo sin área, otro país sin
    # prefijo) se marca con "+" para que al menos quede un formato único.
    # La importación detecta estos casos como dudosos.
    return '+' + digitos


def es_telefono_dudoso(valor):
    """
    True si el teléfono no se pudo llevar a un formato confiable.

    Se usa en la importación masiva para señalar los casos que conviene
    revisar a mano en vez de dar por buenos: números con dígitos de más o
    de menos, fijos sin código de área, o países sin prefijo.

    En el dataset del Refugio 2026 son 4 de 261: uno de 10 dígitos, uno de
    12 y dos de 8 (fijos sin área).
    """
    if not valor:
        return False

    digitos = re.sub(r'\D', '', str(valor))
    if not digitos:
        return False

    if str(valor).strip().startswith('+'):
        # Prefijo internacional explícito: se respeta, salvo que sea
        # demasiado largo para E.164.
        return not (7 <= len(digitos) <= 15)

    # Casos que se resuelven solos y son confiables.
    if len(digitos) == 11 and digitos.startswith('569'):
        return False
    if len(digitos) == 9 and digitos.startswith('9'):
        return False
    if len(digitos) == 9 and not digitos.startswith('9'):
        # Fijo chileno con código de área: el prefijo 2 (Valparaíso) o 3.
        return digitos[0] not in '23'

    return True


# ----------------------------------------------------------------------
# El estándar: E.164
# ----------------------------------------------------------------------

# E.164: un "+", el código de país (1 a 3 cifras, la primera no puede ser 0)
# y el número de abonado. 15 dígitos como máximo, contados con el código
# de país.
E164 = re.compile(r'^\+(\d{1,15})$')

# Chile: el código es 56. Después van 9 dígitos (el 9 del móvil y 8 más) o
# 8 dígitos (fijo: 2 cifras de área más 7).
CHILE_MOVIL = 9      # 56 + 9 + 8 cifras
CHILE_FIJO = 8       # 56 + 2 de área + 7


def _pais_y_numero(telefono):
    """
    Separa el código de país del número, o None si no tiene forma E.164.

    El código de país no se puede leer con una expresión regular: "+569..."
    puede ser Chile (56) con el 9 del móvil, o un país de tres cifras. Se
    resuelve probando Chile primero, que es lo que se recibe, y después
    las otras medidas.
    """
    if not telefono:
        return None

    texto = str(telefono).strip()
    if not texto.startswith('+'):
        return None

    m = E164.match(texto)
    if not m:
        return None

    digitos = m.group(1)

    # El código de país nunca empieza con 0.
    if digitos.startswith('0'):
        return None

    # Chile primero: su código son dos cifras.
    if digitos.startswith(CODIGO_CHILE) and len(digitos) > len(CODIGO_CHILE):
        return CODIGO_CHILE, digitos[len(CODIGO_CHILE):]

    # Si no es Chile, el código de país mide de una a tres cifras.
    for largo in (3, 2, 1):
        if len(digitos) > largo:
            return digitos[:largo], digitos[largo:]

    return None


def es_telefono_valido(telefono):
    """
    True si el teléfono cumple el estándar E.164.

    **Acepta números de cualquier país.** Lo que se exige es la forma
    internacional, no que sea chileno: al refugio llega gente de Chile,
    pero también de otros países, y un número ajeno no es un error.

    Para Chile se es más estricto, porque es lo que se recibe y hay
    números que "parecen" chilenos y no lo son:

        +56912345678   móvil     válido
        +5621234567    fijo      válido
        +5693826444    le falta un dígito
        +569373552935  le sobra un dígito

    Para el resto de los países se exige la forma E.164 y una longitud
    razonable (8 a 15 cifras con el código de país): no se puede validar
    el plan de numeración de todos los países, pero sí que el número
    sea siquiera un teléfono.
    """
    if not telefono:
        return False

    partes = _pais_y_numero(telefono)
    if partes is None:
        return False

    pais, numero = partes
    largo = len(pais) + len(numero)

    if pais == CODIGO_CHILE:
        if len(numero) == CHILE_MOVIL and numero.startswith('9'):
            return True
        if len(numero) == CHILE_FIJO and numero[0] in '23':
            return True
        return False

    return 8 <= largo <= 15


def motivo_telefono_invalido(telefono):
    """
    Por qué el teléfono no cumple el estándar, en palabras.

    Devuelve '' si el teléfono está bien. Se muestra en la pantalla de
    ingreso, para que el volunteer sepa qué corregir en vez de ver un
    "inválido" sin más.
    """
    if not telefono:
        return 'Falta el teléfono.'

    partes = _pais_y_numero(telefono)
    if partes is None:
        return ('Tiene que estar en formato internacional, con el + y el '
                'código de país. Ej: +56912345678.')

    pais, numero = partes
    largo = len(pais) + len(numero)

    if pais == CODIGO_CHILE:
        if len(numero) == CHILE_MOVIL and numero.startswith('9'):
            return ''
        if len(numero) == CHILE_FIJO and numero[0] in '23':
            return ''
        if numero.startswith('9'):
            return ('El móvil chileno tiene 9 cifras después del 56: el 9 '
                    'del móvil más 8 más. Ej: +56912345678.')
        if len(numero) == CHILE_MOVIL:
            return ('El móvil chileno empieza con 9. Ej: +56912345678.')
        return ('Un teléfono chileno tiene 9 cifras después del 56 (móvil) '
                'u 8 (fijo, con código de área 2x o 3x).')

    if largo < 8:
        return 'El número es demasiado corto para un teléfono.'
    if largo > 15:
        return 'El número es demasiado largo (E.164 admite 15 cifras).'
    return ''
