"""Make a Poly Haven-textured variant of a Rocketbox body atlas.
usage: rbskin.py rig.glb out_dir name:fabric_diff.jpg:tiles:tint ...
Skin pixels (close to the head texture's skin colour) are kept; every other pixel of the body atlas
becomes the fabric, modulated by the original's brightness so folds and seams survive."""
import sys, json, struct, io, os
import numpy as np
from PIL import Image, ImageFilter

def glb_images(p):
    b = open(p, 'rb').read(); l = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + l])
    bin0 = 20 + l + 8; out = {}
    for mi, m in enumerate(j['materials']):
        pbr = m.get('pbrMetallicRoughness', {}); t = pbr.get('baseColorTexture')
        if not t: continue
        img = j['images'][j['textures'][t['index']]['source']]; bv = j['bufferViews'][img['bufferView']]
        o = bin0 + bv.get('byteOffset', 0); out[m['name']] = Image.open(io.BytesIO(b[o:o + bv['byteLength']])).convert('RGB')
    return out

rig, out_dir = sys.argv[1], sys.argv[2]; os.makedirs(out_dir, exist_ok=True)
ims = glb_images(rig); body = np.asarray(ims['RB_body']).astype(np.float32) / 255; head = np.asarray(ims['RB_head']).astype(np.float32) / 255
H, W, _ = body.shape
# skin reference: the face region of the head atlas is the most saturated warm block; take the median of warm pixels
hh, hw, _ = head.shape; hp = head[int(hh*.3):int(hh*.7), int(hw*.3):int(hw*.7)].reshape(-1, 3); warm = hp[(hp[:, 0] > hp[:, 2] + .06) & (hp[:, 0] > .25)]
ref = np.median(warm, axis=0) if len(warm) else np.array([.8, .6, .5])
def chroma(a): s = a.sum(-1, keepdims=True) + 1e-4; return a / s
d = np.linalg.norm(chroma(body) - chroma(ref[None, None, :]), axis=-1) + .6 * np.abs(body.mean(-1) - ref.mean())
skin = (d < .11).astype(np.float32)
m = Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5))
skin = np.asarray(m).astype(np.float32)[..., None] / 255
Image.fromarray((skin[..., 0] * 255).astype(np.uint8)).save(os.path.join(out_dir, 'mask.png'))
lum = body.mean(-1, keepdims=True); shade = np.clip(lum / max(np.median(lum[skin[..., 0] < .5]), .05), .25, 1.6)
for spec in sys.argv[3:]:
    name, fab, tiles, tint = (spec.split(':') + ['', ''])[:4]; tiles = float(tiles or 6)
    f = Image.open(fab).convert('RGB'); tw = int(W / tiles); f = np.asarray(f.resize((tw, tw), Image.LANCZOS)).astype(np.float32) / 255
    reps = (int(np.ceil(H / tw)), int(np.ceil(W / tw)), 1); tile = np.tile(f, reps)[:H, :W]
    if tint: tile = tile * np.array([int(tint[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    cloth = np.clip(tile * shade, 0, 1)
    res = skin * body + (1 - skin) * cloth
    Image.fromarray((res * 255).astype(np.uint8)).save(os.path.join(out_dir, name + '.jpg'), quality=90)
print('ok', ref)
