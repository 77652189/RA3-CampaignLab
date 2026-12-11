"""Stock decorations, dancers and light effects used only by the A4 tower prototype."""
from math import atan2, cos, dist, pi, sin, sqrt
from pathlib import Path
from random import Random
import re

import labpaths
import w3x
from model import Unit
from units import smoke

ATLAS = ('CNCargo', 'CNCargo_NRM', 'CNCargo_SPM')
RED, GOLD, WHITE, CYAN = (138, 119), (182, 24), (49, 186), (1, 163)
DANCERS = 7
LAMP = 'CNFestivalLantern'
GLOW = 'CNFestivalGlow'
FIRE = ('CNFestivalAmber', 'CNFestivalSky')
GUESTS = ('CNFestivalGuestM', 'CNFestivalGuestF')
ROOT = Path(labpaths.SDK3) / 'SageXML'


def prop(mesh, size, xyz, turn=False, tint=None, keep=None):
    """Remount a retail prop, optionally retaining only the head or finial."""
    def rotate(x, y, z):
        return (-y, x, z) if turn else (x, y, z)

    vertices, normals, uv, ids = [], [], [], {}
    for i, (pt, normal, (u, v)) in enumerate(zip(mesh['vertices'], mesh['normals'], mesh['uvs'], strict=True)):
        if keep and not keep(*pt):
            continue
        ids[i] = len(vertices)
        vertices.append(tuple(k*s+a for k, s, a in zip(rotate(*pt), size, xyz)))
        nv = [k/s for k, s in zip(rotate(*normal), size)]
        length = sqrt(sum(k*k for k in nv)) or 1
        normals.append(tuple(k/length for k in nv))
        color = tint(*pt) if callable(tint) else tint
        uv.append((color[0]/256, 1-color[1]/256) if color else (u, 1-v))
    tris = [tuple(ids[i] for i in face) for face in mesh['triangles'] if all(i in ids for i in face)]
    assert tris
    return vertices, normals, uv, tris


def emitter(bone, effect):
    return f'<ParticleSysBone BoneName="{bone}" FXParticleSystemTemplate="{effect}" FollowBone="true"/>'


def dress_float(unit, model, index, mesh, figure):
    tray = mesh('ap_snowycargocontainer01')
    lamp = mesh('th_lantern02.newskin')
    scale = (1.24, 1.48, 1.6)[index-1]
    silk = (RED, CYAN, RED)[index-1]
    parts = [
        ('Skirt', 0, prop(tray, (1.53, 2.05, .56), (2, 0, 10.6), tint=silk)),
        ('Trim', 0, prop(tray, (1.61, 2.16, .13), (2, 0, 20.9), tint=GOLD)),
        ('Snow', 0, prop(figure, (scale,)*3, (1, 0, 23), True, WHITE)),
        ('Plinth', 0, prop(mesh('sv_planter02'), (1.35, .93, .87), (2, 0, 22.3), tint=CYAN))]
    pivots = []
    for x in (-24, 28):
        for y in (-16, 16):
            tag = 'FESTLAMP'+str(len(pivots))
            pivots.append((tag, 0, (x, y, 47)))
            parts.append((tag+'GOLD', len(pivots), prop(mesh('sv_planter02'), (.37, .37, .57), (0, 0, -.9), tint=GOLD)))
            parts.append((tag+'POST', 0, prop(lamp, (.88, .88, .91), (x, y, 23), tint=RED)))
    for i, y in enumerate((-20, 20)):
        parts.append(('Hem'+str(i), 0, prop(mesh('sv_fence01.newskin'), (1.83, .85, .73), (2, y, 12), tint=GOLD)))
    for i, x in enumerate((-28, 32)):
        for j, z in enumerate((12.0, 17.4)):
            parts.append((f'Strip{i}{j}', 0, prop(tray, (.96, .09, .1), (x, 0, z), True, GOLD)))
    key = f'<Model Name="{model.upper()}" />'
    assert key in unit.xml
    unit.xml = unit.xml.replace(key, key+''.join(emitter(n, GLOW) for n, _, _ in pivots))
    unit.files[model+'.xml'] = w3x.rig_model(model, pivots, parts, ATLAS)


