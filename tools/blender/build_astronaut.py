"""Build the explorer's astronaut (an original Mars surface suit) in Blender and export it for the game.

Run:  blender -b --factory-startup --python tools/blender/build_astronaut.py
Writes explorer/models/astronaut.glb (what the game loads) and tools/blender/astronaut.blend (to edit by hand).

Coordinates are the game's astronaut frame: x right, y up, -z forward, metres, soles at y = 0, 1.87 m to the helmet top.
The suit is built like a real EVA suit: rigid segments (hard upper torso, helmet, boots) and fabric limbs joined by
bearings and convolutes (bellows). Each segment is its own object with its origin on the joint it turns about, so the
game hangs it on that bone; the bellows reach past the joint both ways, so bent limbs never show a gap.
Objects carry an extra 'seg' naming their bone:
  pelvis, torso, helmet, upperarm/forearm/glove (side -1 left, 1 right), thigh/shin/boot (side -1, 1).
Joint positions (the game's bones use the same numbers):
  hips (0, .95, 0) · neck (0, 1.57, 0) · shoulder (±.26, 1.49, 0) · elbow (±.26, 1.19, 0) · wrist (±.26, .92, 0)
  hip joint (±.10, .91, 0) · knee (±.10, .46, 0) · ankle (±.10, .09, 0)
"""
from pathlib import Path
import math, struct, tempfile, zlib
import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT_GLB = ROOT / "explorer" / "models" / "astronaut.glb"
OUT_BLEND = ROOT / "tools" / "blender" / "astronaut.blend"
OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

