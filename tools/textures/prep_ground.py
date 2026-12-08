# Prepare the close-up ground detail textures for the explorer's terrain shader from Poly Haven scans (CC0,
# polyhaven.com): gravelly_sand and dry_ground_rocks (2k diffuse, OpenGL normal, ARM).
# The real colour of the ground comes from the Mars colour map, so the detail texture only carries brightness
# variation (plus a little of its own hue), with the scan's ambient occlusion baked in, scaled so 0.5 = average.
#
# Run:  python -I tools/textures/prep_ground.py <folder with the downloaded 2k JPGs> <explorer/textures/ground>
import sys, os
import numpy as np
from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
for src, name in (('gravelly_sand', 'sand'), ('dry_ground_rocks', 'rock')):
    d = np.asarray(Image.open(os.path.join(SRC, f'{src}_diff_2k.jpg')).convert('RGB'), np.float32) / 255
    arm = np.asarray(Image.open(os.path.join(SRC, f'{src}_arm_2k.jpg')).convert('RGB'), np.float32) / 255
    lin = d ** 2.2                                                   # work in linear light
    lin *= (0.35 + 0.65 * arm[..., :1])                              # bake the occlusion in
    lum = (lin * [0.3, 0.55, 0.15]).sum(-1, keepdims=True)
    keep = lum + (lin - lum) * 0.35                                  # mostly brightness, a hint of the scan's own hue
    keep /= keep.mean(axis=(0, 1)) * 2                               # average 0.5 per channel
    out = np.clip(keep, 0, 1) ** (1 / 2.2)                           # stored like sRGB, decoded in the shader
    Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, f'{name}_d.jpg'), quality=88, optimize=True)
    n = Image.open(os.path.join(SRC, f'{src}_nor_gl_2k.jpg')).convert('RGB')
    n.save(os.path.join(OUT, f'{name}_n.jpg'), quality=90, optimize=True)
    print(name, 'mean', keep.mean(axis=(0, 1)), 'range', float(keep.min()), float(keep.max()))
print('GROUND OK', sorted(os.listdir(OUT)))
