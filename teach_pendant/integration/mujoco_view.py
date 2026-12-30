"""Embedded MuJoCo raster view. A rendering-only replica follows backend snapshots."""
import json
from pathlib import Path
from threading import Condition
from PySide6.QtCore import QThread, Signal, Qt, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtWidgets import QWidget


class RenderWorker(QThread):
    frame_ready=Signal(QImage)
    failed=Signal(str)

    def __init__(self,mapping_path,parent=None):
        super().__init__(parent)
        self.path=Path(mapping_path);self.condition=Condition()
        self.request=None;self.stopping=False

    def submit(self,values,camera):
        with self.condition:
            self.request=(dict(values),dict(camera));self.condition.notify()

    def stop(self):
        with self.condition:self.stopping=True;self.condition.notify()
        if not self.wait(5000):raise RuntimeError('MuJoCo render thread failed to stop')

    def run(self):
        renderer=None
        try:
            import mujoco
            config=json.loads(self.path.read_text(encoding='utf-8'))
            model=mujoco.MjModel.from_xml_path(str(self.path.parent/config['model']))
            data=mujoco.MjData(model)
            mapping={n:[(int(model.jnt_qposadr[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,t['joint'])]),t) for t in ts] for n,ts in config['axes'].items()}
            renderer=mujoco.Renderer(model,height=480,width=640)
            camera=mujoco.MjvCamera();mujoco.mjv_defaultCamera(camera)
            while True:
                with self.condition:
                    self.condition.wait_for(lambda:self.stopping or self.request is not None)
                    if self.stopping:break
                    values,settings=self.request;self.request=None
                for n,targets in mapping.items():
                    for address,t in targets:data.qpos[address]=(values[n]-t['reference_value'])*t['scale']
                mujoco.mj_forward(model,data)
                camera.lookat[:]=[0,0,.25]
                camera.distance=1.5/settings['zoom']
                camera.azimuth=settings['azimuth'];camera.elevation=settings['elevation']
                renderer.update_scene(data,camera=camera)
                # Some STEP faces have reversed winding. Keep both sides visible as the wrists turn.
                renderer.scene.flags[mujoco.mjtRndFlag.mjRND_CULL_FACE]=0
                rgb=renderer.render()
                image=QImage(rgb.data,640,480,rgb.strides[0],QImage.Format.Format_RGB888).copy()
                self.frame_ready.emit(image)
        except Exception as exc:self.failed.emit(f'MuJoCo 3D render failed: {exc}')
        finally:
            if renderer is not None:renderer.close()


class MuJoCoView(QWidget):
    joint_selected=Signal(str)
    def __init__(self,mapping_path,parent=None):
        super().__init__(parent)
        self.setMinimumSize(520,310)
        self.joints={};self.zoom=1.;self.selected_axis='J1';self.view_mode='透视'
        self.camera=dict(zoom=1.,azimuth=120.,elevation=-25.)
        self.frame=QImage();self.error='正在加载 MuJoCo 3D 模型…';self._last_mouse=None
        self._closed=False
        self._target_joints={}
        self._transition_start={}
        self._transition_end={}
        self._animation=QVariantAnimation(self)
        self._animation.setDuration(650)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._animation.valueChanged.connect(self._animate_joints)
        self.worker=RenderWorker(mapping_path,self)
        self.worker.frame_ready.connect(self._frame)
        self.worker.failed.connect(self._error)
        self.worker.start()

    def _frame(self,image):self.frame=image;self.error='';self.update()
    def _error(self,message):self.error=message;self.update()
    def _request(self):
        if self.joints and not self._closed:self.worker.submit(self.joints,self.camera)
    def set_joints(self,joints):
        target=dict(joints)
        if target == self._target_joints:
            return
        previous=self._target_joints
        self._target_joints=target
        if not self.joints:
            self.joints=target.copy();self._request();return
        # Render interpolation never calls a controller or hardware transport.
        changed=any(target.get(n)!=previous.get(n) for n in target)
        if changed:
            self._animation.stop()
            self._transition_start={n:self.joints.get(n, value) for n,value in target.items()}
            self._transition_end=target.copy()
            self._animation.start()
        self._request()

    def _animate_joints(self, progress):
        for n,start in self._transition_start.items():
            self.joints[n]=start+(self._transition_end[n]-start)*float(progress)
        self._request()
    def set_selected_axis(self,axis):self.selected_axis=axis
    def set_view_mode(self,mode):
        self.view_mode=mode
        self.camera.update({'azimuth':120.,'elevation':-25.} if mode=='透视' else {'azimuth':90.,'elevation':0.} if mode=='正视' else {'azimuth':0.,'elevation':0.})
        self._request()
    def set_zoom(self,zoom):
        self.zoom=max(.4,min(3.,zoom));self.camera['zoom']=self.zoom;self._request()
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#101b25'))
        if not self.frame.isNull():
            size=self.frame.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
            x=(self.width()-size.width())//2;y=(self.height()-size.height())//2
            p.drawImage(x,y,self.frame.scaled(size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        p.setPen(QColor('#e2e9ef'))
        p.drawText(16,24,self.error or 'MuJoCo 3D · 拖动旋转视角 · 滚轮缩放')
    def mousePressEvent(self,event):self._last_mouse=event.position()
    def mouseMoveEvent(self,event):
        if self._last_mouse is not None and event.buttons():
            d=event.position()-self._last_mouse;self._last_mouse=event.position()
            self.camera['azimuth']-=d.x()*.4
            self.camera['elevation']=max(-89,min(89,self.camera['elevation']-d.y()*.4));self._request()
    def mouseReleaseEvent(self,event):self._last_mouse=None
    def wheelEvent(self,event):self.set_zoom(self.zoom*(1.1 if event.angleDelta().y()>0 else 1/1.1))
    def shutdown(self):
        if not self._closed:self._closed=True;self._animation.stop();self.worker.stop()
    def closeEvent(self,event):self.shutdown();super().closeEvent(event)