def dragon(mesh):
    """A dragon head from the Tokyo statue, with overlapping lantern crowns following a travelling wave."""
    name = 'CNLanternDance'
    pivots, parts, channels = [], [], []
    crown = mesh('th_lantern02.newskin')
    disc = mesh('sv_planter02')
    for i in range(14):
        tag = 'RIB'+str(i)
        pivots.append((tag, 0, (0., 0., 0.)))
        if i == 0:
            head = prop(mesh('th_statuedragon01.new_skin'), (2.05, 2.23, 1.98), (-14, 0, -37),
                        True, lambda x, y, z: GOLD if z > 36 or y < -14 else RED,
                        lambda x, y, z: z > 28 and y < .8)
            parts.append(('Crest', 1, head))
        else:
            thick = min(1., (15-i)*.22)
            body = prop(crown, (1.74, 1.49*thick, 1.52*thick), (0, 0, -43.3*thick),
                        tint=lambda x, y, z: GOLD if z < 26 else RED, keep=lambda x, y, z: z >= 24)
            body = w3x.transform(body, ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), (-9.25*i, 0, 24.0))
            parts.append(('Scale'+str(i), i+1, body))
        # Gold edging runs on the same pivot as each scale, keeping the ribbon continuous.
        if i == 0:
            for sign in (-1, 1):
                eye = (10, sign*6.3, 34.8)
                parts.append(('Eye'+str(sign+1), 1, prop(disc, (.246, .245, .47), eye, tint=WHITE)))
                parts.append(('Iris'+str(sign+1), 1, prop(disc, (.122, .125, .26), (10.99, sign*6.55, 37.15),
                                                         tint=(221, 68))))
                # Sweep a narrow lamp stem out from the muzzle and back up along each cheek.
                hair = prop(mesh('th_lamppost02.th_lamppost02'), (.66, .66, 1/55.5), (0, 0, 0), tint=GOLD)
                vertices = [(18+13*sin(pi*t)-13*t, sign*(3.4+16*t)+v, 29+u+3.1*sin(2*pi*t))
                            for u, v, t in hair[0]]
                parts.append(('Whisker'+str(sign+1), 1, (vertices, *hair[1:])))
                horn = prop(crown, (.58, .53, 1.64), (0, 0, -40), tint=WHITE, keep=lambda x, y, z: z >= 24)
                parts.append(('Horn'+str(sign+1), 1, w3x.transform(horn, ((.52, 0, -.85), (0, 1, 0), (.85, 0, .52)),
                                                                    (-2, sign*6, 38))))
        else:
            ridge = prop(crown, (1.28*thick, 1.59*thick, .41), (0, 0, -10.2), tint=GOLD,
                         keep=lambda x, y, z: z >= 24)
            parts.append(('Cuff'+str(i), i+1, w3x.transform(ridge, ((0, 0, 1), (0, 1, 0), (-1, 0, 0)),
                                                           (-9.25*i-5.75*thick, 0, 24.0))))
            if i < 12:
                fin = prop(crown, (.56*thick, .38*thick, .85), (-9.25*i, 0, 8+thick*1.6),
                           tint=GOLD, keep=lambda x, y, z: z >= 24)
                parts.append(('Fin'+str(i), i+1, fin))
        if i == 0:
            frames = []
            for f in range(60):
                a = .22*sin(2*pi*f/60+.75)
                frames.append(f'<Frame X="0" Y="0" Z="{sin(a):.5f}" W="{cos(a):.5f}"/>')
            channels.append('<ChannelQuaternion Pivot="1" Type="Orientation" FirstFrame="0">'
                            + ''.join(frames)+'</ChannelQuaternion>')
        for axis in 'YZ':
            values = []
            for f in range(60):
                phase = 2*pi*f/60 - .57*i
                offset = 9.2*sin(phase) if axis == 'Y' else 6.2*cos(phase)
                values.append(f'<Frame>{offset:.4f}</Frame>')
            channels.append(f'<ChannelScalar Pivot="{i+1}" Type="{axis}Translation" FirstFrame="0">'
                            + ''.join(values) + '</ChannelScalar>')
    anim = (f'<W3DAnimation id="{name.upper()}_IDLE" Hierarchy="{name.upper()}_SKL" NumFrames="60" FrameRate="30">'
            '<Channels>'+''.join(channels)+'</Channels></W3DAnimation>')
    xml = w3x.rig_model(name, pivots, parts, ATLAS)
    return name, xml.replace('</AssetDeclaration>', anim+'</AssetDeclaration>')


