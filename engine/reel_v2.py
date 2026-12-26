#!/usr/bin/env python3
"""
Explainer reel engine v2 — "No Cost EMI sach mein free hai?"

Look: full-screen face-cam, navy scrim with a soft radial glow over the top,
floating glass cards in the top ~55%, all text inside platform safe zones.

Usage:
  python3 reel_v2.py frames            # key frames for review
  python3 reel_v2.py render            # demo with placeholder cam
  python3 reel_v2.py render --cam face.mp4   # real recording underneath
"""
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "scenes"); os.makedirs(OUT, exist_ok=True)

# Safe zone: keep text out of the right icon rail and the bottom caption/audio bar
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 64, W - 170, 210, int(H * 0.80)
CX = (SAFE_L + SAFE_R) // 2            # visual centre of the safe area

_HERE = os.path.dirname(os.path.abspath(__file__))
GF = os.environ.get("CKH_FONTS") or (os.path.join(_HERE, "fonts") + "/" if os.path.exists(os.path.join(_HERE, "fonts", "Poppins-Bold.ttf")) else "/usr/share/fonts/truetype/google-fonts/")
_fc = {}
def F(sz, w="Bold"):
    k = (int(sz), w)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(GF + f"Poppins-{w}.ttf", int(sz))
    return _fc[k]

BRAND, HANDLE = "EVERY SAVING COUNTS", "@everysavingcounts"
TOPIC_TAG = "NO COST EMI"          # change per reel
NAVY = (11, 19, 43)
WHITE, MUTED = (242, 246, 255), (168, 182, 220)
YEL, RED, GRN, BLUE = (255, 204, 41), (255, 86, 86), (52, 214, 138), (96, 165, 255)
INK = (18, 18, 24)

# ---------------------------------------------------------------- easing
def clamp(t): return max(0.0, min(1.0, t))
def ease(t): t = clamp(t); return 1 - (1 - t) ** 3
def back(t):
    t = clamp(t); c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def p(t, s, d): return clamp((t - s) / d)

def inr(n):
    n = int(round(n)); s = str(abs(n))
    if len(s) > 3:
        head, tail, parts = s[:-3], s[-3:], []
        while len(head) > 2: parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s

# ---------------------------------------------------------------- camera layer
def placeholder_cam():
    """Stand-in for Kapil's recording: warm room + silhouette, chest-up framing."""
    im = Image.new("RGB", (W, H))
    a = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    base = np.array([46, 40, 44], np.float32)
    lamp = np.exp(-(((xx - 220) / 420.0) ** 2 + ((yy - 900) / 600.0) ** 2))[..., None]
    a[:] = base + lamp * np.array([70, 52, 30], np.float32)
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    sil = (24, 22, 26)
    d.ellipse([CX - 150, 1060, CX + 150, 1400], fill=sil)                 # head
    d.rounded_rectangle([CX - 120, 1360, CX + 120, 1470], 40, fill=sil)   # neck
    d.rounded_rectangle([CX - 360, 1440, CX + 360, 2100], 230, fill=sil)  # shoulders
    im = im.filter(ImageFilter.GaussianBlur(3))
    d = ImageDraw.Draw(im)
    d.text((CX, 1800), "Yahan aapka face-cam (chest-up)", font=F(34, "Medium"),
           fill=(150, 140, 140), anchor="mm")
    return im

class Cam:
    def __init__(self, path=None):
        self.still = None; self.proc = None
        if path:
            self.proc = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-i", path, "-vf",
                 f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                 "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        else:
            self.still = placeholder_cam()
        self.last = self.still
    def frame(self):
        if self.proc:
            buf = self.proc.stdout.read(W * H * 3)
            if len(buf) == W * H * 3:
                self.last = Image.frombytes("RGB", (W, H), buf)
        return self.last.copy()

def punch(im, k):
    """Zoom-punch the camera (k: 0..1 -> 100%..112%), anchored on the face."""
    if k <= 0.001: return im
    s = 1 + 0.12 * k
    w2, h2 = int(W * s), int(H * s)
    big = im.resize((w2, h2), Image.BILINEAR)
    ox, oy = int((w2 - W) * 0.5), int((h2 - H) * 0.62)
    return big.crop((ox, oy, ox + W, oy + H))

