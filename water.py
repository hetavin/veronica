"""Glass like water: clear, a little soft, bent at the edge. Windows has no such glass, so Veronica draws it from what is behind its own window (win.Behind).
The exception to rule (i) in ENGINE_RULES.md: only this area, only while the box is open. The picture stays in memory until the next one. This file saves nothing, sends nothing and gives nothing to the commands."""
import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

EDGE = 16                                                    # room around the pieces for the shadow
STRENGTH = {"clear": (3, 0.08, 0.50), "normal": (5, 0.28, 0.65), "frosted": (9, 0.50, 0.80)}         # how soft, the least and the most film for the text


def _image(a, kind=QImage.Format_ARGB32_Premultiplied):
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, kind).copy()


def _grey(level, alpha):
    """One grey with this alpha at each point, as Qt wants it"""
    al = np.clip(alpha * 255, 0, 255).astype(np.uint32)
    v = al * level // 255
    return _image(al << 24 | v << 16 | v << 8 | v)


class Water:
    def __init__(self):
        self.shapes, self.bright, self.last, self.film = {}, False, None, {}

    def _shape(self, x, y, w, h, radius, k, wide, high):
        """All that does not change: which point of the background each point shows, the light and the shadow"""
        key = (x, y, w, h, radius, round(k, 2), wide, high)
        if key in self.shapes:
            return self.shapes[key]
        if len(self.shapes) > 60:
            self.shapes.clear()
        m, r = round(EDGE * k), min(radius, w / 2, h / 2)
        yy, xx = np.mgrid[-m:h + m, -m:w + m].astype(np.float32)
        cx, cy = xx + 0.5 - w / 2, yy + 0.5 - h / 2
        qx, qy = np.abs(cx) - (w / 2 - r), np.abs(cy) - (h / 2 - r)
        ox, oy = np.maximum(qx, 0), np.maximum(qy, 0)
        far = np.hypot(ox, oy)
        d = r - far - np.minimum(np.maximum(qx, qy), 0)      # how far inside
        corner = (qx > 0) & (qy > 0)
        nx = np.where(corner, ox / np.maximum(far, 1e-3), qx > qy) * np.sign(cx)
        ny = np.where(corner, oy / np.maximum(far, 1e-3), qx <= qy) * np.sign(cy)
        shadow = _grey(0, np.where(d < 1, np.clip(1 + d / (EDGE * k), 0, 1) ** 2 * 0.26, 0))
        inner = np.s_[m:m + h, m:m + w]
        d, nx, ny = d[inner], nx[inner], ny[inner]
        e = min(19 * k, h * 0.46)
        t = np.clip(1 - d / e, 0, 1)
        lens = (1 - np.sqrt(np.clip(1 - t * t, 0, 1))) * e * 1.7                 # a round edge, like a drop
        gy, gx = np.mgrid[y:y + h, x:x + w]
        at = lambda s: (np.clip(np.rint(gy - ny * lens * s), 0, high - 1).astype(np.int64) * wide + np.clip(np.rint(gx - nx * lens * s), 0, wide - 1).astype(np.int64))
        green, edge = at(1.06), np.flatnonzero(lens.ravel() > 0.6)
        toward = nx * 0.55 + ny * 0.83                       # the light comes from the top left and goes out at the bottom right
        light = np.clip(-toward, 0, 1) ** 1.5 + 0.75 * np.clip(toward, 0, 1) ** 2
        rim = np.exp(-((d - 1.0 * k) / (0.75 * k)) ** 2) * (0.30 + 0.70 * light) + np.clip(1 - d / (8 * k), 0, 1) ** 2 * 0.28 * light
        new = (green, edge, at(1.0).ravel()[edge], at(1.12).ravel()[edge], _grey(255, np.clip(rim, 0, 1)), _grey(255, np.clip(d + 0.5, 0, 1)), shadow, m)
        self.shapes[key] = new
        return new

    def draw(self, back, pieces, k, strength):
        """back: the background as numbers 0xRRGGBB, or one color. pieces: [(x, y, w, h, radius, light)] in real points
        -> None if nothing has changed, else ([(x, y, shadow)], [(x, y, piece)]). self.bright says if dark letters are better"""
        state = (tuple(pieces), k, strength, back.shape)
        if self.last and self.last[0] == state and np.array_equal(self.last[1], back):
            return None
        self.last = (state, back.copy())
        high, wide = back.shape
        soft, least, most = STRENGTH[strength]
        whole = _image(back, QImage.Format_RGB32)

        def blurred(n):
            q = whole.scaled(max(1, wide // n), max(1, high // n), Qt.IgnoreAspectRatio, Qt.SmoothTransformation).scaled(wide, high, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)
            return np.frombuffer(q.constBits(), np.uint32).reshape(high, q.bytesPerLine() // 4)[:, :wide].ravel().copy()
        clear, card = blurred(max(2, round(soft * k))), None
        tiles, levels = [], []
        for x, y, w, h, radius, light in pieces:
            s, flat = self._shape(x, y, w, h, radius, k, wide, high), clear
            if h > 2 * radius:                               # a card with text: softer, so that the words behind it don't mix with the words on it
                flat = card = blurred(round(max(11, soft * 1.6) * k)) if card is None else card
            a = flat[s[0]]
            one, i = a.ravel(), s[1]
            one[i] = flat[s[2]] & 0xFF0000 | one[i] & 0xFF00 | flat[s[3]] & 0xFF           # the colors part a little at the edge
            c = a[h // 5:h - h // 5:3, w // 14:w - w // 14:5].astype(np.int64)
            grey = ((c >> 16 & 255) * 54 + (c >> 8 & 255) * 183 + (c & 255) * 18) // 255
            levels.append((np.percentile(grey, 8), np.percentile(grey, 92), grey.mean(), w * h))
            tiles.append((x, y, a.reshape(h, w), s, light, max(least, 0.2) if flat is card else least))
        if levels:
            mean = sum(v[2] * v[3] for v in levels) / sum(v[3] for v in levels)
            self.bright = bool(mean > (138 if self.bright else 168))
        shadows, out = [], []
        for (x, y, a, s, light, least), (low, top, _, _) in zip(tiles, levels):
            film = (122 - low) / (255 - low) if self.bright and low < 122 else 1 - 118 / top if not self.bright and top > 118 else 0          # as much as the letters need, so 4.5 to 1
            film = min(most, max(least, film))
            pic = _image(a | 0xFF000000)
            p = QPainter(pic)
            p.fillRect(pic.rect(), QColor(255, 255, 255, round(film * 255)) if self.bright else QColor(8, 10, 20, round(film * 255)))
            if light:
                p.fillRect(pic.rect(), QColor(255, 255, 255, light))
            p.drawImage(QPointF(0, 0), s[4])
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            p.drawImage(QPointF(0, 0), s[5])
            p.end()
            shadows.append((x - s[7], y - s[7], s[6]))
            out.append((x, y, pic))
        return shadows, out
