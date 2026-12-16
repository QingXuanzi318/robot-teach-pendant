import json
from backend.adapters.serial_adapter import SerialAdapter, SerialConfig, WiredSerialTransport

class Port:
    is_open=True
    def __init__(self):self.frames=[]
    def write(self,data):self.frames.append(data);return len(data)
    def flush(self):pass
    def close(self):self.is_open=False

def test_wired_serial_frames_and_baudrate():
    port=Port();settings={}
    def factory(**kw):settings.update(kw);return port
    a=SerialAdapter('teach_pendant/station/station_manifest.json',SerialConfig('COM_TEST',115200),WiredSerialTransport(factory))
    a.connect();a.set_axis('J1',10);a.set_speed(50);a.home();a.disconnect()
    assert settings['baudrate']==115200
    assert [json.loads(x) for x in port.frames]==[{'cmd':'set_axis','axis':'J1','value':10},{'cmd':'set_speed','percent':50},{'cmd':'home'}]
    assert all(x.endswith(b'\r\n') for x in port.frames)
