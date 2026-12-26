"""Saves a close-up of a sheet with a labelled pixel grid, for tracing a line by hand.
Points are read off the grid as sheet pixels and converted with sheetlib.lonlat().
Optional lines (lon/lat lists) are drawn on top to check a finished trace.

    python -I tools/tracegrid.py SHEET.tif west south east north out.png [scale]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheetlib import Sheet
from PIL import Image, ImageDraw, ImageFont


def grid(sheet_path, box, out, scale=1.0, step=100, lines=(), color=(255, 0, 255)):
    sh = Sheet(sheet_path)
    a, b = sh.pixel(box[0], box[3]), sh.pixel(box[2], box[1])
    x0, y0, x1, y1 = int(a[0]), int(a[1]), int(b[0]), int(b[1])
    im = sh.im.crop((x0, y0, x1, y1)).convert('RGB')
    if scale != 1.0:
        im = im.resize((int(im.size[0] * scale), int(im.size[1] * scale)), Image.LANCZOS)
    dr = ImageDraw.Draw(im, 'RGBA')
    font = ImageFont.truetype('arial.ttf', 13)
    for gx in range((x0 // step + 1) * step, x1, step):
        X = (gx - x0) * scale
        dr.line((X, 0, X, im.size[1]), fill=(0, 0, 255, 70), width=1)
        dr.text((X + 2, 2), str(gx), fill=(0, 0, 200, 255), font=font, stroke_width=2, stroke_fill=(255, 255, 255, 255))
    for gy in range((y0 // step + 1) * step, y1, step):
        Y = (gy - y0) * scale
        dr.line((0, Y, im.size[0], Y), fill=(0, 0, 255, 70), width=1)
        dr.text((2, Y + 2), str(gy), fill=(0, 0, 200, 255), font=font, stroke_width=2, stroke_fill=(255, 255, 255, 255))
    for pts in lines:
        p = [((sh.pixel(*q)[0] - x0) * scale, (sh.pixel(*q)[1] - y0) * scale) for q in pts]
        dr.line(p, fill=color + (255,), width=2)
        for q in p:
            dr.ellipse((q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3), outline=color + (255,))
    im.save(out)
    return im.size


if __name__ == '__main__':
    a = sys.argv
    print(grid(a[1], tuple(float(v) for v in a[2:6]), a[6], float(a[7]) if len(a) > 7 else 1.0))
