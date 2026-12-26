"""Fetches Esri World Imagery tiles for a small box (plain HTTP GET, cached in sheets/tiles/) and draws lines on it.
Used only to look at a gap by eye next to the USGS sheet; no geometry is taken from the imagery."""
import io
import math
import os
import urllib.request
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'sheets', 'tiles')
URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'


def world_px(lon, lat, z):
    n = 256 * 2 ** z
    x = (lon + 180) / 360 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def tile(z, x, y):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, '%d_%d_%d.jpg' % (z, x, y))
    if not os.path.exists(p):
        req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={'User-Agent': 'rail-history-map/0.1'})
        with urllib.request.urlopen(req, timeout=30) as r:
            open(p, 'wb').write(r.read())
    return Image.open(p).convert('RGB')


def view(center, half_m, lines=(), z=17, size=400):
    lon, lat = center
    cx, cy = world_px(lon, lat, z)
    mpp = 156543.03 * math.cos(math.radians(lat)) / 2 ** z
    h = half_m / mpp
    x0, y0, x1, y1 = cx - h, cy - h, cx + h, cy + h
    im = Image.new('RGB', (int(x1 - x0), int(y1 - y0)))
    for tx in range(int(x0 // 256), int(x1 // 256) + 1):
        for ty in range(int(y0 // 256), int(y1 // 256) + 1):
            im.paste(tile(z, tx, ty), (int(tx * 256 - x0), int(ty * 256 - y0)))
    sc = size / im.size[0]
    im = im.resize((size, size), Image.LANCZOS)
    dr = ImageDraw.Draw(im)
    for pts, col in lines:
        q = [((world_px(a, b, z)[0] - x0) * sc, (world_px(a, b, z)[1] - y0) * sc) for a, b in pts]
        for i in range(len(q) - 1):
            if i % 2 == 0:
                dr.line((q[i], q[i + 1]), fill=col, width=2)
    return im