def person(ident, female=False, carried=None):
    """Use the civilian's walk and idle animations. Disable ambient wandering at the kerb."""
    kind = 'Female' if female else 'Male'
    xml = (ROOT/f'Civilian/Units/Civilian{kind}01.xml').read_text(encoding='utf-8-sig')
    scale = '1.18' if carried else '1.54'
    xml = xml.replace(f'id="Civilian{kind}1"', f'id="{ident}" Scale="{scale}" RadarPriority="NOT_ON_RADAR"', 1)
    ai = ('<AI xmlns:xai="uri:ea.com:eala:asset:instance" xai:joinAction="Replace">'
          '<AIUpdate id="ModuleTag_AI" AutoAcquireEnemiesWhenIdle="NO"/></AI>')
    xml = xml.replace('</GameObject>', ai+'</GameObject>')
    files = {}
    if carried:
        name, model, animated = carried
        files[name+'.xml'] = model
        xml = xml.replace('</Includes>', f'<Include type="all" source="DATA:CNVUnits/Data/{name}.xml"/></Includes>')
        anim = f'<Animation AnimationName="{name.upper()}_IDLE" AnimationMode="LOOP"/>' if animated else ''
        draw = f'''<ScriptedModelDraw id="ModuleTag_Festival" OkToChangeModelColor="false">
            <ModelConditionState ParseCondStateType="PARSE_DEFAULT"><Model Name="{name.upper()}"/></ModelConditionState>
            <AnimationState ParseCondStateType="PARSE_DEFAULT">{anim}</AnimationState></ScriptedModelDraw>'''
        xml = xml.replace('</Draws>', draw+'</Draws>')
    return Unit(ident, xml, files=files)


def performers(mesh):
    yield person(GUESTS[0])
    yield person(GUESTS[1], True)
    name, model = dragon(mesh)
    yield person('CNFestivalLead', carried=(name, model, True))
    pole = prop(mesh('th_lamppost02.th_lamppost02'), (.42, .42, .42), (2, 0, 3), tint=GOLD)
    cloth = prop(mesh('cs_umbrella01'), (.37, .37, .4), (.8, 0, 8.5), tint=RED)
    stick = w3x.rig_model('CNDragonStaff', [], [('Pole', 0, pole), ('Hat', 0, cloth)], ATLAS)
    yield person('CNFestivalBearer', carried=('CNDragonStaff', stick, False))


