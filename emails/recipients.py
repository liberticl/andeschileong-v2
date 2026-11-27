"""Parseo de listas de receptores en texto pegado.

Formato aceptado, uno por línea:
    correo@ejemplo.cl
    correo@ejemplo.cl, Nombre Apellido
    correo@ejemplo.cl<TAB>Nombre Apellido
"""


def parse_recipient_lines(text):
    """Convierte texto pegado en una lista de {'email', 'name'}.

    Devuelve (recipients, errors). Los duplicados se eliminan por
    correo, conservando el primer nombre visto.
    """
    recipients = []
    errors = []
    seen = set()

    for raw_line in (text or '').splitlines():
        line = raw_line.strip()
        if not line:
            continue

        name = ''
        if ',' in line:
            email, name = line.split(',', 1)
            email, name = email.strip(), name.strip()
        elif '\t' in line:
            email, name = line.split('\t', 1)
            email, name = email.strip(), name.strip()
        else:
            email = line

        if '@' not in email or email.startswith('@') or email.endswith('@'):
            errors.append(f'Correo inválido: {email}')
            continue

        key = email.lower()
        if key in seen:
            continue
        seen.add(key)
        recipients.append({'email': email, 'name': name})

    return recipients, errors


def recipients_to_text(recipients):
    """Vuelca una lista de receptores al formato de texto pegado."""
    lines = []
    for recipient in recipients or []:
        name = (recipient.get('name') or '').strip()
        email = (recipient.get('email') or '').strip()
        lines.append(f'{email}, {name}' if name else email)
    return '\n'.join(lines)