_scrim = None
def scrim():
    """Navy wash over the top ~60% with a soft blue radial glow behind the cards."""
    global _scrim
    if _scrim is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        fade = np.clip(1.0 - (yy - 880) / 420.0, 0, 1)           # solid to y~880, gone by ~1300
        alpha = (0.94 * fade)
        rgb = np.zeros((H, W, 3), np.float32) + np.array(NAVY, np.float32)
        glow = np.exp(-(((xx - CX) / 520.0) ** 2 + ((yy - 520) / 380.0) ** 2))[..., None]
        rgb += glow * np.array([30, 62, 140], np.float32)
        # crisp dot grid
        grid = ((xx % 54 < 3) & (yy % 54 < 3) & (yy < 1000)).astype(np.float32)[..., None]
        rgb = rgb * (1 - grid * 0.35) + grid * 0.35 * np.array([70, 96, 170], np.float32)
        a = np.dstack([rgb, alpha[..., None] * 255]).clip(0, 255).astype(np.uint8)
        _scrim = Image.fromarray(a, "RGBA")
    return _scrim

# ---------------------------------------------------------------- per-frame drawing context
class Ctx:
    def __init__(self, base):
        self.base = base                                   # RGB cam+scrim
        self.ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)
        self.glass = []                                    # (box, radius, k)

    def card(self, box, r=36, k=1.0, tint=(20, 32, 72), border=(255, 255, 255)):
        if k <= 0: return
        self.glass.append((box, r, k))
        x0, y0, x1, y1 = box
        self.d.rounded_rectangle(box, r, fill=tint + (int(165 * k),),
                                 outline=border + (int(70 * k),), width=2)

    def text(self, xy, s, f, col, k=1.0, anchor="mm"):
        if k <= 0: return
        self.d.text(xy, s, font=f, fill=col + (int(255 * clamp(k)),), anchor=anchor)

    def pill(self, cx, cy, s, f, bg, fg, k=1.0):
        if k <= 0: return
        sc = 0.55 + 0.45 * back(k)
        w = (self.d.textlength(s, font=f) + 72) * sc; h = (f.size + 44) * sc
        self.d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], h / 2,
                                 fill=bg + (int(255 * clamp(k * 2)),))
        if k > 0.45:
            ff = F(f.size * sc, "Bold")
            self.d.text((cx, cy), s, font=ff, fill=fg + (255,), anchor="mm")

    def compose(self):
        out = self.base.copy()
        for (x0, y0, x1, y1), r, k in self.glass:
            box = tuple(int(v) for v in (x0, y0, x1, y1))
            crop = out.crop(box).filter(ImageFilter.GaussianBlur(18))
            m = Image.new("L", crop.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, crop.size[0] - 1, crop.size[1] - 1], r,
                                                fill=int(255 * k))
            out.paste(crop, box[:2], m)
        out.paste(self.ov, (0, 0), self.ov)
        return out

# ---------------------------------------------------------------- icons
def phone_icon(c, x, y, s, k):
    """Simple smartphone glyph; (x,y)=top-left, s=height."""
    if k <= 0: return
    w = s * 0.52; a = int(255 * k)
    c.d.rounded_rectangle([x, y, x + w, y + s], s * 0.1, fill=(235, 240, 255, a))
    c.d.rounded_rectangle([x + 8, y + 22, x + w - 8, y + s - 22], s * 0.06, fill=(40, 70, 150, a))
    c.d.rounded_rectangle([x + w / 2 - 22, y + 8, x + w / 2 + 22, y + 14], 3, fill=(40, 40, 60, a))

def arrow(c, x0, y0, x1, y1, prog, col, width=10):
    """Animated curved arrow drawn along a quadratic path up to `prog`."""
    if prog <= 0: return
    mx, my = (x0 + x1) / 2 + 170, (y0 + y1) / 2
    pts = []
    n = 40
    for i in range(int(n * prog) + 1):
        t = i / n
        px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1
        py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1
        pts.append((px, py))
    if len(pts) > 1:
        c.d.line(pts, fill=col + (255,), width=width, joint="curve")
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        L = 34
        c.d.polygon([(bx + 8 * math.cos(ang), by + 8 * math.sin(ang)),
                     (bx - L * math.cos(ang - 0.5), by - L * math.sin(ang - 0.5)),
                     (bx - L * math.cos(ang + 0.5), by - L * math.sin(ang + 0.5))], fill=col + (255,))

