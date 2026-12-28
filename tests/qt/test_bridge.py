import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import time
import pytest
pytest.importorskip('PySide6')
import main
from PySide6.QtWidgets import QApplication
from backend.manifest import load_manifest
from backend.adapters.fake_adapter import FakeAdapter
from backend.robot_controller import RobotController
from teach_pendant.integration.qt_controller_bridge import QtControllerBridge
from teach_pendant.ui.main_window import MainWindow
from teach_pendant.ui.mock_controller import MockController

@pytest.fixture(scope='module')
def app():return QApplication.instance() or QApplication([])

def wait(app,predicate):
    end=time.monotonic()+3
    while time.monotonic()<end:
        app.processEvents()
        if predicate():return
        time.sleep(.01)
    assert predicate()

@pytest.fixture
def fake(app):
    path='config/ui_demo_manifest.json';m=load_manifest(path)
    c=RobotController(FakeAdapter(m),path);b=QtControllerBridge(c,m)
    c.connect();wait(app,c.is_connected)
    w=MainWindow(mock_controller=b);w.show()
    yield w,b,c
    w.close();b.close()

def test_fake_mapping_refresh_and_units(app,fake):
    w,b,c=fake
    assert not isinstance(b,MockController)
    assert w.joint_panel.rows['J2'].spec['max']==420
    for axis in ('J5','J6'):assert w.joint_panel.rows[axis].discrete
    for axis,value in [('J1',30),('J2',285),('J3',20),('J4',-20),('J5',55),('J6',55)]:b.set_joint(axis,value)
    wait(app,lambda:c.get_state().axis_values['J2']==285)
    wait(app,lambda:w.robot_view.joints['J2']==285)
    b.nudge_joint('J2',1,2);wait(app,lambda:c.get_state().axis_values['J2']==287)
    b.set_speed(0);wait(app,lambda:w.joint_panel.speed_value.text()=='0.0%' or w.joint_panel.speed_value.text()=='0%')
    assert c.get_state().speed_percent==0
    b.home_all();wait(app,lambda:c.get_state().axis_values['J2']==0)
    assert w.teach_panel.isEnabled() and not w.workspace_panel.start_btn.isEnabled()
    assert 'FakeAdapter' in w.source_label.text()

def test_feedback_coalescing_and_limit_restore(app,fake):
    w,b,c=fake;errors=[];b.event_raised.connect(lambda m,l:errors.append((m,l)))
    for i in range(1000):b.set_joint('J2',i%420)
    assert len(b._pending)==1
    wait(app,lambda:c.get_state().axis_values['J2']==999%420)
    wait(app,lambda:not b._inflight)
    for _ in range(20):app.processEvents()
    assert not b._pending and c._commands.empty()
    b.set_joint('J2',999)
    wait(app,lambda:bool(errors))
    assert c.get_state().axis_values['J2']==999%420
    assert w.joint_panel.rows['J2'].discrete

def test_tcp_unavailable_switch_and_close(app,fake):
    w,b,c=fake
    b.set_active_tcp_side('right')
    assert b.tcp['available'] is False and b.tcp['X'] is None
    assert not w.tcp_panel.apply_btn.isEnabled()
    for spin in w.tcp_panel.inputs.values():
        assert not spin.isEnabled() and 'N/A' in spin.lineEdit().text()
    w.close();assert not c._worker.is_alive()

def test_mock_preserved(app):
    w=MainWindow();w.show();app.processEvents()
    try:
        m=w.controller;assert isinstance(m,MockController) and len(m.points)==4
        assert m.start_material_task();assert m._material_timer.isActive()
        m.stop_material_task();assert m.start_playback();assert m._play_timer.isActive()
    finally:w.close()
    assert not m._play_timer.isActive() and not m._material_timer.isActive()

def test_mock_program_roundtrip_and_task_targets(app,tmp_path):
    m=MockController()
    try:
        path=tmp_path/'mock.json';m.save_program(path);count=len(m.points)
        m.clear_points();m.load_program(path);assert len(m.points)==count
        assert m.start_material_task()
        for stage in ('to_pick','close_both','transfer','descend_place','open_both','lift'):
            assert set(m._mission_joint_targets(stage))=={'J1','J2','J3','J4','J5','J6'}
    finally:m.stop_playback(emit_event=False);m.stop_material_task(emit_event=False)

def test_fake_teach_save_load_play(app,fake,tmp_path):
    w,b,c=fake;c._segment_duration=.1
    b.set_joint('J2',200);wait(app,lambda:c.get_state().axis_values['J2']==200)
    b.record_point('P1');wait(app,lambda:len(b.points)==1)
    assert w.teach_panel.isEnabled() and b.points[0]['joints']['J2']==200
    path=tmp_path/'backend.json';b.save_program(path);wait(app,path.exists)
    b.delete_point('P1');wait(app,lambda:not b.points)
    b.load_program(path);wait(app,lambda:len(b.points)==1)
    b.home_all();wait(app,lambda:c.get_state().axis_values['J2']==0)
    b.start_playback();wait(app,lambda:b.playback_state=='playing')
    b.pause_playback();wait(app,lambda:b.playback_state=='paused')
    b.start_playback();wait(app,lambda:b.playback_state=='idle' and c.get_state().axis_values['J2']==200)
    assert w.robot_view.joints['J2']==200

