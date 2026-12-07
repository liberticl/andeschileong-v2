"""
Constantes del Refugio Ciclista.

Las opciones de "cómo se enteraste del refugio" se glean del formulario de
inscripción: cada edición usa un formulario distinto y las respuestas
varían. Se mapean a un conjunto estable para poder contarlas.
"""

# Cómo se enteró del refugio. Las variantes del formulario ("Un amigo(a)",
# "Había participación antes", "you tube", ...) se normalizan a estas.
REFERRAL = [
    ('instagram', 'Instagram'),
    ('facebook', 'Facebook'),
    ('amigo', 'Un amigo o familiar'),
    ('participacion_anterior', 'Había participado antes'),
    ('correo', 'Correo'),
    ('youtube', 'YouTube'),
    ('whatsapp', 'WhatsApp'),
    ('tiktok', 'TikTok'),
    ('web', 'Sitio web'),
    ('otro', 'Otro'),
]

# Mapa de las respuestas crudas del formulario a las opciones de arriba.
# La clave es el texto en minúsculas y sin espacios extra.
REFERRAL_MAPA = {
    'instagram': 'instagram',
    'facebook': 'facebook',
    'un amigo(a)': 'amigo',
    'un amigo': 'amigo',
    'amigo': 'amigo',
    'mi hermano': 'amigo',
    'había participación antes': 'participacion_anterior',
    'habia participacion antes': 'participacion_anterior',
    'participacion anterior': 'participacion_anterior',
    'correo': 'correo',
    'email': 'correo',
    'videos yt de personas que asistieron al evento': 'youtube',
    'you tube': 'youtube',
    'youtube': 'youtube',
    'grupo ciclista de whatsapp': 'whatsapp',
    'whatsapp': 'whatsapp',
    'tiktok': 'tiktok',
    'sitio web': 'web',
    'web': 'web',
    'otro': 'otro',
}

# Modo de actualización del contador público.
#
# 'minuto'  el contador se refresca solo cada 60 s (la noche del evento)
# 'manual'  muestra el último estado conocido, con la hora de esa medición
# 'oculto'  no publica cifras de ocupación
MODO_ACTUALIZACION = [
    ('minuto', 'En vivo (se actualiza cada minuto)'),
    ('manual', 'Manual (último dato conocido)'),
    ('oculto', 'Oculto (sin cifras)'),
]

# Qué disparó una revisión de las inscripciones.
#
# La revisión periódica la pide el servidor (la tarea de Celery); la manual
# la pide el staff, con el botón. En la bitácora queda anotado cuál fue,
# porque no es lo mismo: una revisión automática que falla cada minuto es un
# problema distinto de una importación a mano que salió mal.
GATILLO = [
    ('periodico', 'Periódica (tarea automática)'),
    ('manual', 'Manual (botón)'),
]

# Estado de una persona dentro del refugio. Es la lectura que necesita el
# volunteer: está dentro, se fue, o nunca llegó.
ESTADO = [
    ('presente', 'En refugio'),
    ('retirada', 'Retirada'),
    ('inscrito', 'Inscrito'),
    ('nuevo', 'Nuevo'),
]

# Columnas del formulario de inscripción, en el orden en que aparecen en
# el CSV de Google Sheets. Se usan para leer el archivo sin depender de la
# idioma de las preguntas.
#
# OJO: acá van los encabezados **tal como están en la hoja**, no como los
# muestra la app. Si se cambia "R.U.T. /DNI" por "RUT /DNI", la importación
# deja de encontrar la columna y no se lee ningún RUT.
COLUMNAS = {
    'timestamp': 'Marca temporal',
    'email': 'Dirección de correo electrónico',
    'ha_alojado_antes': '¿Has alojado en nuestro Bici-Refugio en años anteriores?',
    'referral': '¿Como te enteraste del Bici-Refugio?',
    'first_name': 'Nombres',
    'last_name': 'Apellidos',
    'phone': 'Número de teléfono',
    'rut': 'R.U.T. /DNI',
    'marca': '¿Qué marca es tu bicicleta?',
    'modelo': '¿Qué modelo es?',
    'color': '¿Qué Color(es) es?',
}
