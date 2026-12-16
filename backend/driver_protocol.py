"""Six-driver UART V1 command encoder, independent of UI and serial libraries.

Values are logical axis units from the active manifest, never PWM pulse widths.
The board firmware must implement this protocol before hardware operation.
"""
import json
from typing import Any

from .exceptions import ValidationError
from .models import AXES, axes, number


def encode_command(command: str, **payload: Any) -> bytes:
    """Validate a command and return UTF-8 JSON (transport appends CRLF).

Mechanical limits remain the adapter/manifest's responsibility. No implicit
conversion to servo pins, angles, steps or transmission ratios is performed.
"""
    fields = {
        'set_axis': {'axis', 'value'},
        'set_all_axes': {'values'},
        'set_speed': {'percent'},
        'home': set(),
    }
    if command not in fields or set(payload) != fields[command]:
        raise ValidationError('Unknown driver command or invalid command fields')
    if command == 'set_axis':
        if not isinstance(payload['axis'], str) or payload['axis'] not in AXES:
            raise ValidationError('Driver axis must be J1–J6')
        number(payload['value'])
    elif command == 'set_all_axes':
        if not isinstance(payload['values'], dict):
            raise ValidationError('values must be a complete six-axis dictionary')
        axes(payload['values'])
    elif command == 'set_speed':
        number(payload['percent'])
        if not 0 <= payload['percent'] <= 100:
            raise ValidationError('Speed must be within 0–100 percent')
    return json.dumps({'cmd': command, **payload}, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')