def progress(c, idx, total, frac):
    gap, x0, x1, y = 12, SAFE_L, SAFE_R, 150
    seg = (x1 - x0 - gap * (total - 1)) / total
    for i in range(total):
        sx = x0 + i * (seg + gap)
        c.d.rounded_rectangle([sx, y, sx + seg, y + 9], 4, fill=(255, 255, 255, 60))
        f = 1 if i < idx else (frac if i == idx else 0)
        if f > 0:
            c.d.rounded_rectangle([sx, y, sx + seg * f, y + 9], 4, fill=YEL + (255,))
    c.text((SAFE_L, 190), BRAND + "  •  " + TOPIC_TAG, F(28, "Medium"), MUTED, anchor="lm")

# ---------------------------------------------------------------- scenes
# each: (name, seconds, draw(t, c), sfx[(time, kind)], cam_punch[(start, dur)])
SCENES = []
def scene(name, secs, sfx=(), punches=()):
    def deco(fn):
        SCENES.append(dict(name=name, secs=secs, fn=fn, sfx=list(sfx), punches=list(punches)))
        return fn
    return deco

TOP = SAFE_T + 30     # first content row

@scene("01_hook", 3.6, sfx=[(0.0, "boom"), (0.35, "stamp")], punches=[(0.0, 0.5)])
def s1(t, c):
    # Frame 0 already carries the full hook (no slow reveal)
    c.card([SAFE_L, TOP, SAFE_R, TOP + 520], 44, 1.0)
    phone_icon(c, SAFE_L + 50, TOP + 60, 210, 1.0)
    c.text((SAFE_L + 210, TOP + 110), "₹30,000 ka phone", F(56), WHITE, anchor="lm")
    c.text((SAFE_L + 210, TOP + 200), "No Cost EMI pe", F(48, "Medium"), MUTED, anchor="lm")
    k = 0.88 + 0.12 * back(p(t, 0.0, 0.35))
    c.text((CX, TOP + 380), "₹1,974 EXTRA?", F(108 * k), YEL, anchor="mm")
    sk = p(t, 0.35, 0.3)
    if sk > 0:
        s = 1.6 - 0.6 * back(sk)
        f = F(54 * s)
        lbl = "FREE NAHI HAI"
        w = c.d.textlength(lbl, font=f) + 60; h = f.size + 36
        cx, cy = CX, TOP + 610
        stamp = Image.new("RGBA", (int(w) + 20, int(h) + 20), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stamp)
        sd.rounded_rectangle([10, 10, w + 10, h + 10], 14, outline=RED + (255,), width=8,
                             fill=(255, 86, 86, 60))
        sd.text(((w + 20) / 2, (h + 20) / 2), lbl, font=f, fill=RED + (255,), anchor="mm")
        stamp = stamp.rotate(-6, resample=Image.BICUBIC, expand=True)
        c.ov.alpha_composite(stamp, (int(cx - stamp.width / 2), int(cy - stamp.height / 2)))

@scene("02_checkout", 4.8, sfx=[(0.0, "whoosh"), (1.4, "pop"), (2.8, "whoosh")])
def s2(t, c):
    k = ease(p(t, 0, 0.45)); dy = (1 - k) * 90
    # checkout screen mockup
    x0, y0, x1, y1 = SAFE_L + 40, TOP + dy, SAFE_R - 40, TOP + 610 + dy
    c.card([x0, y0, x1, y1], 40, k, tint=(245, 247, 252), border=(255, 255, 255))
    c.text((x0 + 40, y0 + 60), "Checkout", F(40), INK, k, anchor="lm")
    c.text((x1 - 40, y0 + 60), "Total  ₹30,000", F(34, "Medium"), (90, 90, 110), k, anchor="rm")
    c.d.line([(x0 + 40, y0 + 110), (x1 - 40, y0 + 110)], fill=(210, 214, 225, int(255 * k)), width=3)
    opts = [("Full payment", "₹30,000", False), ("No Cost EMI", "6 × ₹5,000", True)]
    for i, (a, b, sel) in enumerate(opts):
        oy = y0 + 150 + i * 150
        kk = ease(p(t, 0.3 + i * 0.25, 0.4))
        bc = (52, 140, 255) if sel and t > 1.4 else (220, 224, 235)
        c.d.rounded_rectangle([x0 + 40, oy, x1 - 40, oy + 120], 24,
                              fill=(255, 255, 255, int(255 * kk)), outline=bc + (int(255 * kk),), width=5)
        c.d.ellipse([x0 + 70, oy + 40, x0 + 110, oy + 80], outline=bc + (int(255 * kk),), width=5,
                    fill=(52, 140, 255, 255) if sel and t > 1.4 else None)
        c.text((x0 + 140, oy + 60), a, F(40, "Medium"), INK, kk, anchor="lm")
        c.text((x1 - 70, oy + 60), b, F(40), INK, kk, anchor="rm")
    c.pill(CX, y0 + 520, "0% interest", F(40), GRN, (8, 40, 24), p(t, 1.4, 0.4))
    c.pill(CX, TOP + 760, "Toh bank kamata kaise hai?", F(46), YEL, INK, p(t, 2.8, 0.4))

