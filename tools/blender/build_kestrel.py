"""Build the Kestrel's detail parts in Blender and export them for the Mars Explorer.

Run:  blender -b --python tools/blender/build_kestrel.py
Writes explorer/models/kestrel.glb (what the game loads) and tools/blender/kestrel.blend (to edit by hand).

Coordinates are the game's ship frame: x right, y up, -z forward (nose at z = -10.6, nozzles at z ~ 9).
The hull, canopy, wings, gear and cockpit are built in the game itself; these are the parts that sit on them:
blended wing-root fairings, shoulder intakes, swept tail fins with hinged rudders, and variable exhaust nozzles.

Moving parts are exported apart so the game can animate them:
  * "Nozzle petal" is one petal, with its hinge at the origin. The game draws 18 per engine (instanced)
    and swings them open with thrust. extras: hingeR, hingeZ, count.
  * "Rudder -1" / "Rudder 1" sit at a point on their hinge line. extras: hinge = axis in ship coordinates.
Shapes follow the original detail script made for this project (wing roots, intakes, fins, nozzles), reworked
so that the moving pieces are separate and the fins are cut at a real hinge line.
"""
from pathlib import Path
import math, struct, tempfile, zlib
import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT_GLB = ROOT / "explorer" / "models" / "kestrel.glb"
OUT_BLEND = ROOT / "tools" / "blender" / "kestrel.blend"
OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

pi, sin, cos, exp = math.pi, math.sin, math.cos, math.exp
def clamp(x): return max(0.0, min(1.0, x))
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)
def linear(k, stops):
    for (a, v), (b, w) in zip(stops, stops[1:]):
        if k <= b: return v + (w - v) * clamp((k - a) / (b - a))
    return stops[-1][1]
