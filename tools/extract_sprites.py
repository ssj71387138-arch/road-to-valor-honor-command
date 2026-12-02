"""Cut sprites out of the mockup images (assets/mockups) and clean them up.

For each entry: crop -> upscale -> flood-fill the flat background away from the
chosen edges (the dark cartoon outline stops the fill) -> tidy alpha -> add a
uniform dark outline -> boost colour a little -> trim and save.
"""
import json, sys
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
SRC = {'A': ROOT / 'assets/mockups/ingame.png', 'B': ROOT / 'assets/mockups/lobby_tabs.png'}
OUTLINE = (42, 26, 20)

# name: (source, box, seed edges, local tol, global tol, opts)
SPEC = {
    # units (image B, unit tab)
    'u_bomb':     ('B', (369, 314, 453, 386), 'tlr', 14, 60, {}),
    'u_golem':    ('B', (472, 314, 555, 386), 'tlr', 14, 60, {}),
    'u_ninja':    ('B', (573, 314, 657, 386), 'tlr', 14, 60, {}),
    'u_mushroom': ('B', (369, 445, 453, 517), 'tlr', 14, 60, {}),
    'u_penguin':  ('B', (472, 445, 555, 517), 'tlr', 14, 60, {}),
    'u_crab':     ('B', (573, 445, 657, 517), 'tlr', 14, 60, {}),
    'u_archer':   ('B', (369, 575, 453, 647), 'tlr', 14, 60, {}),
    'u_slime':    ('B', (472, 575, 555, 647), 'tlr', 14, 60, {}),
    'u_knight':   ('B', (573, 575, 657, 647), 'tlr', 14, 60, {}),
    # relics
    'r_fossil':    ('B', (158, 1058, 238, 1116), 'tlrb', 14, 60, {}),
    'r_compass':   ('B', (256, 1050, 328, 1117), 'tlrb', 14, 60, {}),
    'r_hourglass': ('B', (358, 1054, 424, 1117), 'tlrb', 14, 60, {}),
    'r_feather':   ('B', (260, 1220, 338, 1279), 'tlr', 14, 60, {}),
    'r_magnet':    ('B', (383, 1224, 452, 1279), 'tlr', 14, 60, {}),
    'r_lantern':   ('B', (148, 1316, 200, 1371), 'tlr', 14, 60, {}),
    'r_horseshoe': ('B', (260, 1320, 332, 1371), 'tlr', 14, 60, {}),
    'r_shell':     ('B', (380, 1318, 452, 1368), 'tlr', 14, 60, {}),
    # shop
    'i_goldpile': ('B', (36, 381, 94, 439), 'tlrb', 14, 60, {}),
    'i_gempile':  ('B', (191, 378, 252, 439), 'tlrb', 14, 60, {}),
    'i_capsule':  ('B', (34, 486, 94, 546), 'tlrb', 14, 60, {}),
    'i_energy':   ('B', (36, 590, 96, 654), 'tlrb', 14, 60, {}),
    'i_pass':     ('B', (181, 596, 260, 649), 'tlrb', 14, 60, {}),
    'i_gift':     ('B', (168, 262, 330, 361), 'tlrb', 16, 90, {'erase': [(166, 280, 200, 318)]}),
    # lobby side menu
    'm_attend':   ('B', (696, 258, 751, 308), 'tlr', 14, 60, {'erase': [(694, 254, 729, 264), (729, 254, 753, 263), (748, 254, 753, 267)]}),
    'm_recruit':  ('B', (943, 259, 997, 310), 'tlr', 14, 60, {}),
    'm_shop':     ('B', (697, 343, 751, 385), 'tlr', 14, 60, {'band': 1}),
    'm_event':    ('B', (697, 413, 751, 459), 'tlr', 14, 60, {}),
    # in-game (image A, higher res)
    'g_target':   ('A', (203, 57, 288, 138), 'tlrb', 14, 60, {'erase': [(271, 120, 290, 140)]}),
    'g_hex':      ('A', (731, 58, 818, 141), 'tlrb', 14, 60, {'erase': [(799, 123, 820, 142)]}),
    'g_quest':    ('A', (897, 233, 996, 301), 'tlr', 14, 60, {}),
    'g_crit':     ('A', (316, 1130, 364, 1173), 'tlrb', 14, 60, {}),
    'g_dice':     ('A', (429, 1130, 480, 1173), 'tlrb', 14, 60, {}),
    'g_arrow':    ('A', (543, 1128, 594, 1173), 'tlrb', 14, 60, {}),
    'g_watch':    ('A', (655, 1128, 714, 1173), 'tlrb', 14, 60, {}),
    'g_meteor':   ('A', (190, 1280, 308, 1370), 'tlr', 14, 60, {'erase': [(188, 1290, 209, 1305), (188, 1290, 206, 1307)]}),
    'g_luck':     ('A', (728, 1283, 824, 1370), 'tlr', 14, 60, {'erase': [(726, 1293, 758, 1306), (726, 1293, 745, 1309), (812, 1293, 826, 1305)]}),
}

SCALE = 3


