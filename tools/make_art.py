"""Draws Hazza's original artwork (no third-party library needed)."""
import struct, sys, zlib
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
RED, DEEP, SHADE = (229, 9, 20), (178, 7, 16), (96, 3, 8)


def png(path, w, h, fn):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(fn(x, y))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def h_colour(u, v):
    """The H in a 0..0.8 by 0..1 box: two posts, with a crossbar folded over them like a ribbon."""
    left, right, bar = u <= 0.24, u >= 0.56, 0.40 <= v <= 0.60
    if bar:
        return mix(RED, (240, 28, 38), 1 - abs(v - 0.5) * 8)
    if left or right:
        d = (0.40 - v) if v < 0.40 else (v - 0.60)      # the ribbon's shadow on the posts
        return mix(SHADE, RED if left else DEEP, d / 0.16)
    return None


def logo_px(x, y, ox, oy, size, bg=None):
    n, acc, cov = 3, [0, 0, 0], 0
    for i in range(n):
        for j in range(n):
            u, v = (x + (i + .5) / n - ox) / size, (y + (j + .5) / n - oy) / size
            c = h_colour(u, v) if 0 <= u <= 0.8 and 0 <= v <= 1 else None
            if c:
                cov += 1
                acc = [acc[k] + c[k] for k in range(3)]
    if not cov:
        return (*bg, 255) if bg else (0, 0, 0, 0)
    c, a = [k / cov for k in acc], cov / (n * n)
    if bg:
        return (*(int(c[k] * a + bg[k] * (1 - a)) for k in range(3)), 255)
    return (*(int(k) for k in c), int(255 * a))


def speaker_px(x, y):
    """The player's audio button: a loudspeaker with two sound waves, on a 64 by 64 square."""
    hits = 0
    for i in range(4):
        for j in range(4):
            u, v = x + (i + .5) / 4 - 32, y + (j + .5) / 4 - 32
            box, cone = -17 <= u <= -9 and abs(v) <= 6, -9 <= u <= 1 and abs(v) <= 6 + (u + 9) * 0.85
            far = ((u - 1) ** 2 + v ** 2) ** .5
            wave = u - 1 > abs(v) * 0.75 and (7 <= far <= 10 or 14 <= far <= 17)
            hits += box or cone or wave
    return 255, 255, 255, int(255 * hits / 16)


def main():
    m, r = SRC / "skin.hazza/media/hazza", SRC / "skin.hazza/resources"
    dark = (11, 11, 11)
    png(m / "logo.png", 80, 96, lambda x, y: logo_px(x, y, 2, 2, 92))
    icon = lambda x, y: logo_px(x, y, 128, 96, 320, dark)
    png(r / "icon.png", 512, 512, icon)
    for a in ("script.hazza.helper", "repository.hazza"):
        (SRC / a / "icon.png").write_bytes((r / "icon.png").read_bytes())
    png(r / "fanart.png", 1280, 720, lambda x, y: logo_px(x, y, 512, 200, 320, dark)
        if 500 < x < 780 and 190 < y < 530 else (*dark, 255))
    ease = lambda t: t * t * (3 - 2 * t)
    png(m / "scrim_left.png", 256, 2, lambda x, y: (11, 11, 11, int(255 * (1 - ease(x / 255)))))
    png(m / "scrim_bottom.png", 64, 64, lambda x, y: (11, 11, 11, int(255 * ease(y / 63))))
    png(m / "scrim_top.png", 64, 64, lambda x, y: (11, 11, 11, int(217 * (1 - ease(y / 63)))))
    png(m / "ring.png", 24, 24, lambda x, y: (255, 255, 255, 255 if min(x, y, 23 - x, 23 - y) < 3 else 0))
    png(m / "red_focus.png", 24, 24, lambda x, y: (255, 255, 255, 255) if min(x, y, 23 - x, 23 - y) < 3 else (*RED, 255))
    png(m / "audio.png", 64, 64, speaker_px)
    png(m / "dot.png", 26, 26, lambda x, y: (255, 255, 255, int(255 * max(0, min(1, 10.5 - ((x - 12.5) ** 2 + (y - 12.5) ** 2) ** .5)))))
    png(m / "white.png", 4, 4, lambda x, y: (255, 255, 255, 255))
    (SRC.parent / "docs").mkdir(exist_ok=True)
    (SRC.parent / "docs/hazza-logo.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 100">
<defs><linearGradient id="t" x2="0" y2="1"><stop offset=".6" stop-color="#e50914"/><stop offset="1" stop-color="#600308"/></linearGradient>
<linearGradient id="b" x2="0" y2="1"><stop offset="0" stop-color="#600308"/><stop offset=".4" stop-color="#e50914"/></linearGradient></defs>
<path fill="url(#t)" d="M0 0h24v40H0zM56 0h24v40H56z"/><path fill="url(#b)" d="M0 60h24v40H0zM56 60h24v40H56z"/>
<path fill="#e8121d" d="M0 40h80v20H0z"/></svg>
""", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