def blender(p): return (p[0], -p[2], p[1])          # game (x, y, z) -> Blender (x, -z, y); glTF export maps it back
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def norm(a): l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2); return (a[0] / l, a[1] / l, a[2] / l)
def srgb(n):
    v = n / 255
    return ((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92

def material(name, hexcolor, metal, rough, emission=0):
    c = tuple(srgb(int(hexcolor[i:i + 2], 16)) for i in (0, 2, 4)) + (1,)
    m = bpy.data.materials.new(name); m.diffuse_color = c; m.use_nodes = True
    m.use_backface_culling = False                     # thin shells (petals, fairing lips) are seen from both sides
    p = m.node_tree.nodes.get('Principled BSDF')
    for key, val in (('Base Color', c), ('Metallic', metal), ('Roughness', rough)): p.inputs[key].default_value = val
    if emission:
        p.inputs['Emission Color'].default_value = c; p.inputs['Emission Strength'].default_value = emission
    return m

ivory = material('Ceramic enamel', 'd5d3c9', .23, .37)
alloy = material('Brushed alloy', '8c9295', .69, .36)
graphite = material('Graphite ceramic', '394048', .43, .57)
titanium = material('Heat stained titanium', '937a68', .72, .38)
blue = material('Tempered edges', '536074', .71, .42)
black = material('Carbon throat', '25292c', .19, .76)
accent = material('Flight orange', 'ce652c', .27, .45)
fire = material('Igniter ring', '80caf2', .1, .38, 1.35)

def panel_normal_map(mat):
    """A 256 px tile of panel seams and corner rivets, baked to a tangent-space normal map and packed in."""
    n = 256
    def height(x, y):
        dx = min(x, n - x); dy = min(y, n - y); edge = min(dx, dy)
        return -.98 * exp(-(edge / 1.1) ** 2) - .35 * exp(-((math.hypot(dx - 7, dy - 7) - 1.75) / .8) ** 2)
    hts = [[height(x, y) for x in range(n)] for y in range(n)]
    raw = bytearray()
    for y in range(n):
        raw.append(0)
        for x in range(n):
            dx = hts[y][(x - 1) % n] - hts[y][(x + 1) % n]; dy = hts[(y + 1) % n][x] - hts[(y - 1) % n][x]
            l = math.sqrt(dx * dx + dy * dy + 1); raw.extend(round(127.5 * (1 + k / l)) for k in (dx, dy, 1))
    def chunk(tag, data): return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path = Path(tempfile.gettempdir()) / 'kestrel-panels-normal.png'
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', n, n, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))
    im = bpy.data.images.load(str(path)); im.colorspace_settings.name = 'Non-Color'; im.pack(); im.name = 'panels-normal'
    im.filepath_raw = '//panels-normal.png'; path.unlink(missing_ok=True)       # packed: keep no link to the temp file
    t = mat.node_tree; tex = t.nodes.new('ShaderNodeTexImage'); tex.image = im
    nm = t.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = .55
    t.links.new(tex.outputs['Color'], nm.inputs['Color']); t.links.new(nm.outputs['Normal'], t.nodes.get('Principled BSDF').inputs['Normal'])
panel_normal_map(ivory)

collection = bpy.data.collections.new('Kestrel parts'); bpy.context.scene.collection.children.link(collection)

class Part:
    """Quad surfaces from parametric functions point(u, v) in ship coordinates, a finish (material) per quad."""
    def __init__(self): self.vertices, self.faces, self.materials, self.ids, self.uvs = [], [], [], [], []
    def surface(self, n, m, point, finish, closed=False, flip=False, tiles=(1, 1)):
        start = len(self.vertices); width = n if closed else n + 1
        for j in range(m + 1):
            for i in range(width): self.vertices.append(point(i / n, j / m))
        for j in range(m):
            for i in range(n):
                a = start + j * width + i; b = start + j * width + (i + 1) % width
                face = [a, b, b + width, a + width]
                uv = [(i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m)]
                mat = finish((i + .5) / n, (j + .5) / m) if callable(finish) else finish
                if mat not in self.materials: self.materials.append(mat)
                self.faces.append(face[::-1] if flip else face); self.ids.append(self.materials.index(mat))
                self.uvs.append([(u * tiles[0], v * tiles[1]) for u, v in (uv[::-1] if flip else uv)])
    def build(self, name, origin=(0, 0, 0), extras=None):
        verts = [blender(sub(p, origin)) for p in self.vertices]
        data = bpy.data.meshes.new(name); data.from_pydata(verts, [], self.faces); data.update()
        for mat in self.materials: data.materials.append(mat)
        uv = data.uv_layers.new(name='Surface')
        for face, mid, coords in zip(data.polygons, self.ids, self.uvs):
            face.material_index = mid; face.use_smooth = True
            for index, co in zip(face.loop_indices, coords): uv.data[index].uv = co
        obj = bpy.data.objects.new(name, data); collection.objects.link(obj); obj.location = blender(origin)
        for k, v in (extras or {}).items(): obj[k] = v
        return obj

ENG_X = .82
for side in (-1, 1):
    # ---- blended wing root: thick at the spine, flattening into the unequal wings
    fair = Part()
    def wingroot(u, v, side=side):
        t = 2 * pi * u; reach = 3.0 if side < 0 else 2.55
        x = side * (.70 + reach * v); lead = -4.15 + 3.00 * smooth(v); tail = 5.75 - 4.45 * smooth(v)
        z = lead + (tail - lead) * (.5 + .5 * cos(t)); mid = .24 * (1 - v) ** 2 - .12 * v
        h = (.63 * (1 - v) ** 1.85 + .08 * (1 - v) + .052) * (1 - .18 * cos(t))
        return x, mid + h * sin(t), z
    def wingfinish(u, v):
        if u > .50: return graphite
        if .72 < v < .81 and .17 < u < .38: return accent
        if .82 < v < .85 and .17 < u < .38: return graphite
        return ivory
    fair.surface(64, 36, wingroot, wingfinish, True, side > 0, (4, 2))
    for u0, u1, v0, v1 in ((.085, .225, .21, .53), (.115, .235, .56, .69), (.264, .370, .52, .67)):   # raised access panels
        def panel(u, v, u0=u0, u1=u1, v0=v0, v1=v1):
            margin = .008 * abs(2 * v - 1) ** 5
            x, y, z = wingroot(u0 + margin + (u1 - u0 - 2 * margin) * u, v0 + (v1 - v0) * v)
            return x, y + .013 + .014 * sin(pi * u) * sin(pi * v), z
        fair.surface(16, 12, panel, lambda u, v: alloy if min(u, 1 - u, v, 1 - v) < .064 else ivory, flip=side > 0)
    for j in range(6):                                                                                 # drain slots
        def slot(u, v, j=j):
            x, y, z = wingroot(.101 + j * .014 + .007 * u, .27 + .16 * v)
            return x, y + .034 + .015 * sin(pi * u), z
        fair.surface(3, 8, slot, graphite, flip=side > 0)
    fair.build('Wing root %d' % side)

    # ---- shoulder intake: a flared duct with a dark throat
    inlet = Part()
    def duct(u, v, side=side):
        a = 2 * pi * u
        width = linear(v, [(0, .23), (.10, .31), (.28, .34), (.68, .30), (1, .19)])
        height = linear(v, [(0, .16), (.10, .207), (.28, .185), (.68, .135), (1, .06)])
        return side * (1.70 + .14 * sin(v * pi) + width * cos(a)), .42 - .27 * v + height * sin(a), -2.25 + 3.46 * v + .32 * cos(a)
    inlet.surface(40, 20, duct, lambda u, v: titanium if v < .05 else (ivory if u < .5 else graphite), True, side < 0)
    def throat(u, v, side=side):
        a = 2 * pi * u; s = 1 - .93 * v
        return side * (1.70 + .224 * s * cos(a)), .42 + .154 * s * sin(a), -2.245 + .32 * s * cos(a) + .045 * v
    inlet.surface(40, 5, throat, black, True, side > 0)
    inlet.build('Intake %d' % side)

    # ---- exhaust body: casing, bands, a dark divergent duct, turbine blades and the igniter ring (petals apart)
    body = Part(); x = ENG_X * side
    def lathe(stations, mat, n=48):
        for (z, r), (end, rr) in zip(stations, stations[1:]):
            body.surface(n, 1, lambda u, v, z=z, r=r, end=end, rr=rr: (x + (r + (rr - r) * v) * cos(2 * pi * u), .06 + (r + (rr - r) * v) * sin(2 * pi * u), z + (end - z) * v), mat, True)
    lathe([(6.27, .54), (6.48, .67), (7.13, .685), (7.53, .62), (7.80, .61), (8.21, .55)], graphite)
    for z, r in ((6.60, .677), (7.24, .665), (7.64, .622)):
        lathe([(z, r), (z + .026, r + .021), (z + .095, r + .021), (z + .12, r - .003)], titanium)
    lathe([(7.78, .57), (8.27, .59), (8.80, .64), (9.35, .70), (9.35, .65), (9.02, .57), (8.76, .48), (8.70, .47)], black)
    for j in range(18):
        def blade(u, v, j=j):
            angle = 2 * pi * (j + u * .36 + .6 * v) / 18; r = .18 + .28 * v
            return x + r * cos(angle), .06 + r * sin(angle), 8.805 + .065 * u + .045 * v
        body.surface(2, 4, blade, alloy, flip=True)
    lathe([(8.94, .509), (8.90, .486), (8.76, .465)], graphite)
    lathe([(8.775, .464), (8.785, .452), (8.785, .427), (8.775, .419)], fire)
    lathe([(8.80, .170), (8.88, .123), (8.92, .025), (8.92, .001)], graphite)
    body.build('Exhaust %d' % side)

    # ---- tail fin, cut at 70 % chord into a fixed fin and a rudder (a 1 % chord gap between them)
    h = 2.5 if side < 0 else 1.3
    def foil(a, v, side=side, h=h):                   # a: angle round the section (0 = trailing edge, pi = leading)
        cant = .32; reach = h * v; lead = 4.0 + 2.42 * h / 2.6 * v
        trail = 7.12 + .55 * v if side < 0 else 7.12 - .93 * v
        thick = (.25 * (1 - v) ** 1.7 + .066) * (1 - .24 * cos(a))
        return side * (.92 + sin(cant) * reach + thick * sin(a)), .55 + reach * cos(cant), lead + (trail - lead) * (.5 + .5 * cos(a))
    def finmat(a, v):
        u = (a / (2 * pi)) % 1
        if v > .94: return graphite
        if .78 < v < .86: return accent
        return ivory if u < .48 or u > .55 else graphite
    A_FIN, A_RUD = math.acos(2 * .70 - 1), math.acos(2 * .71 - 1)   # chord .70 (fin's back edge), .71 (rudder's front)
    fin = Part()
    fa = lambda u: A_FIN + (2 * pi - 2 * A_FIN) * u
    fin.surface(36, 24, lambda u, v: foil(fa(u), v), lambda u, v: finmat(fa(u), v), False, side < 0, (2, 2))
    fin.surface(1, 24, lambda u, v: foil(A_FIN if u == 0 else -A_FIN, v), graphite, False, side > 0)          # hinge face
    fin.surface(18, 2, lambda u, v: (lambda p, q: (p[0] + (q[0] - p[0]) * v, p[1] + .012 * sin(pi * v), p[2] + (q[2] - p[2]) * v))(foil(A_FIN + (pi - A_FIN) * u, 1), foil(-(A_FIN + (pi - A_FIN) * u), 1)), graphite, False, side < 0)
    fin.build('Fin %d' % side)
    # rudder: built about a point on its hinge line, with the hinge axis stored for the game
    def mid(f, v):                                     # chord line point at chord fraction f
        p = foil(pi / 2, v); q = foil(-pi / 2, v)
        z = foil(math.acos(2 * f - 1), v)[2]
        return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z)
    h0, h1 = mid(.715, 0), mid(.715, 1); axis = norm(sub(h1, h0))
    rud = Part()
    ra = lambda u: -A_RUD + 2 * A_RUD * u
    rud.surface(16, 24, lambda u, v: foil(ra(u), v), lambda u, v: graphite if v > .94 else (accent if .78 < v < .86 else ivory), False, side < 0, (1, 2))
    rud.surface(1, 24, lambda u, v: foil(-A_RUD if u == 0 else A_RUD, v), graphite, False, side > 0)
    rud.surface(8, 2, lambda u, v: (lambda p, q: (p[0] + (q[0] - p[0]) * v, p[1] + .012 * sin(pi * v), p[2] + (q[2] - p[2]) * v))(foil(A_RUD * u, 1), foil(-A_RUD * u, 1)), graphite, False, side < 0)
    rud.build('Rudder %d' % side, origin=h0, extras={'hinge': list(axis)})

# ---- one nozzle petal, hinged at the origin; the game places 18 per engine round the axis
hingeR, hingeZ = .594 + .032, 8.12
petal = Part()
def petal_pt(u, v):
    angle = 2 * pi * ((u - .5) * (.94 + .20 * sin(pi * v)) + .12 * v) / 18
    r = .594 + .121 * v + .032 * sin(pi * u) ** .65 + .011 * sin(v * pi)
    z = 8.12 + 1.22 * v - .080 * v ** 6 * (abs(2 * u - 1) ** 3) + .025 * cos(u * pi)
    return r * cos(angle), r * sin(angle), z            # about the engine axis; translated below
petal.surface(5, 8, petal_pt, lambda u, v: blue if u < .20 else (graphite if v < .23 else titanium))
petal.build('Nozzle petal', origin=(hingeR, 0, hingeZ), extras={'hingeR': hingeR, 'hingeZ': hingeZ, 'count': 18, 'engineX': ENG_X, 'engineY': .06})

bpy.ops.object.select_all(action='DESELECT')
for o in collection.objects: o.select_set(True)
bpy.context.view_layer.objects.active = next(iter(collection.objects))
bpy.ops.export_scene.gltf(filepath=str(OUT_GLB), export_format='GLB', use_selection=True, export_extras=True, export_yup=True,
                          export_animations=False, export_tangents=False, export_cameras=False, export_lights=False)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), compress=True)
print('KESTREL OK', len(collection.objects), 'objects ->', OUT_GLB, flush=True)
