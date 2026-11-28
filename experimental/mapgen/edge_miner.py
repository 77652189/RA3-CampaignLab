"""Measure retail edge treatments and cliff transects from a local JSON spec."""

import argparse
from collections import Counter, defaultdict
from itertools import pairwise
import json
import math
from pathlib import Path
import re

import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.measure import find_contours

from experimental.campaign import labpaths, mapstudy
from experimental.mapgen import retail
from experimental.mapgen.buildings import NO_PATH_BLOCK
from experimental.mapgen.library import build_library, cliff_measurements, sdk_objects
from experimental.mapgen.lot_miner import NEUTRAL_NAMES, NON_SCENE
from experimental.mapgen.retail import CELL
from ra3voice import big


def _neutral(obj):
    return not obj['flags'] and obj['props'].get('originalOwner', '').split('/')[0].lower() in NEUTRAL_NAMES


def _contours(mask, reverse=False):
    for contour in find_contours(mask, .5, positive_orientation='high'):
        xy = (contour[:, ::-1] * CELL).astype(np.float32)
        closed = np.array_equal(xy[0], xy[-1])
        path = cv2.approxPolyDP(xy, CELL / 2, closed).reshape(-1, 2)
        if closed:
            path = np.vstack((path, path[0]))
        if not reverse:
            path = path[::-1]
        yield path


def _straight_streets(m, spec):
    # 199: combine only coaxial socket-matched models, then shift to the two kerbs.
    runs = []
    half = spec['model_length'] / 2
    for obj in m.objects:
        if obj['template'].casefold() == spec['model']:
            angle = obj['angle'] % math.pi
            tangent = np.array([math.cos(angle), math.sin(angle)])
            xy = np.array([obj['x'], obj['y']])
            runs.append((xy - half * tangent, xy + half * tangent, angle))
    i = 0
    while i < len(runs):
        a, b, angle = runs[i]
        for j, (c, d, heading) in enumerate(runs[i + 1:], i + 1):
            if abs(math.sin(angle - heading)) > .002:
                continue
            if math.dist(b, d) < 1 or math.dist(a, c) < 1:
                c, d = d, c
            if math.dist(b, c) < 1 or math.dist(a, d) < 1:
                runs[i] = (a, d, angle) if math.dist(b, c) < 1 else (c, b, angle)
                del runs[j]
                i = 0
                break
        else:
            i += 1
    for a, b, angle in runs:
        offset = spec['model_width'] / 2 * np.array([-math.sin(angle), math.cos(angle)])
        yield np.array([a + offset, b + offset])
        yield np.array([b - offset, a - offset])


def cliff_transects(m):
    """Probe 2a's signed nine-point transects, on the shared native height grid."""
    distances = np.arange(-80, 81, 20)
    for obj in m.objects:
        if 'cliff' not in obj['template'].lower():
            continue
        xy = np.array([obj['x'], obj['y']])
        c, s = math.cos(obj['angle']), math.sin(obj['angle'])
        x = m.heights(xy + distances[:, None] * (c, s))
        y = m.heights(xy + distances[:, None] * (-s, c))
        yield obj, distances, x, y


def _crests(m, spec):
    # 199: interpolate a single half-height crossing and orient the run to put high land on its left.
    for obj, offsets, _, heights in cliff_transects(m):
        length = spec['models'].get(obj['template'].casefold())
        if length is None or not spec['drop'][0] <= abs(heights[-1] - heights[0]) <= spec['drop'][1]:
            continue
        sign = 1 if heights[-1] > heights[0] else -1
        mid = (heights[0] + heights[-1]) / 2
        crossings = [a + (b - a) * (mid - low) / (high - low)
                     for (a, low), (b, high) in pairwise(zip(offsets, heights)) if (low < mid) != (high < mid)]
        if len(crossings) == 1:
            c, s = math.cos(obj['angle']), math.sin(obj['angle'])
            center = np.array([obj['x'], obj['y']]) + crossings[0] * np.array([-s, c])
            arm = sign * length / 2 * np.array([c, s])
            yield np.array([center - arm, center + arm])


def _woods(m, objects, spec):
    counts = np.zeros(m.height.shape)
    trees = [obj['cell'] for obj, family in objects if family == 'trees']
    if trees:
        np.add.at(counts, tuple(np.array(trees).T), 1)
    radius, count = spec['grove']
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    return nd.convolve(counts, (x*x + y*y <= radius*radius).astype(int)) >= count


