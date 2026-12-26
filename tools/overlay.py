"""Draws a line (list of lon/lat) dashed over a topo sheet and saves the crop, for checking by eye.
   python -I tools/overlay.py   is used through draw() from other scripts."""
import math, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from sheetlib import Sheet
from PIL import Image, ImageDraw

_cache = {}
def sheet(path):
    if path not in _cache: _cache[path] = Sheet(path)
    return _cache[path]

def draw(lines, sheet_path, out, max_px=1800, margin=160, color=(255, 0, 255), bbox=None, dash=14, width=3):
    """lines: list of point lists [(lon, lat), ...]. Returns False when nothing falls on the sheet."""
    sh = sheet(sheet_path)
    W, H = sh.im.size
    px = [[sh.pixel(*p) for p in pts] for pts in lines]
    if bbox:
        a, b = sh.pixel(bbox[0], bbox[3]), sh.pixel(bbox[2], bbox[1])
        x0, y0, x1, y1 = a[0], a[1], b[0], b[1]
    else:
        inside = [p for l in px for p in l if 0 <= p[0] <= W and 0 <= p[1] <= H]
        if len(inside) < 2: return False
        x0, x1 = min(p[0] for p in inside) - margin, max(p[0] for p in inside) + margin
        y0, y1 = min(p[1] for p in inside) - margin, max(p[1] for p in inside) + margin
    box = (max(0, int(x0)), max(0, int(y0)), min(W, int(x1)), min(H, int(y1)))
    if box[2] - box[0] < 20 or box[3] - box[1] < 20: return False
    im = sh.im.crop(box).convert('RGB')
    s = min(1.0, max_px / max(im.size))
    if s < 1: im = im.resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS)
    dr = ImageDraw.Draw(im)
    for l in px:
        acc, on = 0.0, True
        for (ax, ay), (bx, by) in zip(l, l[1:]):
            ax, ay, bx, by = [(v - o) * s for v, o in ((ax, box[0]), (ay, box[1]), (bx, box[0]), (by, box[1]))]
            seg = math.hypot(bx - ax, by - ay)
            if seg == 0: continue
            t = 0.0
            while t < seg:
                step = min(dash - acc, seg - t)
                if on:
                    dr.line((ax + (bx - ax) * t / seg, ay + (by - ay) * t / seg,
                             ax + (bx - ax) * (t + step) / seg, ay + (by - ay) * (t + step) / seg), fill=color, width=width)
                t += step; acc += step
                if acc >= dash: acc = 0.0; on = not on
    im.save(out)
    return True
