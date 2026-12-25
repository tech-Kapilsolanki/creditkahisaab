#!/usr/bin/env python3
""""Hisaab Bold" look (25 Dec 2026, Kapil): dark navy, one huge before→after number, condensed display
headlines, category tag chip with date, our yellow accent and the AAJ KA HISAAB receipt.
Our own system: navy + yellow brand colours, Roboto Condensed ExtraBold (OFL) display type.
Design principles learned from fast-growing card pages; no other creator's layout, fonts or wording.

Spec = same as carousel.py/looks.py. Extra optional cover keys:
  "was": old value shown struck through before an arrow and "big" (e.g. "₹25,000 cap" → "₹0 NUKSAAN")
  "hl":  a phrase inside the title to paint yellow
python3 bold.py spec.json outdir [category]
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
import reel_v2 as R
import carousel as C
import looks as L

W, H, M = 1080, 1350, 80
F = R.F
_HERE = os.path.dirname(os.path.abspath(__file__))
_DF = os.path.join(_HERE, "fonts", "RobotoFlex-Cond.ttf")
if not os.path.exists(_DF):  # cloud sessions: system copy of the same OFL font
    _DF = "/usr/share/fonts/truetype/google-fonts/ofl/roboto/Roboto[wdth,wght].ttf"
_dc = {}
def D(sz, wght=800, wdth=75):
    k = (int(sz), wght, wdth)
    if k not in _dc:
        f = ImageFont.truetype(_DF, int(sz))
        try: f.set_variation_by_axes([wght, wdth])
        except Exception: pass
        _dc[k] = f
    return _dc[k]

NAVY, NAVY2 = (10, 17, 40), (16, 27, 60)
WHITE, MUTED = (244, 247, 255), (184, 196, 217)  # #B8C4D9: brighter small text (Gemini, 25 Dec)
RAD = 14
YEL, INK = (255, 204, 41), (18, 18, 24)
G, RD = (52, 214, 138), (255, 92, 92)
CAT = {"CIBIL": (31, 157, 99), "CARD": (214, 51, 74), "LOAN": (47, 99, 216), "BUDGET": (201, 138, 0)}


def theme(cat):
    return dict(bg=NAVY, ink=WHITE, mute=MUTED, accent=CAT.get(cat, (214, 51, 74)), hl=YEL,
                box=NAVY2, line=(52, 68, 112), big=YEL)


def base(t):
    im = Image.new("RGBA", (W, H), NAVY + (255,))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    for r, a in [(620, 18), (460, 22), (300, 26)]:
        g.ellipse([W - r, -r, W + r, r], fill=t["accent"] + (a,))
    im.alpha_composite(glow)
    return im


def caps_lines(d, s, f, maxw):
    return C.wrap(d, s.upper(), f, maxw)


def headline(d, xy, s, f, maxw, hl=None, lh=1.02):
    x, y = xy
    hl = (hl or "").upper()
    for ln in caps_lines(d, s, f, maxw):
        if hl and hl in ln:
            a, b = ln.split(hl, 1)
            d.text((x, y), a, font=f, fill=WHITE); xx = x + d.textlength(a, font=f)
            d.text((xx, y), hl, font=f, fill=YEL); xx += d.textlength(hl, font=f)
            d.text((xx, y), b, font=f, fill=WHITE)
        elif hl and any(w in ln for w in hl.split()):
            xx = x
            for w in ln.split(" "):
                d.text((xx, y), w, font=f, fill=YEL if w in hl.split() else WHITE); xx += d.textlength(w + " ", font=f)
        else:
            d.text((x, y), ln, font=f, fill=WHITE)
        y += f.size * lh
    return y


def arrow(d, x, y, w, col, th=8):
    d.line([(x, y), (x + w - 18, y)], fill=col, width=th)
    d.polygon([(x + w, y), (x + w - 26, y - 18), (x + w - 26, y + 18)], fill=col)


def chrome(d, t, spec, i, n):
    tag = spec.get("tag") or "CREDIT KA HISAAB"
    f = D(30, 700, 90); w = d.textlength(tag, font=f) + 34
    d.rounded_rectangle([M, 58, M + w, 104], 8, fill=t["accent"])
    d.text((M + 17, 81), tag, font=f, fill=WHITE, anchor="lm")
    d.text((W - M, 81), f"{i:02d} / {n:02d}", font=D(30, 600, 90), fill=MUTED, anchor="rm")
    fy = H - 72
    d.rectangle([M, fy - 22, M + 12, fy + 22], fill=YEL)
    d.text((M + 28, fy), R.HANDLE, font=F(26, "Medium"), fill=MUTED, anchor="lm")
    if i < n:
        d.text((W - M - 56, fy), "SWIPE", font=D(30, 700, 90), fill=YEL, anchor="rm")
        arrow(d, W - M - 44, fy, 44, YEL, 5)


def cover(im, d, t, s):
    y = 190
    y = headline(d, (M, y), s["title"], D(104), W - 2 * M, s.get("hl")) + 40
    big, was = s.get("big", ""), s.get("was")
    if was:
        fw = D(76, 700, 85); ww = d.textlength(was, font=fw)
        d.text((M, y + 40), was, font=fw, fill=MUTED, anchor="lm")
        d.line([(M - 6, y + 44), (M + ww + 6, y + 36)], fill=RD, width=9)
        arrow(d, M + ww + 30, y + 40, 70, MUTED)
        y += 100
    fb = D(260)
    while d.textlength(big, font=fb) > W - 2 * M and fb.size > 120: fb = D(fb.size - 10)
    d.text((M - 6, y), big, font=fb, fill=YEL)
    y += fb.size * 1.05
    L.para(d, (M, y + 10), s.get("sub", ""), F(40, "Medium"), MUTED, W - 2 * M, 1.35)


def tip(im, d, t, s):
    y0 = 170
    d.text((M, y0), f"{s['n']:02d}", font=D(140), fill=YEL)
    y = headline(d, (M + 180, y0 + 10), s["title"], D(76), W - 2 * M - 170, s.get("hl"))
    y = max(y, y0 + 140) + 26
    y = L.para(d, (M, y), s["body"], F(42, "Regular"), WHITE, W - 2 * M, 1.38) + 40
    if "visual" in s: y = L.visual(d, t, "bold", s["visual"], y) + 28
    if "pro" in s:
        lines = C.wrap(d, "Pro tip: " + s["pro"], F(34, "Medium"), W - 2 * M - 60)
        h = 44 + len(lines) * 34 * 1.3
        d.rounded_rectangle([M, y, W - M, y + h], RAD, fill=YEL)
        L.para(d, (M + 30, y + 22), "Pro tip: " + s["pro"], F(34, "Medium"), INK, W - 2 * M - 60, 1.3)


def stat(im, d, t, s):
    y = headline(d, (M, 170), s["title"], D(84), W - 2 * M, s.get("hl")) + 30
    rows = s["rows"]; h = 40 + 130 * len(rows)
    d.rounded_rectangle([M, y, W - M, y + h], RAD, fill=NAVY2, outline=t["line"], width=2); yy = y + 76
    for j, (lab, val) in enumerate(rows):
        if j: d.line([(M + 30, yy - 65), (W - M - 30, yy - 65)], fill=t["line"], width=2)
        fl = F(38, "Medium"); lw = d.textlength(lab, font=fl)
        fv = D(84)
        while d.textlength(val, font=fv) + lw > W - 2 * M - 110 and fv.size > 40: fv = D(fv.size - 4)
        while d.textlength(val, font=fv) + d.textlength(lab, font=fl) > W - 2 * M - 110 and fl.size > 28: fl = F(fl.size - 2)
        d.text((M + 36, yy), lab, font=fl, fill=WHITE, anchor="lm")
        d.text((W - M - 36, yy), val, font=fv, fill=YEL, anchor="rm"); yy += 130
    if s.get("note"): L.para(d, (M, y + h + 26), s["note"], F(29, "Regular"), MUTED, W - 2 * M)


def rules(im, d, t, s):
    d.text((M, 175), s.get("kicker", "GOLDEN RULES"), font=D(34, 700, 90), fill=YEL)
    y = headline(d, (M, 225), s["title"], D(90), W - 2 * M) + 34
    for j, r in enumerate(s["rules"][:3], 1):
        lines = C.wrap(d, r, F(42, "Medium"), W - 2 * M - 190)
        h = max(170, 64 + len(lines) * 42 * 1.3)
        d.rounded_rectangle([M, y, W - M, y + h], RAD, fill=NAVY2)
        d.rounded_rectangle([M, y, M + 12, y + h], 6, fill=YEL)
        d.text((M + 52, y + h / 2), str(j), font=D(110), fill=YEL, anchor="lm")
        L.para(d, (M + 160, y + h / 2 - len(lines) * 42 * 1.3 / 2 + 4), r, F(42, "Medium"), WHITE, W - 2 * M - 190, 1.3)
        y += h + 22
    if s.get("note"): L.para(d, (M, y + 6), s["note"], F(26, "Regular"), MUTED, W - 2 * M)


def cta(im, d, t, s):
    y = headline(d, (M, 175), s["title"], D(96), W - 2 * M, s.get("hl")) + 20
    y = L.para(d, (M, y), s["body"], F(38, "Medium"), MUTED, W - 2 * M, 1.35) + 30
    if s.get("hisaab"):
        y = C.receipt(d, y, s["hisaab"]) + 34
        d.text((W // 2, y), "HISAAB CLEAR?", font=D(58), fill=YEL, anchor="mm"); y += 70
    bw = (W - 2 * M - 40) / 3
    for j, (lab, col, fg) in enumerate([("SAVE KARO", WHITE, INK), ("SHARE KARO", YEL, INK), ("FOLLOW", t["accent"], WHITE)]):
        x0 = M + j * (bw + 20)
        d.rounded_rectangle([x0, y, x0 + bw, y + 84], RAD, fill=col)
        d.text((x0 + bw / 2, y + 42), lab, font=D(36, 700, 90), fill=fg, anchor="mm")
    L.para(d, (M, y + 110), "Sirf educational content. Financial advice nahi.", F(24, "Regular"), MUTED, W - 2 * M)


def template(im, d, t, s):
    L.template(im, d, t, "bold", s)


KIND = {"cover": cover, "tip": tip, "stat": stat, "rules": rules, "cta": cta, "template": template}


def render(spec, outdir, cat=None):
    cat = cat or spec.get("category", "CARD"); t = theme(cat)
    os.makedirs(outdir, exist_ok=True); n = len(spec["slides"]); out = []
    for i, s in enumerate(spec["slides"], 1):
        im = base(t)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        KIND[s["type"]](lay, dl, t, s)
        bb = lay.getbbox()
        if bb:  # centre the content block between the tag bar and the footer
            top, bot = 140, H - 120
            off = int(max(top, top + ((bot - top) - (bb[3] - bb[1])) / 2) - bb[1])
            if s["type"] == "cover": off = int(min(off, (bot - top - (bb[3] - bb[1])) * 0.35 + top - bb[1]))
            im.alpha_composite(lay, (0, off))
        d = ImageDraw.Draw(im); chrome(d, t, spec, i, n)
        p = os.path.join(outdir, f"slide_{i:02d}.png"); im.convert("RGB").save(p); out.append(p)
    return out


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    print(*render(spec, sys.argv[2], *(sys.argv[3:4])), sep="\n")