def _segments(m, spec, forest):
    kind = spec['kind']
    markers = None
    if kind == 'shore' and 'shore_markers' in spec:
        markers = cKDTree(np.array([(o['x'], o['y']) for o in m.objects
                                    if re.search(spec['shore_markers'], o['template'], re.I)]).reshape(-1, 2))
    if kind == 'street' and 'model' in spec:
        paths = _straight_streets(m, spec)
    elif kind == 'cliff_top':
        paths = _crests(m, spec)
    elif kind == 'forest_edge':
        paths = _contours(forest)
    elif kind == 'ramp_head':
        grade = np.hypot(*np.gradient(m.height))
        low, high = spec['grade']
        ramps = nd.binary_opening((grade >= low) & (grade <= high) & m.passable & ~m.water)
        paths = _contours(ramps, reverse=True)
    else:
        paths = _contours(m.roads if kind == 'street' else m.water, reverse=True)
    run = 0
    for points in paths:
        start = 0.
        for a, b in pairwise(points):
            length = math.dist(a, b)
            if not length:
                continue
            tangent = (b - a) / length
            inward = np.array([-tangent[1], tangent[0]])
            center = (a + b) / 2
            j, i = np.rint(center[::-1] / CELL).astype(int)
            h, w = m.height.shape
            keep = not spec.get('playable', True) or (0 <= i < w and 0 <= j < h and m.playable[j, i])
            if markers is not None:
                keep &= (markers.query(center)[0] <= spec['marker_distance']) == spec.get('hard_shore', False)
            if kind == 'ramp_head':
                down, lip, top = m.heights(center + np.array([-65, 10, 40])[:, None] * inward)
                keep &= lip - down >= spec['rise'] and abs(top - lip) <= CELL / 2
            if keep:
                yield run, start, a, tangent, inward, length
                start += length
            elif start:
                run += 1
                start = 0.
        run += 1


def measure(objects, segments, band, accept=None):
    """Project onto the nearest eligible directed segment exactly once per object."""
    if not segments:
        return []
    runs, starts, origins, tangents, normals, lengths = map(np.asarray, zip(*segments))
    rows = []
    for obj, family in objects:
        delta = np.array([obj['x'], obj['y']]) - origins
        along = np.sum(delta * tangents, axis=1)
        depth = np.sum(delta * normals, axis=1)
        hit = np.flatnonzero((along >= 0) & (along <= lengths) & (depth >= band[0]) & (depth <= band[1]))
        for i in hit[np.argsort(depth[hit], kind='stable')]:
            if accept is None or accept(obj, origins[i] + tangents[i] * along[i], normals[i]):
                rows.append((int(runs[i]), float(starts[i] + along[i]), float(depth[i]), family, obj['template']))
                break
    return rows


def _quartiles(values):
    return [round(float(v), 1) for v in np.percentile(values, [25, 50, 75])] if len(values) else []


def _sample(m, spec, families):
    families = families | spec.get('match', {})
    pattern = [(key, re.compile(families[key], re.I)) for key in spec['families']]
    objects = []
    h, w = m.height.shape
    for obj in m.objects:
        j, i = obj['cell']
        if _neutral(obj) and 0 <= j < h and 0 <= i < w and not NON_SCENE.search(obj['template'].lower()):
            if family := next((key for key, rx in pattern if rx.search(obj['template'])), None):
                objects.append((obj, family))
    forest = _woods(m, objects, spec) if spec['kind'] == 'forest_edge' else None
    segments = list(_segments(m, spec, forest))

    def accept(obj, at, inward):
        j, i = obj['cell']
        if m.water[j, i] or (spec.get('playable', True) and not m.playable[j, i]):
            return False
        if forest is not None:
            return bool(forest[j, i])
        if spec['kind'] in {'street', 'cliff_top', 'ramp_head'}:
            xy = [obj['x'], obj['y']]
            base = at + inward * spec.get('grade_offset', 0)
            here, level = m.heights([xy, base], order=0)
            return abs(here + obj['z'] * 1.12 - level) <= spec.get('height_tolerance', CELL)
        return True

    rows = measure(objects, segments, spec['band'], accept)
    stations = defaultdict(list)
    for run, along, _, _, _ in rows:
        stations[run].append(along)
    gaps = [gap for positions in stations.values() for gap in np.diff(sorted(positions))]
    lengths = Counter()
    for run, _, _, _, _, length in segments:
        lengths[run] += length
    return rows, gaps, m.source | dict(runs=len(lengths), occupied=len(stations), count=len(rows), gaps=len(gaps),
                                       occupied_length=round(sum(lengths[r] for r in stations), 1),
                                       mix=Counter(row[3] for row in rows))


def _profile(observations):
    rows = [row for group, _, _ in observations for row in group]
    gaps = [gap for _, group, _ in observations for gap in group]
    sources = [entry for _, _, entry in observations]
    counts = Counter(row[3] for row in rows)
    distances = {family: _quartiles([row[2] for row in rows if row[3] == family]) for family in counts}
    spacing = _quartiles(gaps)
    pitch = round(sum(src['occupied_length'] for src in sources) / len(rows), 1) if rows else None
    return dict(distance=distances, spacing=spacing, pitch=pitch, mix=counts, maps=sources), rows


def _placement(profile, rows, kit, library, families):
    assets = library['kits'][kit]
    safe = {p['template'].casefold(): p['template'] for category in ('props', 'destructibles') for p in assets[category]
            if library['blocking'].get(p['template'].casefold(), {}).get('cls') in NO_PATH_BLOCK}
    mix = {}
    for family, count in profile['mix'].items():
        native = Counter(safe[template.casefold()] for _, _, _, role, template in rows
                         if role == family and template.casefold() in safe)
        palette = native or dict.fromkeys(sorted(t for t in safe.values() if re.search(families[family], t, re.I)), 1)
        if palette:
            low, _, high = profile['distance'][family]
            depths = [row[2] for row in rows if row[3] == family]
            outer = round(float(np.percentile(depths, 95)), 1)
            mix[family] = dict(count=count, bands=[[low, high], [high, outer]], templates=palette)
    return dict(pitch=round(max(profile['pitch'], profile['spacing'][1])), families=mix)


