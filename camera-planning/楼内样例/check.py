"""Regression checks for the included models and the reference coverage masks."""
import json
import struct
from collections import Counter
from model import OUT, floors, apartments


assert len(floors) == 25
assert len({f.space for f in apartments}) == 27
data = json.loads((OUT / 'interior.json').read_text())
mask = data['mask']
assert len(mask) == 110 * 30
assert Counter(mask) == {'0': 58, '1': 506, '2': 478, '3': 1958, '4': 300}
for plan, expected in [(1, 2464), (2, 2436), (3, 2942)]:
    seen = sum(bool(int(cell) & plan) for cell in mask)
    assert seen == expected
    print(('A', 'B', 'A + B')[plan-1], seen, f'{seen / (len(mask)-mask.count("4")):.1%}')
for view in ('cut', 'plan', 'reverse'):
    o, x, y, z = data[view]
    for point in ((0, 0, 0), (0, 21, 0), (11, 21, 0), (11, 0, 0), *(c[0] for c in data['cameras'].values())):
        for i in (0, 1):
            assert 0 < o[i] + sum((axis[i]-o[i])*value for axis, value in zip((x,y,z), point)) < 1
for name in ('cut','plan','reverse','A','B','community'):
    assert (OUT / (name+'.jpg')).read_bytes().startswith(b'\xff\xd8')
glb = (OUT / 'interior.glb').read_bytes()
magic, version, size, chunk, kind = struct.unpack_from('<4sIII4s', glb)
assert (magic, version, size, kind) == (b'glTF', 2, len(glb), b'JSON')
nodes = {node['name'] for node in json.loads(glb[20:20+chunk])['nodes']}
assert {'Furniture 101', 'Furniture 102', 'Mounts', 'Obstructions'} <= nodes
assert not {'Full height', 'Ground'} & nodes
print('Geometry, coverage, projections, images and GLB checked.')
