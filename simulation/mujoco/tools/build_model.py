"""Convert A's world-coordinate STEP parts to OBJ, then generate branched MJCF.
Run: python simulation/mujoco/tools/build_model.py
Only mesh tessellation requires cadquery-ocp; runtime uses mujoco alone.
"""
import json
import math
from pathlib import Path
import xml.etree.ElementTree as E

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'simulation/mujoco'
SOURCE=ROOT/'teach_pendant/station'

def mesh(source,dest,origin):
    from OCP.STEPControl import STEPControl_Reader
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    reader=STEPControl_Reader()
    if reader.ReadFile(str(source))!=1:raise RuntimeError(source)
    reader.TransferRoots();shape=reader.OneShape()
    BRepMesh_IncrementalMesh(shape,.6,False,.3,True).Perform()
    explorer=TopExp_Explorer(shape,TopAbs_FACE)
    vertices=[];faces=[]
    while explorer.More():
        face=TopoDS.Face(explorer.Current());location=TopLoc_Location()
        tri=BRep_Tool.Triangulation_s(face,location)
        if tri is not None:
            offset=len(vertices)
            for i in range(1,tri.NbNodes()+1):
                p=tri.Node(i).Transformed(location.Transformation())
                vertices.append(tuple((v-o)/1000 for v,o in zip((p.X(),p.Y(),p.Z()),origin)))
            for i in range(1,tri.NbTriangles()+1):
                a,b,c=tri.Triangle(i).Get();faces.append((offset+a,offset+b,offset+c))
        explorer.Next()
    if not faces:raise RuntimeError(f'Empty mesh {source}')
    with dest.open('w',encoding='ascii') as f:
        for v in vertices:f.write('v '+' '.join(f'{x:.9g}' for x in v)+'\n')
        for v in faces:f.write('f %d %d %d\n'%v)
    print(source.name,len(vertices),'vertices',len(faces),'triangles')

def build():
    config=json.loads((SOURCE/'station_manifest.json').read_text(encoding='utf-8'))
    sources=sorted((SOURCE/'assets').glob('*.step'))
    # Mount origins transcribed from A's build_station.py (mm).
    wrists=[(-398.38481605,-.60481605,243),(363.17518395,-.60481605,243)]
    origins=[(0,0,0),(0,0,0),(-17,0,230),*wrists,
             (wrists[0][0],wrists[0][1],205),(wrists[0][0],wrists[0][1],205),
             (wrists[1][0],wrists[1][1],205),(wrists[1][0],wrists[1][1],205)]
    for src,origin in zip(sources,origins):
        dest=OUT/'meshes'/f'{src.stem}.obj'
        if not dest.exists():mesh(src,dest,origin)
    root=E.Element('mujoco',model='Dual branch teach pendant')
    E.SubElement(root,'compiler',angle='radian',meshdir='meshes',inertiafromgeom='false')
    E.SubElement(root,'option',gravity='0 0 0')
    visual=E.SubElement(root,'visual');E.SubElement(visual,'headlight',ambient='.5 .5 .5',diffuse='.8 .8 .8')
    default=E.SubElement(root,'default');E.SubElement(default,'geom',contype='0',conaffinity='0',group='1')
    asset=E.SubElement(root,'asset')
    for i,src in enumerate(sources):E.SubElement(asset,'mesh',name=f'm{i}',file=f'{src.stem}.obj')
    E.SubElement(asset,'mesh',name='extension',file='../../../teach_pendant/station/assets/wrist_extension.stl',
                 scale='.001 .001 .001')
    world=E.SubElement(root,'worldbody')
    E.SubElement(world,'light',pos='0 -1 2',dir='0 0 -1')
    E.SubElement(world,'geom',type='plane',size='1.2 1.2 .01',rgba='.18 .22 .27 1')
    def body(parent,name,pos='0 0 0',**kw):
        b=E.SubElement(parent,'body',name=name,pos=pos,**kw)
        E.SubElement(b,'inertial',pos='0 0 0',mass='1',diaginertia='.01 .01 .01')
        return b
    colors=['.28 .35 .42 1','.08 .48 .52 1','.68 .77 .83 1','.14 .32 .46 1','.14 .32 .46 1']+['.93 .59 .23 1']*4
    def geom(b,i,**kw):E.SubElement(b,'geom',type='mesh',mesh=f'm{i}',rgba=colors[i],**kw)
    geom(world,0)
    turn=body(world,'turn');E.SubElement(turn,'joint',name='J1',type='hinge',axis='0 0 1');geom(turn,1)
    lift=body(turn,'lift','-.017 0 .230');E.SubElement(lift,'joint',name='J2',type='slide',axis='0 0 1');geom(lift,2)
    for side,idx,origin in [('L',3,wrists[0]),('R',4,wrists[1])]:
        xy=f'{(origin[0]+17)/1000} {origin[1]/1000}'
        # The fixed spacer starts at Z=295 mm. Wrist meshes retain their original local origin.
        E.SubElement(lift,'geom',name=f'extension_{side}',type='mesh',mesh='extension',
                     pos=f'{xy} .065',rgba='.36 .41 .47 1')
        wrist=body(lift,f'wrist_{side}',f'{xy} -.077')
        E.SubElement(wrist,'joint',name=f'J{idx}',type='hinge',axis='0 0 1');geom(wrist,idx)
        mount=body(wrist,f'grip_{side}','0 0 -.038',euler=f'0 0 {math.pi/4}')
        E.SubElement(mount,'site',name=f'TCP_{side}',pos='0 0 -.050',size='.008',rgba='0 1 .4 1')
        for finger,sign,mi in [('A',1,5 if side=='L' else 7),('B',-1,6 if side=='L' else 8)]:
            jaw=body(mount,f'finger_{side}_{finger}')
            E.SubElement(jaw,'joint',name=f'J{5 if side=="L" else 6}_{finger}',type='slide',axis=f'{sign} 0 0')
            # OBJ in world orientation: rotate geometry back into the 45-degree mount.
            geom(jaw,mi,euler=f'0 0 {-math.pi/4}')
    for j in root.iter('joint'):
        name=j.get('name');logical=name.split('_')[0];c=config['axes'][logical]
        if logical in ('J5','J6'):
            ref=c['home_value'];low,high=(c['min_value']-ref)*.0005,(c['max_value']-ref)*.0005
        else:
            scale=math.pi/180 if c['unit']=='deg' else .001
            low,high=c['min_value']*scale,c['max_value']*scale
        j.set('limited','true');j.set('range',f'{low} {high}')
    E.indent(root)
    E.ElementTree(root).write(OUT/'robot.xml',encoding='utf-8',xml_declaration=True)
    mapping={'schema_version':1,'model':'robot.xml','source_manifest':'../../teach_pendant/station/station_manifest.json',
             'tcp_sites':config['tcp_frames'],'axes':{}}
    for n,c in config['axes'].items():
        if n in ('J5','J6'):
            targets=[dict(joint=f'{n}_{f}',scale=.0005,reference_value=c['home_value']) for f in ('A','B')]
        else:targets=[dict(joint=n,scale=math.pi/180 if c['unit']=='deg' else .001,reference_value=0)]
        mapping['axes'][n]=targets
    (OUT/'mapping.json').write_text(json.dumps(mapping,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':build()
