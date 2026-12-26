"""Reads USGS Historical Topographic Map GeoTIFFs (topoView downloads) without GDAL.

These sheets are stored in a polyconic projection on the NAD27 datum (Clarke 1866).
This module converts WGS84 longitude/latitude (what the GeoJSON uses) to a pixel on a
sheet, so a line can be drawn on top of the scan and checked by eye.

Run with:  python -I tools/...   (sheets live in sheets/, which is not committed)
"""
import math
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

# Clarke 1866 (NAD27) and WGS84 ellipsoids
A27, F27 = 6378206.4, 1 / 294.9786982139006
A84, F84 = 6378137.0, 1 / 298.257223563
# WGS84 -> NAD27 (CONUS mean) geocentric shift, meters. Good to roughly 5-10 m here.
DX, DY, DZ = 8.0, -160.0, -176.0


def wgs84_to_nad27(lon, lat):
    """Standard Molodensky datum shift."""
    phi, lam = math.radians(lat), math.radians(lon)
    e2 = 2 * F84 - F84 ** 2
    da, df = A27 - A84, F27 - F84
    sp, cp, sl, cl = math.sin(phi), math.cos(phi), math.sin(lam), math.cos(lam)
    rn = A84 / math.sqrt(1 - e2 * sp * sp)
    rm = A84 * (1 - e2) / (1 - e2 * sp * sp) ** 1.5
    dphi = (-DX * sp * cl - DY * sp * sl + DZ * cp + da * (rn * e2 * sp * cp) / A84
            + df * (rm / (1 - F84) + rn * (1 - F84)) * sp * cp) / rm
    dlam = (-DX * sl + DY * cl) / (rn * cp)
    return lon + math.degrees(dlam), lat + math.degrees(dphi)


def _meridian_arc(phi, a, e2):
    e4, e6 = e2 * e2, e2 ** 3
    return a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
                - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
                + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
                - (35 * e6 / 3072) * math.sin(6 * phi))


def polyconic(lon, lat, lon0, lat0, a=A27, f=F27):
    """Forward American polyconic (Snyder, Map Projections: A Working Manual, eq. 18-12, 18-13)."""
    e2 = 2 * f - f * f
    phi, phi0 = math.radians(lat), math.radians(lat0)
    dl = math.radians(lon - lon0)
    m, m0 = _meridian_arc(phi, a, e2), _meridian_arc(phi0, a, e2)
    if abs(phi) < 1e-12:
        return a * dl, -m0
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    e = dl * math.sin(phi)
    cot = 1 / math.tan(phi)
    return n * cot * math.sin(e), m - m0 + n * cot * (1 - math.cos(e))


def lambert(lon, lat, lat1, lat2, lon0, lat0, a=A27, f=F27):
    """Forward ellipsoidal Lambert conformal conic, two standard parallels (Snyder eq. 15-1 to 15-10)."""
    e2 = 2 * f - f * f
    e = math.sqrt(e2)

    def m(phi):
        return math.cos(phi) / math.sqrt(1 - e2 * math.sin(phi) ** 2)

    def t(phi):
        s = math.sin(phi)
        return math.tan(math.pi / 4 - phi / 2) / ((1 - e * s) / (1 + e * s)) ** (e / 2)

    p1, p2, p0, p = (math.radians(v) for v in (lat1, lat2, lat0, lat))
    n = (math.log(m(p1)) - math.log(m(p2))) / (math.log(t(p1)) - math.log(t(p2)))
    F = m(p1) / (n * t(p1) ** n)
    rho, rho0 = a * F * t(p) ** n, a * F * t(p0) ** n
    theta = n * math.radians(lon - lon0)
    return rho * math.sin(theta), rho0 - rho * math.cos(theta)


class Sheet:
    def __init__(self, path):
        self.path = path
        self.im = Image.open(path)
        t = self.im.tag_v2
        self.sx, self.sy = t[33550][0], t[33550][1]
        tie = t[33922]
        self.x0, self.y0 = tie[3] - tie[0] * self.sx, tie[4] + tie[1] * self.sy
        keys, doubles = t[34735], t[34736]
        vals = {}
        for i in range(4, len(keys), 4):
            kid, loc, cnt, off = keys[i:i + 4]
            vals[kid] = doubles[off] if loc == 34736 else off
        if vals.get(2048) != 4267:
            raise ValueError(path + ': expected a NAD27 sheet')
        if vals.get(3075) == 22:                          # polyconic (1890s to 1950s sheets)
            lat0, lon0 = vals[3081], vals[3080]
            self.project = lambda lon, lat: polyconic(lon, lat, lon0, lat0)
            self.lat0, self.lon0 = lat0, lon0
        elif vals.get(3075) == 8:                         # Lambert conformal conic, 2 parallels (1970s sheets)
            p1, p2, lon0, lat0 = vals[3078], vals[3079], vals[3084], vals[3085]
            assert vals.get(3086, 0) == 0 and vals.get(3087, 0) == 0
            self.project = lambda lon, lat: lambert(lon, lat, p1, p2, lon0, lat0)
            self.lat0, self.lon0 = lat0, lon0
        else:
            raise ValueError(path + ': projection %s not supported' % vals.get(3075))

    def pixel(self, lon, lat):
        lon27, lat27 = wgs84_to_nad27(lon, lat)
        x, y = self.project(lon27, lat27)
        return (x - self.x0) / self.sx, (self.y0 - y) / self.sy

    def contains(self, lon, lat, margin=0):
        px, py = self.pixel(lon, lat)
        return -margin <= px <= self.im.size[0] + margin and -margin <= py <= self.im.size[1] + margin


def lonlat(sheet, px, py):
    """Inverse of Sheet.pixel: the WGS84 lon/lat of a pixel, found by Newton steps on the forward formula."""
    lon, lat = sheet.lon0, sheet.lat0 + 0.06
    for _ in range(12):
        x, y = sheet.pixel(lon, lat)
        x1, y1 = sheet.pixel(lon + 1e-4, lat)
        x2, y2 = sheet.pixel(lon, lat + 1e-4)
        a, b, c, d = (x1 - x) / 1e-4, (x2 - x) / 1e-4, (y1 - y) / 1e-4, (y2 - y) / 1e-4
        det = a * d - b * c
        ex, ey = px - x, py - y
        lon += (d * ex - b * ey) / det
        lat += (a * ey - c * ex) / det
    return lon, lat