@scene("03_transfer", 6.6, sfx=[(0.0, "whoosh"), (0.5, "pop"), (2.2, "swish"), (3.4, "pop"), (4.8, "ding")],
       punches=[(4.8, 0.5)])
def s3(t, c):
    c.text((CX, TOP + 20), "Asal mein kya hota hai", F(52), WHITE, ease(p(t, 0, 0.4)))
    # left: brand discount, right-lower: bank interest
    k1 = ease(p(t, 0.5, 0.5))
    bx0, by0 = SAFE_L + 20, TOP + 110
    c.card([bx0, by0, bx0 + 500, by0 + 250], 34, k1)
    c.text((bx0 + 40, by0 + 65), "Brand ne diya", F(36, "Medium"), MUTED, k1, anchor="lm")
    c.text((bx0 + 40, by0 + 150), "−" + inr(1326 * ease(p(t, 0.6, 0.8))), F(76), GRN, k1, anchor="lm")
    c.text((bx0 + 40, by0 + 205), "discount", F(30, "Regular"), MUTED, k1, anchor="lm")
    k2 = ease(p(t, 3.4, 0.5))
    ix0, iy0 = SAFE_R - 520, TOP + 470
    c.card([ix0, iy0, SAFE_R - 20, iy0 + 250], 34, k2)
    c.text((ix0 + 40, iy0 + 65), "Bank ne liya", F(36, "Medium"), MUTED, k2, anchor="lm")
    c.text((ix0 + 40, iy0 + 150), "+" + inr(1326 * ease(p(t, 3.5, 0.8))), F(76), RED, k2, anchor="lm")
    c.text((ix0 + 40, iy0 + 205), "interest (15% p.a.)", F(30, "Regular"), MUTED, k2, anchor="lm")
    # the money moving from discount to interest
    arrow(c, bx0 + 440, by0 + 255, ix0 + 120, iy0 - 10, ease(p(t, 2.2, 1.1)), YEL)
    if 2.2 < t < 3.6:  # coin travelling
        u = ease(p(t, 2.2, 1.1))
        mx, my = (bx0 + 440 + ix0 + 120) / 2 + 170, (by0 + 255 + iy0 - 10) / 2
        px = (1 - u) ** 2 * (bx0 + 440) + 2 * (1 - u) * u * mx + u * u * (ix0 + 120)
        py = (1 - u) ** 2 * (by0 + 255) + 2 * (1 - u) * u * my + u * u * (iy0 - 10)
        c.d.ellipse([px - 30, py - 30, px + 30, py + 30], fill=YEL + (255,), outline=(180, 130, 0, 255), width=4)
        c.text((px, py), "₹", F(34), INK)
    c.pill(CX, TOP + 820, "Same paisa. Bas chhupa diya.", F(46), YEL, INK, p(t, 4.8, 0.4))

@scene("04_quiz", 5.4, sfx=[(0.0, "whoosh"), (0.4, "pop"), (0.6, "pop"), (0.8, "pop"),
                            (2.0, "tick"), (3.0, "tick"), (4.0, "tick")])
