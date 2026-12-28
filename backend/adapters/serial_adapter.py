"""USB-to-TTL wired UART using the same plain text line protocol as SPP."""
from dataclasses import dataclass
from .bluetooth_adapter import BluetoothAdapter, ClassicSppTransport
from ..exceptions import ValidationError

@dataclass
class SerialConfig:
    port: str
    baudrate: int=9600
    transport: str='spp'  # Existing pyserial transport protocol; no Bluetooth radio used.

    def validate(self) -> None:
        if not isinstance(self.port,str) or not self.port.strip():raise ValidationError('USB串口端口不能为空')
        if type(self.baudrate) is not int or self.baudrate<=0:raise ValidationError('波特率必须为正整数')

class WiredSerialTransport(ClassicSppTransport):
    def send(self, payload: bytes) -> None:
        """Reject incomplete writes; never publish an unsent target as success."""
        from ..exceptions import ConnectionError
        if not self.is_connected():
            raise ConnectionError('USB串口尚未连接')
        line = payload.rstrip(b'\r\n') + b'\r\n'
        try:
            written = self._serial.write(line)
            if written != len(line):
                raise ConnectionError(f'USB串口发送不完整：{written}/{len(line)} 字节')
            self._serial.flush()
        except ConnectionError:
            raise
        except Exception as exc:
            raise ConnectionError(f'USB串口发送失败：{exc}') from exc

    def connect(self,config: SerialConfig) -> None:
        from ..exceptions import ConnectionError
        config.validate()
        if self.is_connected():return
        try:
            self._serial=self._factory()(port=config.port,baudrate=config.baudrate,timeout=.2,write_timeout=1.)
        except Exception as exc:raise ConnectionError(f'USB串口打开失败：{exc}') from exc

class SerialAdapter(BluetoothAdapter):
    """Command transmission only; inherited position cache is not board feedback."""
    def home(self) -> None:
        self._require_connection()
        self._send('home')
        # Avoid FakeAdapter.home dispatching another outgoing set_all_axes frame.
        from .fake_adapter import FakeAdapter
        FakeAdapter.set_all_axes(self,{n:c.home_value for n,c in self._configs.items()})