def mine(spec, load, library, styles):
    """Use the first source kit with sufficient independent support; record every attempt."""
    families = spec['families']
    seen = {}
    for request in spec['edges']:
        kit, kind, role = (request[key] for key in ('kit', 'kind', 'role'))
        attempts = []
        placement = None
        for donor in [kit, *request.get('donors', ())]:
            source = spec['kits'].get(donor, {})
            rule = spec['kinds'][kind] | spec.get('roles', {}).get(role, {}) | source.get('kinds', {}).get(kind, {})
            key = donor, kind, role
            if key not in seen:
                samples = source.get('maps', ()) if kind != 'cliff_top' or rule.get('models') else ()
                observations = {}
                for name in samples:
                    m = load(name, kind == 'street' and 'model' not in rule)
                    digest = m.source['sha256']
                    if digest not in observations:
                        observations[digest] = _sample(m, rule, families)
                seen[key] = _profile(observations.values())
            profile, rows = seen[key]
            support = [sum(m['count'] > 0 for m in profile['maps']), len(rows), sum(m['gaps'] for m in profile['maps'])]
            trusted = all(a >= b for a, b in zip(support, spec['min_samples']))
            attempts.append(profile | dict(kit=donor, support=support, trusted=trusted))
            if trusted:
                if request.get('apply', True):
                    placement = _placement(profile, rows, kit, library, families)
                break
        entry = styles.setdefault(kit, {}).setdefault('edges', {}).setdefault(role, {})
        entry['measurement'] = dict(kind=kind, minimum=spec['min_samples'], attempts=attempts,
                                    applied=bool(placement and placement['families']))
        if entry['measurement']['applied']:
            entry['profile'] = placement
        print(kit, kind, [(a['kit'], a['support']) for a in attempts], entry['measurement']['applied'], flush=True)
    return styles


def mine_cliffs(spec, games, sage):
    """Rebuild the probe 2a rows. Archives are ordered so the first copy of a map wins."""
    rows, seen = [], set()
    for edition, archive in spec['archives']:
        game = games[edition]
        source = edition if archive == 'MapsCampaign.big' else f'{edition}:{archive}'
        for inner, _, _ in big.read_index(game / 'Data' / archive):
            name = inner.split('\\')[-1].removesuffix('.map')
            if not inner.lower().endswith('.map') or name in seen:
                continue
            seen.add(name)
            m = retail.read_map(game, sage, {}, dict(archive=archive, inner=inner), None)
            for obj, distances, x, y in cliff_transects(m):
                sx, sy = ({str(k): float(v) if np.isfinite(v) else None for k, v in zip(distances, axis)}
                          for axis in (x, y))
                rows.append(dict(map=name, src=source, t=obj['template'], x=obj['x'], y=obj['y'], z=obj['z'],
                                 a=obj['angle'], sx=sx, sy=sy, name=str(obj['props'].get('objectName', ''))))
    return rows


def mine_borrowing(rules, rows, library):
    """Publish borrowing only for a measured, buildable donor with a retail witness."""
    metrics = cliff_measurements(rows)
    for rule in rules:
        donor = library['kits'][rule['from']]
        template = rule['template']
        measured = metrics[template.casefold()]
        if not (rule['kit'] in library['kits'] and any(p['template'] == template for p in donor['props'])
                and rule['map'] in measured['maps'] and measured['height_steps'] and measured['length']
                and measured['offset_y'] is not None):
            raise ValueError(f'Cliff has no buildable witness: {rule}')
        yield rule


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    path = parser.parse_args().spec
    spec = json.loads(path.read_bytes())
    work = Path(labpaths.WORK)
    sage = Path(labpaths.SDK3) / 'SageXML'
    games = {edition: Path(archive).parents[1] for edition, archive in mapstudy.ARCHIVES.items()}
    library = build_library(sage, work)
    if 'cliffs' in spec:
        rows = mine_cliffs(spec['cliffs'], games, sage)
        borrowing = list(mine_borrowing(spec['cliffs']['borrowing'], rows, library))
        _write(path.parent / 'cliffs.json', rows)
        _write(path.parent / 'cliff_borrowing.json', borrowing)
    if 'edges' in spec:
        catalogue = sdk_objects(sage)
        # Process one retail map at a time; retain only the derived observations across treatments.
        def load(name, roads):
            source = spec['maps'][name]
            return retail.read_map(games[source['edition']], sage, catalogue, source,
                                   spec.get('parking_models', {}) if roads else None)

        base = json.loads((path.parent / spec['base']).read_bytes())
        _write(path.parent / 'dressing.json', mine(spec, load, library, base))


if __name__ == '__main__':
    main()
