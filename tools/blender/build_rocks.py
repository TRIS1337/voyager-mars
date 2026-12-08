# Build explorer/models/rocks.glb from Poly Haven rock scans (CC0, polyhaven.com):
# moon_rock_01..05 (small dusty regolith rocks) and namaqualand_boulder_02..04 (desert boulders).
# Each scan is joined into one mesh, decimated for instancing (the scan's normal map keeps the fine detail),
# centred on its footprint with the base at y = 0, scaled to a 1 m footprint, and given a short name.
# The game scales and tints them (Mars dust on top, dark basalt below).
#
# Run:  blender -b --python tools/blender/build_rocks.py -- <folder with the downloaded scans> <out.glb>
import bpy, sys, os, math
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
ROCKS = [('moon_rock_01', 'rock_a', 700), ('moon_rock_02', 'rock_b', 600), ('moon_rock_03', 'rock_c', 600),
         ('moon_rock_04', 'rock_d', 600), ('moon_rock_05', 'rock_e', 600),
         ('namaqualand_boulder_02', 'boulder_a', 1600), ('namaqualand_boulder_03', 'boulder_b', 1600), ('namaqualand_boulder_04', 'boulder_c', 1600)]
TEX = {'rock': 512, 'boulder': 1024}                # texture size kept in the GLB

bpy.ops.wm.read_factory_settings(use_empty=True)
done = []
for src, name, target in ROCKS:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, src, src + '_1k.gltf'))
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in bpy.data.objects:
        o.select_set(False)
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris > target:
        m = ob.modifiers.new('dec', 'DECIMATE'); m.ratio = target / tris; m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier='dec')
    # footprint 1 m (largest horizontal extent), base on y = 0 (Blender z), centred in x/y
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    s = 1.0 / max(mx.x - mn.x, mx.y - mn.y)
    for v in ob.data.vertices:
        v.co = Vector(((v.co.x - (mn.x + mx.x) / 2) * s, (v.co.y - (mn.y + mx.y) / 2) * s, (v.co.z - mn.z) * s))
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.name = name; ob.data.name = name
    # shrink the textures for the GLB
    kind = 'boulder' if name.startswith('boulder') else 'rock'
    for slot in ob.material_slots:
        if not slot.material:
            continue
        slot.material.name = name + '_mat'
        for n in slot.material.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                im = n.image
                if im.size[0] > TEX[kind]:
                    im.scale(TEX[kind], TEX[kind])
                im.name = name + '_' + ('nor' if 'nor' in im.name else 'arm' if ('arm' in im.name or 'rough' in im.name) else 'diff')
                im.file_format = 'JPEG'
    done.append((name, sum(len(p.vertices) - 2 for p in ob.data.polygons), round((mx.z - mn.z) * s, 3)))

for o in bpy.data.objects:
    o.select_set(o.type == 'MESH')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_image_format='JPEG',
                          export_jpeg_quality=82, export_apply=True, export_yup=True)
for d in done:
    print('ROCK', *d)
print('ROCKS OK', os.path.getsize(OUT))
