"""Import the two pinned OpenStudio(R) geometry files, in metres."""
from pathlib import Path
import re
from collections import defaultdict
from hashlib import sha256
from dataclasses import dataclass
from itertools import chain

OUT = Path(__file__).resolve().parents[2] / 'public' / 'building-study'
SOURCES = OUT / 'sources'
CHECKSUM = {
    'PrimarySchool': 'b8150a866114eba7050e4da2a7d7d7d7c8875ea8db9101166e8fb79243a726b0',
    'MidriseApartment': '0fb375dfbd5a84e94965c00ac5143d2102ce395dea87e1f6168c41f1826150d9',
}


@dataclass
class Face:
    space: str
    kind: str
    outside: bool
    bounds: tuple


def read_model(name):
    """The pinned files use axis-aligned surfaces in unrotated local spaces."""
    raw = (SOURCES / ('ASHRAE' + name + '.osm')).read_bytes()
    if sha256(raw).hexdigest() != CHECKSUM[name]:
        raise ValueError('Review origins, vertex order and room names for the new model')
    groups = defaultdict(list)
    for block in re.sub('!.*', '', raw.decode()).split(';'):
        tag, *fields = map(str.strip, block.split(','))
        groups[tag].append(fields)
    spaces = {row[0]: row for row in groups['OS:Space']}
    walls = {row[0]: row for row in groups['OS:Surface']}
    result = []
    for row in chain(walls.values(), groups['OS:SubSurface']):
        parent = walls.get(row[4], row)
        space = spaces[parent[4]]
        assert not float(space[5] or '0')
        pts = list(zip(*[iter(map(float, row[11:]))] * 3))
        bounds = tuple(round(float(space[6+i]) + f(p[i] for p in pts), 4)
                       for f in [min, max] for i in range(3))
        assert len(pts) == 4 and sum(bounds[i] == bounds[i+3] for i in range(3)) == 1
        result.append(Face(space[1].split('_ZN_')[0], row[2], parent[5] == 'Outdoors', bounds))
    return result


school = read_model('PrimarySchool')
apartments = read_model('MidriseApartment')
floors = {f.space: f.bounds for f in school if f.kind == 'Floor'}
south, north, corridor = 'Corner_Class_1_Pod_1', 'Corner_Class_2_Pod_1', 'Corridor_Pod_1'
x0, y0, _, x1, y1, _ = floors[south]
x2, y2, _, x3, y3, _ = floors[north]
cx, cy, _, cx1, cy1, _ = floors[corridor]
assert (x0, x1, y1, y2) == (x2, x3, cy, cy1) and cx == x0 and cx1 >= x1
W, D, H = x1 - x0, y3 - y0, next(f.bounds[2] for f in school if f.space == south and f.kind == 'RoofCeiling')
assert (W, D, H, cy, cy1) == (11, 21, 4, 9, 12)
if __name__ == '__main__':
    for model in (school, apartments):
        print(len({f.space for f in model}), 'spaces', len(model), 'surfaces and openings')