def s4(t, c):
    k = ease(p(t, 0, 0.4))
    c.card([SAFE_L, TOP, SAFE_R, TOP + 860], 44, k)
    c.text((CX, TOP + 80), "GUESS KARO", F(40), YEL, k)
    c.text((CX, TOP + 160), "Kul extra kitna laga?", F(56), WHITE, k)
    opts = [("A", "₹0"), ("B", "₹500"), ("C", "₹2,000")]
    for i, (a, b) in enumerate(opts):
        kk = back(p(t, 0.4 + i * 0.2, 0.4))
        if kk <= 0: continue
        oy = TOP + 250 + i * 140
        c.d.rounded_rectangle([SAFE_L + 60, oy, SAFE_R - 60, oy + 110], 55,
                              fill=(255, 255, 255, int(30 * clamp(kk))), outline=(255, 255, 255, 120), width=3)
        c.d.ellipse([SAFE_L + 75, oy + 15, SAFE_L + 155, oy + 95], fill=BLUE + (255,))
        c.text((SAFE_L + 115, oy + 55), a, F(40), WHITE, clamp(kk))
        c.text((SAFE_L + 190, oy + 55), b, F(48), WHITE, clamp(kk), anchor="lm")
    # countdown ring
    if t > 1.6:
        rem = 3 - int(clamp((t - 1.6) / 3.0) * 3) if t < 4.6 else 0
        frac = ((t - 1.6) % 1.0)
        cx, cy, r = CX, TOP + 718, 54
        c.d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 60), width=10)
        c.d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * (1 - frac), fill=YEL + (255,), width=10)
        c.text((cx, cy), str(max(rem, 1)), F(64), WHITE)
    c.text((CX, TOP + 818), "Pause karo, comment mein guess likho", F(36, "Medium"), WHITE,
           ease(p(t, 1.0, 0.5)))

@scene("05_bill", 8.4, sfx=[(0.0, "whoosh"), (0.9, "ding"), (2.1, "ding"), (3.3, "ding"),
                            (5.0, "chaching")], punches=[(5.0, 0.6)])
def s5(t, c):
    k = ease(p(t, 0, 0.45)); dy = (1 - k) * 120
    x0, x1 = SAFE_L + 30, SAFE_R - 30
    y0, y1 = TOP + dy, TOP + 880 + dy
    # receipt with zig-zag bottom
    c.glass.append(([x0, y0, x1, y1], 20, k))
    a = int(250 * k)
    c.d.rectangle([x0, y0, x1, y1 - 20], fill=(250, 248, 240, a))
    zz = [(x0, y1 - 20)]
    for i in range(int((x1 - x0) / 30) + 1):
        zz += [(x0 + i * 30 + 15, y1), (x0 + i * 30 + 30, y1 - 20)]
    zz += [(x1, y1 - 20)]
    c.d.polygon(zz, fill=(250, 248, 240, a))
    c.text((CX, y0 + 60), "ASLI BILL", F(40), INK, k)
    c.d.line([(x0 + 40, y0 + 105), (x1 - 40, y0 + 105)], fill=(190, 185, 170, a), width=3)
    rows = [(0.9, "Interest pe 18% GST", 239), (2.1, "Processing fee + GST", 235),
            (3.3, "Cash discount gaya*", 1500)]
    tot = 0
    for i, (st, lab, v) in enumerate(rows):
        kk = ease(p(t, st, 0.4))
        ry = y0 + 170 + i * 110
        if kk > 0:
            hl = clamp(1 - (t - st) / 1.0)
            if hl > 0:
                c.d.rounded_rectangle([x0 + 24, ry - 42, x1 - 24, ry + 42], 14, fill=YEL + (int(140 * hl),))
            c.text((x0 + 50, ry), lab, F(38, "Medium"), INK, kk, anchor="lm")
            val = v * ease(p(t, st, 0.7)); tot += val
            c.text((x1 - 50, ry), "+" + inr(val), F(44), (200, 40, 40), kk, anchor="rm")
    c.d.line([(x0 + 40, y0 + 520), (x1 - 40, y0 + 520)], fill=(60, 60, 70, int(255 * ease(p(t, 4.6, 0.3)))), width=4)
    kt = p(t, 5.0, 0.5)
    if kt > 0:
        s = 1 + 0.12 * math.sin(math.pi * kt) if kt < 1 else 1.0
        shake = 10 * math.sin(t * 60) * max(0, 1 - (t - 5.0) / 0.6) if t < 5.6 else 0
        c.text((x0 + 50, y0 + 610), "Extra kharcha", F(44), INK, 1, anchor="lm")
        c.text((x1 - 50 + shake, y0 + 610), "+" + inr(tot), F(72 * s), (210, 30, 30), 1, anchor="rm")
    c.text((CX, y0 + 720), "*example: full payment pe milne wala bank offer", F(28, "Regular"),
           (110, 105, 95), ease(p(t, 3.6, 0.5)))
    c.pill(CX, y0 + 810, "Answer: C ke kareeb!", F(42), GRN, (8, 40, 24), p(t, 6.2, 0.4))

