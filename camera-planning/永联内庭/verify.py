"""Check the generated gallery without launching Blender or a browser."""
from html.parser import HTMLParser
from pathlib import Path
import json
import struct


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        name = dict(attrs).get('id')
        if name:
            assert name not in self.ids, name
            self.ids.add(name)


root = Path(__file__).resolve().parents[2]
assets = root / 'public' / 'yonglian'
page = Page()
page.feed((root / 'yonglian/index.html').read_text())
assert not page.ids.intersection({'place', 'height', 'pitch', 'fov'}), 'Slider id collision'
settings = json.loads((assets / 'views.json').read_text())
assert set(settings['views']) == {'hall', 'pergola', 'section', 'aerial', 'class', 'yard'}
for name, (eye, target, fov, width) in settings['views'].items():
    image = (assets / (name + '.jpg')).read_bytes()
    assert image.startswith(b'\xff\xd8') and image.endswith(b'\xff\xd9'), name
    assert len(eye) == len(target) == 3 and eye != target and bool(fov) != bool(width)
assert (assets / 'yonglian.blend').stat().st_size > 100000
model = assets / 'yonglian.glb'
with model.open('rb') as glb:
    magic, version, size, length, chunk = struct.unpack('<4sIII4s', glb.read(20))
    assert (magic, version, size, chunk) == (b'glTF', 2, model.stat().st_size, b'JSON')
    scene = json.loads(glb.read(length))
groups = {node['name'] for node in scene['nodes'] if 'mesh' in node}
assert groups.issuperset(settings['section'])
assert groups.issuperset({'Gallery', 'Pergola', 'Wings', 'Links', 'Atrium', 'Garden'})
assert any(mat['name'] == 'glazing' for mat in scene['materials'])
assert 'href="/yonglian/index.html"' in (root / 'public/camera-planning/index.html').read_text()
print('OK: gallery, six images, model groups, glazing, camera presets, navigation and control ids')
