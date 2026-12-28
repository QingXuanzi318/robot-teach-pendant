"""Plain text UART command encoder; transport appends CRLF."""
from typing import Any
from .exceptions import ValidationError
from .models import AXES, number

BOOLEAN_AXES = {'J2', 'J5', 'J6'}

def encode_command(command: str, **payload: Any) -> bytes:
    fields = {'set_axis': {'axis', 'value'}, 'set_all_axes': {'values'},
              'set_speed': {'percent'}, 'home': set()}
    if command not in fields or set(payload) != fields[command]:
        raise ValidationError('Unknown driver command or invalid command fields')
    if command == 'set_axis':
        axis, value = payload['axis'], payload['value']
        if not isinstance(axis, str) or axis not in AXES:
            raise ValidationError('Driver axis must be J1–J6')
        if axis in BOOLEAN_AXES:
            if not isinstance(value, (bool, int, float)) or value not in (0, 1):
                raise ValidationError('Boolean driver axis requires 0 or 1')
            return f'{axis}={int(value)}'.encode('ascii')
        number(value)
        return f'{axis}={value:g}'.encode('ascii')
    if command == 'set_all_axes':
        values = payload['values']
        if not isinstance(values, dict) or set(values) != set(AXES):
            raise ValidationError('values must be a complete six-axis dictionary')
        return b'\r\n'.join(encode_command('set_axis', axis=n, value=values[n]) for n in AXES)
    if command == 'set_speed':
        value = payload['percent']
        number(value)
        if not 0 <= value <= 100:
            raise ValidationError('Speed must be within 0–100 percent')
        return f'SPEED={value:g}'.encode('ascii')
    return b'HOME'