def sparks(name, color, trail=False, steady=False):
    """Native RA3 visual emitters. One radial burst with an inner sparkling core."""
    tex = 'FXStreak' if trail else 'FXLenzFlare01'
    style = 'TRAIL' if trail else 'GPU_PARTICLE'
    draw = '<Trail TrailLife="8"/>' if trail else '<Gpu SpeedMultiplier="1"/>'
    if steady:
        timer, count, size, life, z = '', 1, 19, 3, 0
        volume = '<Point/>'
        speed = '<Ortho><Position><x High="0" Low="0"/><y High="0" Low="0"/><z High="0" Low="0"/></Position></Ortho>'
    else:
        timer, count, size, life, z = 'SystemLifetime="1"', 71 if trail else 118, 1.6 if trail else 5.6, 58, 158
        volume = f'<Cylinder IsHollow="true" Radius="2"><Offset x="0" y="0" z="{z}"/></Cylinder>'
        speed = '<Cylindrical><Radial Low="3.1" High="4.85"/><Normal Low="-2.6" High="2.6"/></Cylindrical>'
    r, g, b = color
    return f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset">
    <Includes><Include source="ART:{tex}.xml" type="instance"/></Includes>
    <FXParticleSystemTemplate id="{name}" ParticleTexture="{tex}" Type="{style}" Priority="ALWAYS_RENDER"
        PerParticleAttachedSystem="" SortLevel="2" {timer}>
      <Lifetime Low="{life*.8}" High="{life}"/><Size Low="{size*.73}" High="{size}"/>
      <BurstCount High="{count}" Low="{count}"/>
      <Colors>
        <Color Frame="1" RelativeAge="0"><Color r="{r}" g="{g}" b="{b}"/></Color>
        <Color Frame="2" RelativeAge="53"><Color r="{r}" g="{g}" b="{b}"/></Color>
        <Color Frame="3" RelativeAge="100"><Color r="0" g="0" b="0"/></Color>
        <ColorScale Low="3" High="4"/>
      </Colors>
      <Physics><Default Gravity="{0 if steady else -.057}" ParticlesAttachToBone="{'true' if steady else 'false'}">
        <VelocityDamping Low=".962" High=".98"/></Default></Physics>
      <Draw>{draw}</Draw><Volume>{volume}</Volume><Velocity>{speed}</Velocity><Event/>
      <Update><Default><SizeRateDamping High=".99" Low=".99"/><AngularDampingXY High="1" Low="1"/></Default></Update>
    </FXParticleSystemTemplate></AssetDeclaration>'''


def illuminations():
    # Reuse the existing short-lived scenery carrier and its dependency declarations.
    for ident, color in zip((*FIRE, LAMP), [(1, .46, .08), (.16, .79, 1), (1, .43, .085)]):
        steady = ident == LAMP
        unit = smoke.smoke(ident, life=120 if steady else 3)
        fx = ident+'_FX'
        names = [GLOW] if steady else [fx, fx+'Tail']
        unit.xml = re.sub(r'<ParticleSysBone [^>]+/>', ''.join(emitter('None', n) for n in names), unit.xml)
        unit.files = {n+'.xml': sparks(n, color, n.endswith('Tail'), steady) for n in names}
        unit.what = '雪祭灯笼' if steady else '电视塔游行烟火'
        unit.also = list(unit.files)
        unit.link = ['FXParticleSystemTemplate:'+n for n in names]
        yield unit

def streets(x, y, rows):
    """Groups at the tower rail, on the outer bend and in front of the festival stalls."""
    rng = Random(411)
    taken = []
    for row in rows:
        key = row['props'].get('uniqueID', '')
        pt = row['x'], row['y']
        if key.endswith((' snowlight', ' streetlamp', ' plinth', ' bench', ' seasonal', ' carving', ' banner')):
            taken.append(pt)
            if key.endswith((' snowlight', ' streetlamp')) and abs(pt[0]-x) < 580 and abs(pt[1]-y) < 480:
                yield LAMP, *pt, (27 if key.endswith(' snowlight') else 42), 0
        if key.endswith(' stall') and dist(pt, (x, y)) < 480:
            for sign in (-1, 1):
                yield LAMP, pt[0]+14*sign, pt[1], 13, 0
    groups = [(1, 81, 5), (-1, 107, 5), (1, 180, 6), (-1, 206, 6), (1, 263, 4),
              (-1, 306, 5), (1, 344, 6), (1, -139, 5), (-1, -118, 3), (-1, -232, 6)]
    for side, centre, count in groups:
        for i in range(count):
            d = centre + (i-(count-1)/2)*13 + rng.uniform(-2., 2.)
            normal = side*(46+rng.uniform(0, 17))
            u, v = x-.4*d+.9165*normal, y+.9165*d+.4*normal
            if min((dist((u, v), q) for q in taken), default=100) < 9:
                continue
            taken.append((u, v))
            yield rng.choice(GUESTS), u, v, 0, atan2(-.4*side, -.9165*side)+rng.uniform(-.36, .36)
    for dx, dy, count in [(-160, -43, 5), (-238, -24, 4), (-106, 147, 4),
                          (116, 70, 4), (211, 55, 5), (315, 16, 5), (-350, -31, 4)]:
        for i in range(count):
            u, v = x+dx+13*i, y+dy+rng.uniform(-10, 10)
            if min(dist((u, v), q) for q in taken) >= 10:
                taken.append((u, v))
                yield rng.choice(GUESTS), u, v, 0, atan2(y-v, x-u)+rng.uniform(-.6, .6)
