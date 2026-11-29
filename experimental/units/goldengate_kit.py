"""CNGoldenGate: retail Tokyo Harbour's suspension bridge (TH_rainbow_bridgeB01, two towers, ~230 long) painted the
Golden Gate's International Orange, its road kept grey -- A1's far-off landmark (docs/level/a1-storyboard.md work
orders 2 and 7), no Hunyuan credit spent. Retail's mesh as it is (one mesh, 2208 triangles), on a texture twice as
wide: the left half retail's grey, the right half the same texels tinted orange; a triangle reads the grey half when it
is the road (flat, its texels all on the road's corner of retail's texture), the orange half otherwise (towers, cables, truss,
the deck's edges).

  CNV_SDK=<backslash path> python -I -X utf8 experimental/units/goldengate_kit.py      -> Art/CN/CNGoldenGate*
The object: experimental/cnv/units/landmark.py golden_gate().
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'campaign'))
sys.path.insert(0, HERE)
import retail_mesh                              # noqa: E402
import retail_texture                           # noqa: E402
import w3x                                      # noqa: E402
from PIL import Image                           # noqa: E402

MODEL, RETAIL = 'CNGoldenGate', 'TH_rainbow_bridgeB01'
ORANGE = (185, 62, 42)          # International Orange, a little dark: the game's sun lifts it
ROAD = (0.0, 0.3, 0.55, 1.0)    # retail's road quads read u 0.04..0.53, v 0.34..0.99 of its texture (v down)


def road(m, t):
    """Flat (the two decks' tops and undersides, z 63..75, two big quads each) and its texels all on the road."""
    a, b, c = (m['vertices'][i] for i in t)
    e1, e2 = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
    uv = [m['uvs'][i] for i in t]
    return abs(n[2]) > 0.9 * math.hypot(*n) and all(ROAD[0] <= u <= ROAD[2] and ROAD[1] <= v <= ROAD[3] for u, v in uv)


def main():
    retail_texture.main([RETAIL])
    tex = Image.open(os.path.join(retail_texture.OUT, RETAIL + '.png')).convert('RGB')
    w, h = tex.size
    px = tex.load()
    lum = sorted(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in tex.getdata())
    mid = lum[len(lum) // 2]

    def diffuse(x, y):
        if x < w:
            return px[x, y] + (255,)
        r, g, b = px[x - w, y]
        k = (0.299 * r + 0.587 * g + 0.114 * b) / mid
        return tuple(min(255, int(c * k)) for c in ORANGE) + (255,)

    m = retail_mesh.load(retail_mesh.library(), f'{RETAIL}.{RETAIL}'.upper())
    n = len(m['vertices'])
    verts = m['vertices'] * 2                   # the first copy reads the grey half, the second the orange
    normals = (m['normals'] or [(0.0, 0.0, 1.0)] * n) * 2
    uvs = [(u / 2 + half, 1 - v) for half in (0.0, 0.5) for u, v in m['uvs']]
    grey = [road(m, t) for t in m['triangles']]
    tris = [t if g else tuple(i + n for i in t) for t, g in zip(m['triangles'], grey)]
    w3x.write_texture(MODEL, 2 * w, h, diffuse)
    w3x.write_texture(MODEL + '_NRM', 16, 16, lambda x, y: (128, 128, 255, 255))
    w3x.write_texture(MODEL + '_SPM', 16, 16, lambda x, y: (12, 0, 0, 255))      # no house colour (blue 0)
    w3x.write_model(MODEL, w3x.rig_model(MODEL, [], [('BRIDGE', 0, (verts, normals, uvs, tris))],
                                         (MODEL, MODEL + '_NRM', MODEL + '_SPM')))
    print(MODEL, len(tris), 'triangles,', sum(grey), 'road (grey)')


if __name__ == '__main__':
    main()