@scene("06_rule", 5.8, sfx=[(0.0, "whoosh"), (1.4, "stamp")], punches=[(1.4, 0.5)])
def s6(t, c):
    k = ease(p(t, 0, 0.45))
    c.card([SAFE_L, TOP, SAFE_R, TOP + 620], 44, k)
    c.text((CX, TOP + 75), "SIMPLE RULE", F(40), YEL, k)
    c.text((CX, TOP + 185), "EMI ke bina", F(76), WHITE, k)
    c.text((CX, TOP + 280), "nahi le sakte?", F(76), WHITE, k)
    c.pill(CX, TOP + 420, "Toh abhi mat lo", F(56), RED, WHITE, p(t, 1.4, 0.4))
    k3 = ease(p(t, 2.8, 0.5))
    c.text((CX, TOP + 545), "No Cost EMI bhi loan hai, CIBIL mein dikhega", F(36, "Medium"), MUTED, k3)

@scene("07_cta", 5.0, sfx=[(0.0, "whoosh"), (1.2, "pop"), (2.6, "pop")])
def s7(t, c):
    k = ease(p(t, 0, 0.45))
    c.card([SAFE_L, TOP, SAFE_R, TOP + 560], 44, k)
    c.text((CX, TOP + 80), "COMMENT KARO", F(40), YEL, k)
    c.text((CX, TOP + 175), "Aapne last No Cost EMI", F(54), WHITE, k)
    c.text((CX, TOP + 255), "pe kya liya tha?", F(54), WHITE, k)
    c.pill(CX - 175, TOP + 420, "SAVE karo", F(44), WHITE, INK, p(t, 1.2, 0.4))
    c.pill(CX + 175, TOP + 420, "Follow", F(44), YEL, INK, p(t, 1.4, 0.4))
    # loop line: leads straight back into the hook on replay
    c.text((CX, TOP + 660), "...aur agli baar ₹30,000 ka phone dikhe toh", F(36, "Medium"), WHITE,
           ease(p(t, 2.6, 0.5)))
    c.text((CX, TOP + 720), "Sirf educational content. Financial advice nahi.", F(26, "Regular"), MUTED,
           ease(p(t, 1.0, 0.5)))

# ---------------------------------------------------------------- sound effects (synthesised)
SR = 48000
def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)

def sfx(kind):
    rng = np.random.default_rng(7)
    if kind == "whoosh":
        n = int(0.45 * SR); noise = rng.standard_normal(n)
        t = np.arange(n) / SR
        # moving band: crude by mixing differenced noise with rising weight
        hi = np.diff(noise, prepend=0)
        sweep = np.sin(np.pi * t / t[-1]) ** 2
        y = (noise * 0.3 + hi * 0.7 * (t / t[-1])) * sweep
        y = np.convolve(y, np.ones(18) / 18, mode="same")
        return y * 0.55
    if kind == "pop":
        n = int(0.12 * SR); t = np.arange(n) / SR
        f = 900 * np.exp(-t * 30) + 300
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 0.03) * 0.6
    if kind == "tick":
        n = int(0.06 * SR); t = np.arange(n) / SR
        return np.sin(2 * np.pi * 2200 * t) * _env(n, 0.001, 0.01) * 0.5
    if kind == "ding":
        n = int(0.7 * SR); t = np.arange(n) / SR
        y = sum(a * np.sin(2 * np.pi * f * t) for f, a in [(1320, 1), (2640, 0.35), (3960, 0.15)])
        return y * _env(n, 0.002, 0.18) * 0.35
    if kind == "chaching":
        a = sfx("ding"); n = len(a)
        b = np.zeros(n + int(0.09 * SR)); b[: n] += a
        t = np.arange(n) / SR
        b[int(0.09 * SR):] += np.sin(2 * np.pi * 1760 * t) * _env(n, 0.002, 0.25) * 0.4
        clk = rng.standard_normal(int(0.05 * SR)) * _env(int(0.05 * SR), 0.001, 0.008) * 0.6
        b[: len(clk)] += clk
        return b
    if kind == "stamp":
        n = int(0.3 * SR); t = np.arange(n) / SR
        thump = np.sin(2 * np.pi * (90 + 60 * np.exp(-t * 20)) * t) * _env(n, 0.001, 0.08)
        clk = rng.standard_normal(n) * _env(n, 0.001, 0.01) * 0.5
        return (thump + clk) * 0.8
    if kind == "boom":
        n = int(0.6 * SR); t = np.arange(n) / SR
        return np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 8)) * t) * _env(n, 0.003, 0.25) * 0.7
    if kind == "swish":
        return sfx("whoosh")[::-1] * 0.8
    raise ValueError(kind)