pi, sin, cos = math.pi, math.sin, math.cos
def blender(p): return (p[0], -p[2], p[1])          # game (x, y, z) -> Blender (x, -z, y); the glTF export maps it back
def add3(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub3(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul3(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def dot3(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def norm(a): l = math.sqrt(dot3(a, a)); return (a[0] / l, a[1] / l, a[2] / l)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def basis(axis):
    a = norm(axis); t = (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0)
    u = norm(cross(a, t)); return a, u, cross(a, u)
def srgb(n):
    v = n / 255
    return ((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92
def spow(x, p): return math.copysign(abs(x) ** p, x)

def material(name, hexcolor, metal, rough, emission=0):
    c = tuple(srgb(int(hexcolor[i:i + 2], 16)) for i in (0, 2, 4)) + (1,)
    m = bpy.data.materials.new(name); m.diffuse_color = c; m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    for key, val in (('Base Color', c), ('Metallic', metal), ('Roughness', rough)): p.inputs[key].default_value = val
    if emission:
        p.inputs['Emission Color'].default_value = c; p.inputs['Emission Strength'].default_value = emission
    return m

fabric = material('Suit fabric', 'e9e5db', 0, .92)          # white outer layer (the game swaps nothing here)
fabricD = material('Suit fabric dark', 'b9b4a8', 0, .95)    # convolutes: a shade darker so the bellows read
shell = material('Hard shell', 'f2f0ea', .05, .34)
metal = material('Bearing metal', '7f858c', .85, .28)
rubber = material('Boot rubber', '2c2d30', 0, .82)
glove = material('Glove grey', '9a9c9f', 0, .72)
pack = material('Pack shell', 'dedbd2', .05, .42)
dark = material('Dark hardware', '34383d', .5, .5)
band = material('Mission band', 'd2652c', 0, .6)           # the game turns this blue on friends' suits
visor = material('Visor gold', 'c99c48', 1, .05)
lens = material('Lamp lens', '262420', 0, .3)              # the game lights it with the lamp
led = [material('LED blue', '31d0ff', 0, .4, 3), material('LED green', '6dff7a', 0, .4, 3), material('LED amber', 'ffb040', 0, .4, 3)]

def weave_normal_map(mat, strength=.6):
    """A 128 px ripstop weave (fine threads, a stronger grid every 16 px) baked to a tangent-space normal map."""
    n = 128
    def height(x, y):
        w = .25 * (sin(2 * pi * x / 4) * sin(2 * pi * y / 4))
        g = min(x % 16, 16 - x % 16, y % 16, 16 - y % 16)
        return w + .9 * math.exp(-(g / .9) ** 2)
    hts = [[height(x, y) for x in range(n)] for y in range(n)]
    raw = bytearray()
    for y in range(n):
        raw.append(0)
        for x in range(n):
            dx = hts[y][(x - 1) % n] - hts[y][(x + 1) % n]; dy = hts[(y + 1) % n][x] - hts[(y - 1) % n][x]
            l = math.sqrt(dx * dx + dy * dy + 1); raw.extend(round(127.5 * (1 + k / l)) for k in (dx, dy, 1))
    def chunk(tag, data): return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path = Path(tempfile.gettempdir()) / 'astronaut-weave-normal.png'
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', n, n, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))
    im = bpy.data.images.get('weave-normal')
    if im is None:
        im = bpy.data.images.load(str(path)); im.colorspace_settings.name = 'Non-Color'; im.pack(); im.name = 'weave-normal'
        im.filepath_raw = '//weave-normal.png'
    path.unlink(missing_ok=True)                                 # packed: no link to the temp file is kept
    t = mat.node_tree; tex = t.nodes.new('ShaderNodeTexImage'); tex.image = im
    nm = t.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = strength
    t.links.new(tex.outputs['Color'], nm.inputs['Color']); t.links.new(nm.outputs['Normal'], t.nodes.get('Principled BSDF').inputs['Normal'])
weave_normal_map(fabric); weave_normal_map(fabricD, .8)

collection = bpy.data.collections.new('Astronaut'); bpy.context.scene.collection.children.link(collection)

class Part:
    """Quad surfaces from parametric functions point(u, v), one material per surface."""
    def __init__(self): self.vertices, self.faces, self.materials, self.ids, self.uvs, self.smooth = [], [], [], [], [], []
    def surface(self, n, m, point, mat, closed=False, flip=False, tiles=(1, 1), smooth=True):
        start = len(self.vertices); width = n if closed else n + 1
        for j in range(m + 1):
            for i in range(width): self.vertices.append(point(i / n, j / m))
        if mat not in self.materials: self.materials.append(mat)
        for j in range(m):
            for i in range(n):
                a = start + j * width + i; b = start + j * width + (i + 1) % width
                face = [a, b, b + width, a + width]
                uv = [(i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m)]
                self.faces.append(face[::-1] if flip else face); self.ids.append(self.materials.index(mat)); self.smooth.append(smooth)
                self.uvs.append([(u * tiles[0], v * tiles[1]) for u, v in (uv[::-1] if flip else uv)])
    def build(self, name, origin, extras):
        verts = [blender(sub3(p, origin)) for p in self.vertices]
        data = bpy.data.meshes.new(name); data.from_pydata(verts, [], self.faces); data.update()
        for mat in self.materials: data.materials.append(mat)
        uv = data.uv_layers.new(name='Surface')
        for face, mid, coords, sm in zip(data.polygons, self.ids, self.uvs, self.smooth):
            face.material_index = mid; face.use_smooth = sm
            for index, co in zip(face.loop_indices, coords): uv.data[index].uv = co
        data.validate(); obj = bpy.data.objects.new(name, data); collection.objects.link(obj); obj.location = blender(origin)
        for k, v in extras.items(): obj[k] = v
        return obj

# ------------------------------------------------------------------ shape helpers
def revolve(part, c, axis, prof, mat, n=28, tiles=None):
    """Surface of revolution: prof = [(distance along the axis, radius), ...] about the axis through c."""
    a, u, v = basis(axis)
    L = sum(math.hypot(s1 - s0, r1 - r0) for (s0, r0), (s1, r1) in zip(prof, prof[1:]))
    acc = 0
    for (s0, r0), (s1, r1) in zip(prof, prof[1:]):
        seg = math.hypot(s1 - s0, r1 - r0)
        def pt(uu, vv, s0=s0, r0=r0, s1=s1, r1=r1):
            s = s0 + (s1 - s0) * vv; r = r0 + (r1 - r0) * vv; t = 2 * pi * uu
            return tuple(c[k] + a[k] * s + r * (cos(t) * u[k] + sin(t) * v[k]) for k in range(3))
        tl = tiles or (1, 1)
        part.surface(n, 1, pt, mat, True, tiles=(tl[0], max(1e-3, seg * tl[1])))
        acc += seg
def bellows(part, c, axis, r, length, ridges, amp, mat, n=28):
    """A convolute: 'ridges' soft folds along 'length' from c, radius r + up to amp."""
    k = ridges * 6
    prof = [(length * i / k, r + amp * (.5 - .5 * cos(2 * pi * i / 6))) for i in range(k + 1)]
    revolve(part, c, axis, prof, mat, n, tiles=(8, 30))
def capsule(part, p0, p1, r, mat, n=16):
    d = sub3(p1, p0); L = math.sqrt(dot3(d, d)); q = 4
    prof = [(-r + r * (1 - cos(pi / 2 * i / q)), r * sin(pi / 2 * i / q)) for i in range(q + 1)]
    prof += [(L + r * sin(pi / 2 * i / q), r * cos(pi / 2 * i / q)) for i in range(q + 1)]
    revolve(part, p0, d, prof, mat, n)
def ring(part, c, axis, r, w, t, mat, n=32):
    """A bearing ring: radius r to its inner face, w wide along the axis, standing t proud."""
    revolve(part, add3(c, mul3(norm(axis), -w / 2)), axis, [(0, r - .004), (0, r + t * .7), (w * .15, r + t), (w * .85, r + t), (w, r + t * .7), (w, r - .004)], mat, n)
def loft(part, secs, mat, n=32, axis='y', tiles=(6, 6), caps=True):
    """Superellipse sections along y (or z): (h, c1, c2, r1, r2, power). For axis y the section lies in x-z (c1=x, c2=z);
    for axis z in x-y (c1=x, c2=y). Ends are closed with a fan pulled to the centre."""
    if caps:
        h0, a0, b0, _, _, p0 = secs[0]; h1, a1, b1, _, _, p1 = secs[-1]
        secs = [(h0, a0, b0, 0, 0, p0)] + secs + [(h1, a1, b1, 0, 0, p1)]
    m = len(secs) - 1
    def pt(u, v):
        f = v * m; i = min(m - 1, int(f)); t = f - i
        s0, s1 = secs[i], secs[i + 1]; h, c1, c2, r1, r2, p = (s0[k] + (s1[k] - s0[k]) * t for k in range(6))
        a = 2 * pi * u; e = 2 / p
        x = c1 + r1 * spow(cos(a), e); w = c2 + r2 * spow(sin(a), e)
        return (x, h, w) if axis == 'y' else (x, w, h)
    part.surface(n, m, pt, mat, True, flip=(axis == 'z'), tiles=tiles)
def box(part, c, ax, mat):
    """A box from its centre and three half-extent vectors (flat shaded)."""
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (-1, 1):
            def pt(u, v, i=i, j=j, k=k, s=s): return add3(add3(add3(c, mul3(ax[i], s)), mul3(ax[j], 2 * u - 1)), mul3(ax[k], 2 * v - 1))
            part.surface(1, 1, pt, mat, flip=s < 0, smooth=False)
def rbox(part, c, hx, hy, hz, mat, p=5, n=24, rows=8):
    """A rounded box (superellipsoid-ish): superellipse sections along y with rounded top and bottom."""
    secs = []
    for i in range(rows + 1):
        t = -1 + 2 * i / rows; k = (1 - abs(t) ** p) ** (1 / p)
        secs.append((c[1] + hy * t, c[0], c[2], hx * k + 1e-4, hz * k + 1e-4, p))
    loft(part, secs, mat, n, caps=False)
def tube(part, pts, r, mat, n=12, ridged=0):
    """A hose along a polyline (each segment a rod; ridged hoses get a ring every 'ridged' metres)."""
    for p0, p1 in zip(pts, pts[1:]):
        d = sub3(p1, p0); L = math.sqrt(dot3(d, d))
        if ridged:
            k = max(2, int(L / ridged)); prof = []
            for i in range(k * 4 + 1): prof.append((L * i / (k * 4), r * (1 + .12 * (.5 - .5 * cos(2 * pi * i / 4)))))
            revolve(part, p0, d, [(0, 0)] + prof + [(L, 0)], mat, n)
        else: revolve(part, p0, d, [(0, 0), (0, r), (L, r), (L, 0)], mat, n)
        capsule(part, p1, add3(p1, (0, 1e-4, 0)), r, mat, n)
def bezier(p0, p1, p2, p3, k=10):
    out = []
    for i in range(k + 1):
        t = i / k; a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; d = t ** 3
        out.append(tuple(a * p0[j] + b * p1[j] + c * p2[j] + d * p3[j] for j in range(3)))
    return out
def sphere_patch(part, c, r, az0, az1, el0, el1, mat, n=24, m=12, sx=1, sy=1, sz=1):
    """Part of a sphere about c: azimuth from -z toward +x, elevation up. Scaled per axis."""
    def pt(u, v):
        az = az0 + (az1 - az0) * u; el = el0 + (el1 - el0) * v
        return (c[0] + r * sx * cos(el) * sin(az), c[1] + r * sy * sin(el), c[2] - r * sz * cos(el) * cos(az))
    part.surface(n, m, pt, mat)

Y = (0, 1, 0); DOWN = (0, -1, 0)
HIPS = (0, .95, 0); NECK = (0, 1.57, 0)
def side_pts(s): return dict(sh=(s * .26, 1.49, 0), el=(s * .26, 1.19, 0), wr=(s * .26, .92, 0), hp=(s * .10, .91, 0), kn=(s * .10, .46, 0), an=(s * .10, .09, 0))

# ------------------------------------------------------------------ pelvis: briefs, waist bearing, belt with pouches
P = Part()
loft(P, [(1.04, 0, .005, .175, .135, 2.6), (.97, 0, .005, .185, .14, 2.8), (.90, 0, .0, .19, .135, 2.8),
         (.84, 0, -.005, .16, .12, 2.4), (.79, 0, -.005, .09, .085, 2.0)], fabric, 32, tiles=(10, 4))
ring(P, (0, 1.02, .005), Y, .172, .035, .016, metal, 40)
loft(P, [(.995, 0, .005, .192, .147, 2.8), (.965, 0, .005, .195, .149, 2.8)], dark, 36, caps=False, tiles=(1, 1))
for s in (-1, 1):
    rbox(P, (s * .175, .93, .05), .03, .05, .045, dark, 4, 12, 6)                    # hip pouches
    box(P, (s * .205, .955, .05), ((.002, 0, 0), (0, .006, 0), (0, 0, .03)), band) if s > 0 else None
P.build('Pelvis', HIPS, {'seg': 'pelvis', 'side': 0})

# ------------------------------------------------------------------ torso: waist convolute, hard upper torso, chest unit,
# hoses, shoulder bearings, neck ring, life-support pack with tanks, radiator grille, antenna, handles
T = Part()
bellows(T, (0, 1.00, .005), Y, .158, .11, 3, .014, fabricD, 32)
loft(T, [(1.09, 0, .005, .185, .14, 2.6), (1.18, 0, 0, .205, .145, 2.7), (1.31, 0, -.008, .225, .152, 2.9),
         (1.43, 0, -.006, .235, .148, 3.1), (1.51, 0, 0, .222, .135, 3.0), (1.57, 0, .006, .17, .118, 2.6), (1.60, 0, .01, .12, .1, 2.2)],
     shell, 40, tiles=(1, 1))
ring(T, (0, 1.585, .01), Y, .118, .03, .014, metal, 40)                               # neck ring
for s in (-1, 1):
    ring(T, (s * .228, 1.47, -.005), (s, 0, 0), .078, .03, .014, metal, 32)        # shoulder bearings
    rbox(T, (s * .2, 1.44, -.005), .05, .085, .1, shell, 4, 16, 6)                  # shoulder cups
# chest display and control unit, tilted so you can read it looking down
rbox(T, (0, 1.30, -.178), .135, .062, .04, dark, 4, 24, 8)
rbox(T, (0, 1.30, -.198), .12, .05, .025, shell, 6, 24, 6)
box(T, (.05, 1.315, -.224), ((.035, 0, 0), (0, .018, 0), (0, 0, .002)), led[0])     # small screen
for i in range(3): box(T, (-.075 + i * .028, 1.33, -.224), ((.006, 0, 0), (0, .006, 0), (0, 0, .003)), led[i])
for i in range(4):
    revolve(T, (-.08 + i * .04, 1.275, -.222), (0, 0, -1), [(0, 0), (0, .011), (.012, .011), (.016, .008), (.016, 0)], metal, 14)   # knobs
box(T, (0, 1.45, -.16), ((.12, 0, 0), (0, .012, 0), (0, 0, .004)), band)            # mission band across the chest
# hoses from the chest unit round the waist to the pack
for s in (-1, 1):
    tube(T, bezier((s * .1, 1.26, -.19), (s * .2, 1.18, -.2), (s * .27, 1.12, -.02), (s * .21, 1.12, .17), 10), .016, dark, 10, ridged=.012)
# life-support pack
rbox(T, (0, 1.29, .26), .235, .31, .105, pack, 5, 32, 12)
rbox(T, (0, 1.29, .345), .2, .27, .03, shell, 6, 28, 8)                              # lid
for i in range(6): box(T, (0, 1.12 + i * .02, .378), ((.12, 0, 0), (0, .004, 0), (0, 0, .006)), dark)    # radiator grille
for s in (-1, 1):
    revolve(T, (s * .215, 1.03, .3), Y, [(0, 0), (0, .036), (.02, .046), (.44, .046), (.46, .036), (.46, 0)], metal, 20)    # tanks
    for yy in (1.12, 1.38): ring(T, (s * .215, yy, .3), Y, .046, .016, .005, dark, 20)
    box(T, (s * .19, 1.62, .27), ((.012, 0, 0), (0, .02, 0), (0, 0, .012)), dark)
tube(T, [(-.19, 1.64, .27), (-.19, 1.66, .27), (.19, 1.66, .27), (.19, 1.64, .27)], .011, dark, 10)        # carry handle
tube(T, [(-.16, 1.58, .3), (-.16, 1.98, .3)], .004, dark, 6)                                             # antenna
capsule(T, (-.16, 1.98, .3), (-.16, 1.99, .3), .009, band, 10)
box(T, (.12, 1.55, .37), ((.012, 0, 0), (0, .012, 0), (0, 0, .003)), led[2])        # pack status light
T.build('Torso', HIPS, {'seg': 'torso', 'side': 0})

# ------------------------------------------------------------------ helmet: hard shell, gold visor with a frame, two lamp
# pods with lenses, a camera, and the neck bearing
H = Part()
HC = (0, 1.745, .012)
ring(H, (0, 1.6, .01), Y, .118, .03, .018, metal, 40)
revolve(H, (0, 1.6, .01), Y, [(0, .135), (.03, .15)], shell, 40)
sphere_patch(H, HC, .172, -pi, pi, -.75, pi / 2, shell, 40, 18)                      # the shell
sphere_patch(H, add3(HC, (0, -.005, -.006)), .18, -1.15, 1.15, -.55, .62, visor, 32, 14, 1, 1, 1.02)
for el in (-.55, .62):                                                               # visor frame top and bottom
    pts = [(HC[0] + .184 * cos(el) * sin(a), HC[1] - .005 + .184 * sin(el), HC[2] - .006 - .184 * 1.02 * cos(el) * cos(a)) for a in [-1.15 + 2.3 * i / 16 for i in range(17)]]
    tube(H, pts, .009, shell, 10)
for s in (-1, 1):
    pts = [(HC[0] + s * .184 * cos(e) * sin(1.15), HC[1] - .005 + .184 * sin(e), HC[2] - .006 - .184 * 1.02 * cos(e) * cos(1.15)) for e in [-.55 + 1.17 * i / 8 for i in range(9)]]
    tube(H, pts, .011, shell, 10)                                                    # visor hinges down the sides
    c = (s * .158, 1.82, -.02)
    rbox(H, c, .028, .03, .055, dark, 4, 16, 6)                                       # lamp pod
    revolve(H, (s * .158, 1.82, -.075), (0, 0, -1), [(0, 0), (0, .022), (.004, .022), (.004, 0)], lens, 18)
    ring(H, (s * .158, 1.82, -.075), (0, 0, -1), .021, .008, .004, metal, 18)
revolve(H, (-.158, 1.858, -.03), (0, 0, -1), [(0, 0), (0, .009), (.03, .009), (.03, 0)], dark, 12)         # camera
H.build('Helmet', NECK, {'seg': 'helmet', 'side': 0})

# ------------------------------------------------------------------ arms and gloves
for s in (-1, 1):
    j = side_pts(s); x = s * .26
    U = Part()
    bellows(U, add3(j['sh'], (0, .035, 0)), DOWN, .066, .1, 3, .01, fabricD)
    revolve(U, add3(j['sh'], (0, -.06, 0)), DOWN, [(0, .07), (.22, .062), (.25, .06)], fabric, 28, tiles=(8, 25))
    ring(U, add3(j['sh'], (0, -.13, 0)), DOWN, .066, .028, .003, band, 28)            # mission band
    U.build('Upper arm %d' % s, j['sh'], {'seg': 'upperarm', 'side': s})
    F = Part()
    bellows(F, add3(j['el'], (0, .05, 0)), DOWN, .056, .11, 3, .01, fabricD)
    revolve(F, add3(j['el'], (0, -.06, 0)), DOWN, [(0, .062), (.17, .052), (.19, .05)], fabric, 28, tiles=(8, 25))
    ring(F, add3(j['el'], (0, -.255, 0)), DOWN, .05, .03, .01, metal, 28)              # wrist bearing
    if s < 0:                                                                          # wrist display on the left forearm
        rbox(F, (x, 1.06, -.055), .028, .045, .016, dark, 4, 14, 6)
        box(F, (x, 1.065, -.072), ((.02, 0, 0), (0, .03, 0), (0, 0, .002)), led[0])
    else:
        rbox(F, (x, 1.08, -.05), .025, .04, .02, shell, 4, 14, 6)                      # checklist pocket
    F.build('Forearm %d' % s, j['el'], {'seg': 'forearm', 'side': s})
    G = Part()
    w = j['wr']
    revolve(G, add3(w, (0, .03, 0)), DOWN, [(0, .052), (.05, .05), (.06, .045)], glove, 20)                   # gauntlet
    loft(G, [(w[1] - .06, x, 0, .028, .045, 3), (w[1] - .1, x - s * .003, -.003, .026, .048, 3.2), (w[1] - .135, x - s * .006, 0, .022, .046, 3)], glove, 20)
    for i, zz in enumerate((-.033, -.011, .011, .033)):                                # fingers, relaxed and slightly curled
        L = (.042, .048, .046, .038)[i]
        a = (x - s * .006, w[1] - .135, zz); b = (x - s * .012, w[1] - .135 - L, zz * 1.05); c = (x - s * .03, w[1] - .135 - L - .03, zz * 1.05)
        capsule(G, a, b, .0115, glove, 10); capsule(G, b, c, .0105, glove, 10)
    capsule(G, (x - s * .01, w[1] - .07, -.04), (x - s * .022, w[1] - .11, -.06), .012, glove, 10)          # thumb
    capsule(G, (x - s * .022, w[1] - .11, -.06), (x - s * .035, w[1] - .135, -.06), .011, glove, 10)
    G.build('Glove %d' % s, w, {'seg': 'glove', 'side': s})

# ------------------------------------------------------------------ legs and boots
for s in (-1, 1):
    j = side_pts(s); x = s * .10
    Th = Part()
    bellows(Th, add3(j['hp'], (0, .07, 0)), DOWN, .088, .12, 3, .012, fabricD, 30)
    ring(Th, add3(j['hp'], (0, -.06, 0)), DOWN, .09, .03, .01, metal, 30)
    revolve(Th, add3(j['hp'], (0, -.075, 0)), DOWN, [(0, .093), (.2, .086), (.36, .076), (.38, .074)], fabric, 30, tiles=(8, 25))
    rbox(Th, (x + s * .085, .7, .0), .02, .065, .055, fabric, 4, 14, 6)                # cargo pocket
    box(Th, (x + s * .106, .745, 0), ((.001, 0, 0), (0, .01, 0), (0, 0, .05)), band)
    Th.build('Thigh %d' % s, j['hp'], {'seg': 'thigh', 'side': s})
    Sh = Part()
    bellows(Sh, add3(j['kn'], (0, .06, 0)), DOWN, .074, .13, 3, .012, fabricD, 30)
    rbox(Sh, (x, .465, -.072), .05, .055, .02, shell, 4, 16, 6)                        # knee pad
    revolve(Sh, add3(j['kn'], (0, -.07, 0)), DOWN, [(0, .078), (.15, .07), (.24, .064), (.26, .063)], fabric, 30, tiles=(8, 25))
    ring(Sh, add3(j['kn'], (0, -.32, 0)), DOWN, .064, .03, .012, metal, 30)            # ankle bearing
    Sh.build('Shin %d' % s, j['kn'], {'seg': 'shin', 'side': s})
    B = Part(); a = j['an']
    revolve(B, add3(a, (0, .07, 0)), DOWN, [(0, .07), (.1, .072), (.12, .066)], rubber, 24)                    # cuff
    # upper: sections along the foot (z), in x-y, from the heel to the toe
    up = [(.075, x, a[1] - .03, .046, .04, 2.4), (.05, x, a[1] - .015, .056, .055, 2.6), (0, x, a[1] - .01, .061, .06, 2.8),
          (-.06, x, a[1] - .025, .063, .045, 3.0), (-.13, x, a[1] - .04, .06, .03, 3.0), (-.18, x, a[1] - .048, .05, .022, 2.6),
          (-.205, x, a[1] - .058, .03, .012, 2.2)]
    loft(B, up, shell, 28, axis='z', tiles=(1, 1))
    sole = [(.088, x, a[1] - .08, .05, .013, 4), (.06, x, a[1] - .08, .064, .013, 6), (-.1, x, a[1] - .08, .068, .013, 6),
            (-.19, x, a[1] - .08, .058, .013, 5), (-.218, x, a[1] - .078, .035, .012, 3)]
    loft(B, sole, rubber, 28, axis='z')
    for i in range(9):                                                                 # chevron tread lugs
        zz = .07 - i * .033
        for t in (-1, 1):
            box(B, (x + t * .028, a[1] - .095, zz), ((.024, 0, .008 * t), (0, .005, 0), (-.003 * t, 0, .007)), rubber)
    for zz in (-.02, -.08):                                                            # straps over the instep
        box(B, (x, a[1] - .01 + zz * .35 + .002, zz), ((.066, 0, 0), (0, .012, 0), (0, 0, .011)), dark)
    rbox(B, (x, a[1] - .05, -.175), .052, .022, .04, rubber, 4, 16, 6)                # toe cap
    B.build('Boot %d' % s, a, {'seg': 'boot', 'side': s})

bpy.ops.object.select_all(action='DESELECT')
for o in collection.objects: o.select_set(True)
bpy.context.view_layer.objects.active = next(iter(collection.objects))
bpy.ops.export_scene.gltf(filepath=str(OUT_GLB), export_format='GLB', use_selection=True, export_extras=True, export_yup=True,
                          export_animations=False, export_tangents=False, export_cameras=False, export_lights=False)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), compress=True)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in collection.objects)
print('ASTRONAUT OK', len(collection.objects), 'objects', tris, 'triangles ->', OUT_GLB, flush=True)
