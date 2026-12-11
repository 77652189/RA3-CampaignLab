"""Make the Brussels exhibition tower from retail props, with the project's existing cargo atlas.

Call unit() from the campaign build environment with the retail mesh library
and the CNCargo atlas available. Pass its Unit to the usual package builder
for A9Brussels. Only the tower needs a custom template. For stock editors
substitute GE_GlobeStatue01 for CNExpoFrame, retaining transform and ID.
"""
from math import dist, sqrt, cos, sin, pi
import numpy as np
import w3x

TITLE = 'CNExpoFrame'
MODEL = 'CNSol1927'
ATLAS = ('CNCargo','CNCargo_NRM','CNCargo_SPM')

def template():
    return f"""<AssetDeclaration xmlns="uri:ea.com:eala:asset">
    <Includes>
       <Include type="instance" source="DATA:BaseObjects/BaseRockBig.xml"/>
       <Include type="all" source="DATA:CNVUnits/Data/{MODEL}.xml"/>
    </Includes>
    <GameObject id="{TITLE}" inheritFrom="BaseRockBig" EditorName="{TITLE}" EditorSorting="STRUCTURE"
       KindOf="STRUCTURE IMMOBILE UNATTACKABLE NOT_AUTOACQUIRABLE INERT INERT_SHROUD_REVEALER">
     <Draws>
      <ScriptedModelDraw id="ModuleTag_Frame" OkToChangeModelColor="false">
       <ModelConditionState ParseCondStateType="PARSE_DEFAULT"><Model Name="{MODEL.upper()}"/></ModelConditionState>
      </ScriptedModelDraw>
     </Draws>
     <Geometry IsSmall="false"><Shape Type="CYLINDER" MajorRadius="47" Height="322"><Offset x="0" y="0" z="0"/></Shape></Geometry>
    </GameObject>
</AssetDeclaration>"""

def selected(v, f, mask):
    keep=f[mask[f].all(1)]
    used,inv=np.unique(keep,return_inverse=True)
    return v[used],inv.reshape((-1,3))
def kit(prop):
    # The sign on Santa Monica's service station is a complete round shell.
    # Select by distance from its socket, never by face order.
    center=(-.28658,61.682,52.11136)
    v,f=prop('sa_8ballstation.newskin_civ02')
    v=v-center
    v,f=selected(v,f,abs(np.linalg.norm(v,axis=1)-23.65)<.12)
    assert len(f)>200 and np.ptp(v[:,2])>44
    v/=23.65
    sleeve,tri=prop('vl_oildrum01')
    sleeve=sleeve.copy()
    sleeve[:,:2]/=2.682
    sleeve[:,2]=(sleeve[:,2]-sleeve[:,2].min())/np.ptp(sleeve[:,2])
    gloss=(45,184);joint=(182,28);under=(174,59);trim=(126,31)
    def finish(p,n,f,c):
        return p.tolist(),n.tolist(),[(c[0]/256,1-c[1]/256)]*len(p),f.tolist()
    def pipe(a,b,r,color):
        a,b=np.array(a),np.array(b)
        d=b-a
        axis=d/np.linalg.norm(d)
        side=np.cross(axis,[1,0,0] if abs(axis[0])<.75 else [0,1,0])
        side/=np.linalg.norm(side)
        x,y,z=sleeve.T
        n=x[:,None]*side+y[:,None]*np.cross(axis,side)
        return finish(a+r*n+z[:,None]*d,n/np.maximum(.001,np.linalg.norm(n,axis=1)[:,None]),tri,color)
    # Body-centred cube standing on one vertex, with three buttresses.
    points=[(0.,0.,39.)]
    for z,theta in ((129,.20),(219,.20+pi/3)):
        for i in range(3):
            t=i*2*pi/3+theta
            points.append((127.28*cos(t),127.28*sin(t),z))
    points.extend([(0.,0.,309.),(0.,0.,174.)])
    parts=[finish(v*(32 if i==8 else 30)+q,v,f,gloss) for i,q in enumerate(points)]
    for i,q in enumerate(points[:8]):
        for j,y in enumerate(points[:8]):
            if j>i and dist(q,y)<160:
                parts.append(pipe(q,y,4.6,trim))
        parts.append(pipe(q,points[8],4.1,gloss))
        parts.append(pipe(np.array(q)-[0,0,1.6],np.array(q)+[0,0,1.6],30.55,under))
    for i in [1,2,3]:
        x,y,z=points[i]
        parts.extend([pipe((x*.72,y*.72,0),points[i],7.2,trim),
                      pipe((x*.72,y*.72,0),(x*.72,y*.72,14),15,under),
                      pipe((x*.72,y*.72,10),(x*.72,y*.72,12),15.7,joint)])
    parts.append(pipe((0,0,-2),(0,0,41),20,under))
    return w3x.merge(*parts)

def unit(prop=None):
    from model import Unit
    if prop is None:
        import mapsprite
        mesh=mapsprite._load('retail_mesh')
        by=mesh.library()
        def prop(name):
            data=mesh.load(by,name)
            return np.round(np.asarray(data['vertices'],float),4),np.asarray(data['triangles'])
    geometry=kit(prop)
    return Unit(TITLE,template(),files={MODEL+'.xml':w3x.rig_model(MODEL,[],[('Skyline',0,geometry)],ATLAS)})