def test_member_a_manifest_fake_ui(app):
    path='teach_pendant/station/station_manifest.json';m=load_manifest(path,for_real=True)
    c=RobotController(FakeAdapter(m),path);b=QtControllerBridge(c,m);c.connect()
    w=MainWindow(mock_controller=b)
    try:
        w.show();wait(app,c.is_connected);wait(app,lambda:'Station参数' in w.source_label.text())
        assert w.joint_panel.rows['J2'].spec['max']==100
        assert w.joint_panel.rows['J3'].spin.minimum()==0
        assert w.joint_panel.rows['J5'].spec['min']==56
        assert [b.text() for b in w.joint_panel.rows['J5'].action_buttons]==['闭合','张开']
        b.set_joint('J5',60);wait(app,lambda:c.get_state().axis_values['J5']==60)
        b.home_all();wait(app,lambda:c.get_state().axis_values['J5']==76)
        assert not b.tcp['available']
    finally:w.close();b.close()

def test_mujoco_ui_tcp_and_teaching(app,tmp_path):
    pytest.importorskip('mujoco')
    from backend.adapters.mujoco_adapter import MuJoCoAdapter
    path='teach_pendant/station/station_manifest.json';m=load_manifest(path)
    c=RobotController(MuJoCoAdapter(path),path);b=QtControllerBridge(c,m)
    b.source_name='MuJoCo · 三维运动学仿真';w=MainWindow(mock_controller=b)
    try:
        c.connect();w.show();wait(app,c.is_connected)
        wait(app,lambda:b.tcp['available'])
        b._refresh()
        assert w.tcp_panel.inputs['Z'].value()==155
        assert 'MuJoCo' in w.source_label.text()
        b.record_point('Home');wait(app,lambda:len(b.points)==1)
        assert w.teach_panel.isEnabled()
    finally:w.close();b.close()

def test_embedded_mujoco_render_update_cleanup(app):
    pytest.importorskip('mujoco')
    from teach_pendant.integration.mujoco_view import MuJoCoView
    path='teach_pendant/station/station_manifest.json';m=load_manifest(path)
    c=RobotController(__import__('backend.adapters.mujoco_adapter',fromlist=['MuJoCoAdapter']).MuJoCoAdapter(path),path)
    b=QtControllerBridge(c,m);b.render_mapping_path='simulation/mujoco/mapping.json';b.source_name='MuJoCo · 内嵌3D'
    w=MainWindow(mock_controller=b)
    try:
        c.connect();w.show();wait(app,c.is_connected)
        assert isinstance(w.robot_view,MuJoCoView)
        end=time.monotonic()+15
        while time.monotonic()<end and w.robot_view.frame.isNull():app.processEvents();time.sleep(.02)
        assert not w.robot_view.frame.isNull(),w.robot_view.error
        image=w.robot_view.frame.copy()
        b.set_joint('J1',60)
        end=time.monotonic()+5
        while time.monotonic()<end and w.robot_view.frame==image:app.processEvents();time.sleep(.02)
        assert w.robot_view.frame!=image
        w.robot_view.set_view_mode('侧视');w.robot_view.set_zoom(1.5)
        from pathlib import Path
        Path('_tmp').mkdir(exist_ok=True);w.grab().save('_tmp/mujoco_embedded_verified.png')
    finally:w.close();b.close()
    assert not w.robot_view.worker.isRunning()

def test_connection_options_and_serial_routing(app,fake,tmp_path,monkeypatch):
    from teach_pendant.ui.connection_dialog import BluetoothDialog
    from backend.adapters.serial_adapter import WiredSerialTransport
    w,b,c=fake
    frames=[]
    class Transport:
        def connect(self,config):self.connected=True
        def disconnect(self):self.connected=False
        def is_connected(self):return getattr(self,'connected',False)
        def send(self,payload):frames.append(payload)
    monkeypatch.setattr('backend.adapters.serial_adapter.WiredSerialTransport',Transport)
    dialog=BluetoothDialog(tmp_path/'device.json',w,controller=b)
    assert dialog.transport.findData('serial')>=0 and dialog.transport.findData('spp')>=0
    dialog.transport.setCurrentIndex(dialog.transport.findData('serial'))
    dialog.port.setEditText('COM_TEST');dialog.baudrate.setValue(9600)
    dialog._connect()
    wait(app,b.backend.is_connected)
    assert b.device_link and 'USB-TTL' in b.source_name
    assert frames==[]
    dialog.close();assert b.backend.is_connected()
    b.set_joint('J1',10);wait(app,lambda:bool(frames))
    import json
    assert frames[-1] == b'J1=10'
    b.disconnect_device();wait(app,lambda:not b.backend.is_connected())


def test_discrete_axis_buttons_send_only_endpoints(app, fake):
    from PySide6.QtWidgets import QSlider, QDoubleSpinBox
    w, bridge, controller = fake
    sent = []
    bridge.set_joint = lambda axis, value: sent.append((axis, value))
    for axis in ('J2', 'J5', 'J6'):
        row = w.joint_panel.rows[axis]
        assert not row.findChildren(QSlider)
        assert not row.findChildren(QDoubleSpinBox)
        for button in row.action_buttons:
            button.click()
        row.action_buttons[0].click()
        assert sent[-3:] == [(axis, row.spec['min']), (axis, row.spec['max']), (axis, row.spec['min'])]
    assert [b.text() for b in w.joint_panel.rows['J2'].action_buttons] == ['下降', '上升']


@pytest.mark.parametrize('axis', ['J1', 'J3', 'J4'])
def test_angle_keyboard_edit_survives_refresh(app, fake, axis):
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    w, bridge, controller = fake
    row = w.joint_panel.rows[axis]
    row.spin.setFocus()
    app.processEvents()
    row.spin.lineEdit().selectAll()
    QTest.keyClicks(row.spin, '35')
    # Backend still reports the old value while the user is typing.
    for _ in range(5):
        row.update_value(0)
    assert row.spin.lineEdit().text().startswith('35')
    QTest.keyClick(row.spin, Qt.Key.Key_Return)
    wait(app, lambda: controller.get_state().axis_values[axis] == 35)