def flood(arr, sides, tl, tg):
    h, w, _ = arr.shape
    a = arr.astype(np.int32)
    bg = np.zeros((h, w), bool)
    seeds = []
    if 't' in sides: seeds += [(0, x) for x in range(w)]
    if 'b' in sides: seeds += [(h - 1, x) for x in range(w)]
    if 'l' in sides: seeds += [(y, 0) for y in range(h)]
    if 'r' in sides: seeds += [(y, w - 1) for y in range(h)]
    # reference background colour = median of seed pixels
    ref = np.median(np.array([a[y, x] for y, x in seeds]), axis=0)
    q = deque()
    for y, x in seeds:
        if np.sqrt(((a[y, x] - ref) ** 2).sum()) < tg * 1.4 and a[y, x].sum() > 120:
            bg[y, x] = True
            q.append((y, x))
    tl2, tg2 = tl * tl, tg * tg
    while q:
        y, x = q.popleft()
        p = a[y, x]
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx]:
                c = a[ny, nx]
                d = c - p
                if (d * d).sum() < tl2 and c.sum() > 150:
                    g = c - ref
                    if (g * g).sum() < tg2 * 4:
                        bg[ny, nx] = True
                        q.append((ny, nx))
    return bg


def keep_big(mask, min_frac=0.02, thin=0.12):
    """Drop tiny opaque islands (texture specks) and thin strips (card-frame edges)."""
    h, w = mask.shape
    seen = np.zeros_like(mask)
    out = np.zeros_like(mask)
    total = mask.sum()
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                comp = []
                q = deque([(y, x)]); seen[y, x] = True
                while q:
                    cy, cx = q.popleft(); comp.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True; q.append((ny, nx))
                ys = [c[0] for c in comp]; xs = [c[1] for c in comp]
                bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
                is_thin = min(bw, bh) < thin * min(h, w) or len(comp) / (bw * bh) < 0.2
                if len(comp) >= total * min_frac and not is_thin:
                    for cy, cx in comp: out[cy, cx] = True
    return out


def process(name, src, box, sides, tl, tg, opts, outdir):
    im = Image.open(SRC[src]).convert('RGB').crop(box)
    im = im.resize((im.width * SCALE, im.height * SCALE), Image.LANCZOS)
    # flatten the AI "texture noise" a bit before masking / output
    im = im.filter(ImageFilter.MedianFilter(3))
    arr = np.array(im)
    raw = im
    bg = flood(arr, sides, tl, tg)
    fg = ~bg
    band = opts.get('band', 2) * SCALE  # frame lines hug the crop edge: clear a thin band
    if 't' in sides: fg[:band, :] = False
    if 'b' in sides: fg[-band:, :] = False
    if 'l' in sides: fg[:, :band] = False
    if 'r' in sides: fg[:, -band:] = False
    for (ex0, ey0, ex1, ey1) in opts.get('erase', []):
        fg[max(0, (ey0 - box[1]) * SCALE):max(0, (ey1 - box[1]) * SCALE),
           max(0, (ex0 - box[0]) * SCALE):max(0, (ex1 - box[0]) * SCALE)] = False
    fg = keep_big(fg)
    alpha = Image.fromarray((fg * 255).astype(np.uint8))
    # eat the light halo left by the fill, then soften the edge
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    # de-AI pass: flat cel-shaded look. Smooth gradients/noise, then reduce to a
    # small palette, drop speckles with a mode filter, and punch up the colour.
    im = im.filter(ImageFilter.GaussianBlur(0.9)).filter(ImageFilter.MedianFilter(5))
    q = im.quantize(colors=opts.get('colors', 20), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q = q.filter(ImageFilter.ModeFilter(7))
    im = q.convert('RGB')
    im = ImageEnhance.Color(im).enhance(1.25)
    im = ImageEnhance.Contrast(im).enhance(1.08)
    sprite = im.convert('RGBA'); sprite.putalpha(alpha)
    # uniform sticker outline so every sprite shares the UI's 4px outline language
    pad = 10
    canvas = Image.new('RGBA', (sprite.width + pad * 2, sprite.height + pad * 2), (0, 0, 0, 0))
    a_big = Image.new('L', canvas.size, 0); a_big.paste(alpha, (pad, pad))
    ring = a_big.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(0.7))
    ol = Image.new('RGBA', canvas.size, OUTLINE + (0,)); ol.putalpha(ring)
    canvas = Image.alpha_composite(canvas, ol)
    layer = Image.new('RGBA', canvas.size, (0, 0, 0, 0)); layer.paste(sprite, (pad, pad))
    canvas = Image.alpha_composite(canvas, layer)
    bbox = canvas.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
    canvas = canvas.crop(bbox)
    # cap the size: ~2x of the largest on-screen use
    maxside = opts.get('max', 200)
    if max(canvas.size) > maxside:
        r = maxside / max(canvas.size)
        canvas = canvas.resize((round(canvas.width * r), round(canvas.height * r)), Image.LANCZOS)
    canvas.save(outdir / f'{name}.png')
    return canvas


if __name__ == '__main__':
    # usage: python3 tools/extract_sprites.py [sprite_name ...]
    outdir = ROOT / 'assets/sprites'; outdir.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for name, (src, box, sides, tl, tg, opts) in SPEC.items():
        if only and name not in only: continue
        c = process(name, src, box, sides, tl, tg, opts, outdir)
        print(name, c.size)