def build_audio(path):
    total = sum(s["secs"] for s in SCENES)
    mix = np.zeros(int(total * SR) + SR)
    off = 0.0
    for s in SCENES:
        for at, kind in s["sfx"]:
            y = sfx(kind); i = int((off + at) * SR)
            mix[i:i + len(y)] += y[: len(mix) - i]
        off += s["secs"]
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.5        # leave headroom under the voice
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return total

# ---------------------------------------------------------------- render
def frame_at(cam, si, t):
    s = SCENES[si]
    base = cam.frame()
    k = 0.0
    for st, du in s["punches"]:
        if st <= t < st + du + 0.25:
            k = max(k, back(p(t, st, 0.18)) if t < st + du else 1 - ease(p(t, st + du, 0.25)))
    base = punch(base, k)
    base = base.convert("RGBA"); base.alpha_composite(scrim()); base = base.convert("RGB")
    c = Ctx(base)
    progress(c, si, len(SCENES), t / s["secs"])
    s["fn"](t, c)
    return c.compose()

def render_scene(cam, si):
    s = SCENES[si]; n = int(round(s["secs"] * FPS))
    tmp = f"{OUT}/{s['name']}.tmp.mp4"
    pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                           "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        pr.stdin.write(frame_at(cam, si, i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait() == 0:
        os.replace(tmp, f"{OUT}/{s['name']}.mp4")

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "frames"
    camp = sys.argv[sys.argv.index("--cam") + 1] if "--cam" in sys.argv else None
    if mode == "frames":
        cam = Cam(None)
        picks = {"01_hook": [0.0, 1.2], "02_checkout": [3.6], "03_transfer": [2.8, 6.0],
                 "04_quiz": [2.5], "05_bill": [5.3, 7.8], "06_rule": [4.5], "07_cta": [4.5]}
        for si, s in enumerate(SCENES):
            for tt in picks[s["name"]]:
                frame_at(cam, si, tt).save(f"{ROOT}/f_{s['name']}_{tt:.1f}.png")
        return
    cam = Cam(camp)
    for si in range(len(SCENES)):
        render_scene(cam, si)
        print("scene", SCENES[si]["name"], "ok", flush=True)
    with open(f"{OUT}/list.txt", "w") as f:
        for s in SCENES: f.write(f"file '{OUT}/{s['name']}.mp4'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                    f"{OUT}/list.txt", "-c", "copy", f"{ROOT}/video_only.mp4"], check=True)
    build_audio(f"{ROOT}/sfx.wav")
    final = f"{ROOT}/no_cost_emi_v2.mp4"
    if camp:   # mix Kapil's voice (from the recording) with the SFX bed
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{ROOT}/video_only.mp4", "-i", camp,
                        "-i", f"{ROOT}/sfx.wav", "-filter_complex",
                        "[1:a]loudnorm=I=-14:TP=-1.5[v];[2:a]volume=0.45[s];[v][s]amix=inputs=2:normalize=0[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                        "-shortest", final], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{ROOT}/video_only.mp4", "-i",
                        f"{ROOT}/sfx.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", "-movflags", "+faststart", final], check=True)
    print("done", final)

if __name__ == "__main__":
    main()
