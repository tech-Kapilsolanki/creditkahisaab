#!/usr/bin/env python3
"""Instagram carousel generator (1080x1350, 4:5), same brand look as the reels.

python3 carousel.py spec.json outdir/
spec = {"tag": "CIBIL SCORE", "slides": [
  {"type": "cover", "kicker": "...", "title": "...", "big": "750+", "sub": "..."},
  {"type": "tip", "n": 1, "title": "...", "body": "...", "visual": {"kind": "bar", "label": "...", "value": 30, "max": 100, "ok": true}},
  {"type": "tip", "n": 2, "title": "...", "body": "...", "visual": {"kind": "check", "items": [["...", true], ["...", false]]}},
  {"type": "stat", "title": "...", "rows": [["label", "value"], ...], "note": "..."},
  {"type": "rules", "title": "Card ke 3 Golden Rules", "rules": ["...", "...", "..."], "note": "..."},
  {"type": "template", "title": "...", "to": "Bank ki email pe bhejo:", "message": "line1\\nline2", "pro": "..."},
  {"type": "cta", "title": "...", "body": "..."}]}
"""
import json, os, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw
import reel_v2 as R

W, H = 1080, 1350
M = 80                     # margin
YEL, RED, GRN, WHITE, MUTED, INK = R.YEL, R.RED, R.GRN, R.WHITE, R.MUTED, R.INK
F = R.F

def bg(seed=0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rgb = np.zeros((H, W, 3), np.float32) + np.array(R.NAVY, np.float32)
    gx = 300 + (seed % 3) * 240
    glow = np.exp(-(((xx - gx) / 600) ** 2 + ((yy - 420) / 520) ** 2))[..., None]
    rgb += glow * np.array([34, 70, 160], np.float32)
    grid = ((xx % 54 < 3) & (yy % 54 < 3)).astype(np.float32)[..., None]
    rgb = rgb * (1 - grid * 0.3) + grid * 0.3 * np.array([70, 96, 170], np.float32)
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).convert("RGBA")

def wrap(d, s, f, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def para(d, xy, s, f, fill, maxw, lh=1.3, anchor="la"):
    x, y = xy
    for ln in wrap(d, s, f, maxw):
        d.text((x, y), ln, font=f, fill=fill, anchor=anchor); y += f.size * lh
    return y

def chrome(d, tag, i, n):
    d.text((M, 70), R.HANDLE + "  •  " + tag, font=F(30, "Medium"), fill=MUTED, anchor="lm")
    d.text((W - M, 70), f"{i}/{n}", font=F(30, "Medium"), fill=MUTED, anchor="rm")
    if i < n:   # swipe cue
        d.rounded_rectangle([W - M - 190, H - 100, W - M, H - 50], 25, outline=WHITE, width=3)
        d.text((W - M - 95, H - 75), "Swipe  >", font=F(28, "Medium"), fill=WHITE, anchor="mm")
    d.text((M, H - 75), R.HANDLE, font=F(28, "Medium"), fill=MUTED, anchor="lm")

def watermark(im):
    """Faint handle across the middle of the slide: hard to crop out of a screenshot."""
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.text((W // 2, H // 2 + 120), R.HANDLE, font=F(64), fill=(255, 255, 255, 22), anchor="mm")
    im.alpha_composite(ov.rotate(-18, resample=Image.BICUBIC, center=(W // 2, H // 2)))

def glass(im, box, r=40):
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.rounded_rectangle(box, r, fill=(24, 38, 84, 200), outline=(255, 255, 255, 60), width=2)
    im.alpha_composite(ov)

def cover(im, d, s):
    d.rounded_rectangle([M, 170, M + d.textlength(s["kicker"], font=F(34)) + 60, 240], 35, fill=YEL)
    d.text((M + 30, 205), s["kicker"], font=F(34), fill=INK, anchor="lm")
    y = para(d, (M, 300), s["title"], F(84), WHITE, W - 2 * M, 1.15)
    d.text((W // 2, y + 210), s["big"], font=F(260), fill=YEL, anchor="mm", stroke_width=10, stroke_fill=(0, 0, 0))
    para(d, (M, y + 400), s["sub"], F(40, "Medium"), MUTED, W - 2 * M)

def visual(im, d, v, top):
    if v["kind"] == "bar":
        glass(im, [M, top, W - M, top + 260])
        d.text((M + 40, top + 60), v["label"], font=F(36, "Medium"), fill=MUTED, anchor="lm")
        x0, x1, yb = M + 40, W - M - 40, top + 150
        d.rounded_rectangle([x0, yb, x1, yb + 50], 25, fill=(60, 74, 120))
        frac = v["value"] / v["max"]; col = GRN if v.get("ok", True) else RED
        d.rounded_rectangle([x0, yb, x0 + (x1 - x0) * frac, yb + 50], 25, fill=col)
        if "limit" in v:
            lx = x0 + (x1 - x0) * v["limit"] / v["max"]
            d.line([(lx, yb - 20), (lx, yb + 70)], fill=YEL, width=6)
            d.text((lx, yb + 100), v.get("limit_label", ""), font=F(30), fill=YEL, anchor="mm")
        d.text((x1, top + 60), v.get("value_label", f'{v["value"]}%'), font=F(44), fill=col, anchor="rm")
        return top + 260
    if v["kind"] == "check":
        h = 70 + 95 * len(v["items"])
        glass(im, [M, top, W - M, top + h])
        y = top + 70
        for txt, ok in v["items"]:
            col = GRN if ok else RED
            d.ellipse([M + 40, y - 28, M + 96, y + 28], fill=col)
            cx_ = M + 68
            if ok:
                d.line([(cx_ - 14, y + 1), (cx_ - 4, y + 12), (cx_ + 15, y - 11)], fill=INK, width=7, joint="curve")
            else:
                d.line([(cx_ - 11, y - 11), (cx_ + 11, y + 11)], fill=WHITE, width=7)
                d.line([(cx_ - 11, y + 11), (cx_ + 11, y - 11)], fill=WHITE, width=7)
            d.text((M + 126, y), txt, font=F(38, "Medium"), fill=WHITE, anchor="lm")
            y += 95
        return top + h
    if v["kind"] == "compare":
        glass(im, [M, top, W - M, top + 300])
        half = (W - 2 * M) // 2
        for j, (lab, val, ok) in enumerate(v["items"]):
            cx = M + half * j + half // 2
            d.text((cx, top + 80), lab, font=F(34, "Medium"), fill=MUTED, anchor="mm")
            d.text((cx, top + 180), val, font=F(70), fill=GRN if ok else RED, anchor="mm")
        d.line([(W // 2, top + 40), (W // 2, top + 260)], fill=(255, 255, 255, 60), width=3)
        return top + 300
    return top

def tip(im, d, s):
    d.ellipse([M, 150, M + 120, 270], fill=YEL)
    d.text((M + 60, 210), str(s["n"]), font=F(70), fill=INK, anchor="mm")
    y = para(d, (M + 150, 160), s["title"], F(58), WHITE, W - 2 * M - 150, 1.15)
    y = max(y, 290) + 30
    y = para(d, (M, y), s["body"], F(44, "Regular"), (220, 228, 250), W - 2 * M, 1.35) + 50
    if "visual" in s:
        y = visual(im, d, s["visual"], y) + 30
    if "pro" in s:
        lines = wrap(d, "Pro tip: " + s["pro"], F(34, "Medium"), W - 2 * M - 60)
        h = 44 + len(lines) * 34 * 1.3
        d.rounded_rectangle([M, y, W - M, y + h], 26, fill=(58, 52, 30), outline=YEL, width=3)
        para(d, (M + 30, y + 22), "Pro tip: " + s["pro"], F(34, "Medium"), YEL, W - 2 * M - 60, 1.3)

def stat(im, d, s):
    y = para(d, (M, 160), s["title"], F(60), WHITE, W - 2 * M, 1.15) + 40
    rows = s["rows"]; h = 60 + 110 * len(rows)
    glass(im, [M, y, W - M, y + h])
    yy = y + 85
    for lab, val in rows:
        d.text((M + 40, yy), lab, font=F(38, "Medium"), fill=WHITE, anchor="lm")
        d.text((W - M - 40, yy), val, font=F(44), fill=YEL, anchor="rm")
        yy += 110
    if s.get("note"):
        para(d, (M, y + h + 30), s["note"], F(28, "Regular"), MUTED, W - 2 * M)

def receipt(d, y, text):
    """Signature end card: 'AAJ KA HISAAB' receipt with the one-line takeaway."""
    lines = wrap(d, text, F(36, "Medium"), W - 2 * M - 80)
    h = 145 + len(lines) * 36 * 1.3
    x0, x1 = M, W - M
    d.rectangle([x0, y, x1, y + h - 16], fill=(250, 248, 240))
    zz = [(x0, y + h - 16)]
    for i in range(int((x1 - x0) / 32) + 1):
        zz += [(min(x1, x0 + i * 32 + 16), y + h), (min(x1, x0 + i * 32 + 32), y + h - 16)]
    d.polygon(zz + [(x1, y + h - 16)], fill=(250, 248, 240))
    d.text((W // 2, y + 45), "AAJ KA HISAAB", font=F(34), fill=INK, anchor="mm")
    d.line([(x0 + 40, y + 80), (x1 - 40, y + 80)], fill=(190, 185, 170), width=3)
    para(d, (x0 + 40, y + 100), text, F(36, "Medium"), INK, W - 2 * M - 80, 1.3)
    return y + h

def cta(im, d, s):
    top = 200 if s.get("hisaab") else 260
    y = para(d, (M, top), s["title"], F(76 if not s.get("hisaab") else 66), WHITE, W - 2 * M, 1.15) + 30
    y = para(d, (M, y), s["body"], F(40, "Medium"), MUTED, W - 2 * M, 1.35) + 40
    if s.get("hisaab"):
        y = receipt(d, y, s["hisaab"]) + 40
        d.text((W // 2, y), "Hisaab clear?", font=F(44), fill=YEL, anchor="mm")
        y += 60
    btns = [("SAVE karo", WHITE, INK), ("SHARE karo", YEL, INK), ("FOLLOW", GRN, INK)]
    if s.get("hisaab"):   # compact: one row of three pills
        bw = (W - 2 * M - 40) / 3
        for j, (lab, col, fg) in enumerate(btns):
            x0 = M + j * (bw + 20)
            d.rounded_rectangle([x0, y, x0 + bw, y + 90], 45, fill=col)
            d.text((x0 + bw / 2, y + 45), lab, font=F(34), fill=fg, anchor="mm")
    else:
        for j, (lab, col, fg) in enumerate(btns):
            d.rounded_rectangle([M, y, W - M, y + 110], 55, fill=col)
            d.text((W // 2, y + 55), lab, font=F(44), fill=fg, anchor="mm"); y += 140
    para(d, (M, H - 190), "Sirf educational content. Financial advice nahi.", F(26, "Regular"), MUTED, W - 2 * M)


def rules(im, d, s):
    """Golden Rules slide (MoneySavingExpert-style takeaway, our design): 3 short numbered rules."""
    d.text((M, 175), s.get("kicker", "GOLDEN RULES"), font=F(34), fill=YEL, anchor="lm")
    y = para(d, (M, 220), s["title"], F(60), WHITE, W - 2 * M, 1.15) + 40
    for j, r in enumerate(s["rules"][:3], 1):
        lines = wrap(d, r, F(42, "Medium"), W - 2 * M - 170)
        h = max(150, 60 + len(lines) * 42 * 1.3)
        glass(im, [M, y, W - M, y + h]); d = ImageDraw.Draw(im)
        d.ellipse([M + 30, y + h / 2 - 45, M + 120, y + h / 2 + 45], fill=YEL)
        d.text((M + 75, y + h / 2), str(j), font=F(54), fill=INK, anchor="mm")
        para(d, (M + 150, y + h / 2 - len(lines) * 42 * 1.3 / 2 + 4), r, F(42, "Medium"), WHITE, W - 2 * M - 170, 1.3)
        y += h + 28
    if s.get("note"):
        para(d, (M, y + 6), s["note"], F(28, "Regular"), MUTED, W - 2 * M)

def template(im, d, s):
    """Template ka Hisaab: a ready-to-copy message/email in a paper card."""
    y = para(d, (M, 160), s["title"], F(58), WHITE, W - 2 * M, 1.15) + 30
    if s.get("to"):
        y = para(d, (M, y), s["to"], F(34, "Medium"), MUTED, W - 2 * M, 1.3) + 24
    lines = []
    for p_ in s["message"].split("\n"):
        lines += wrap(d, p_, F(32, "Regular"), W - 2 * M - 80) or [""]
    h = 110 + len(lines) * 32 * 1.4
    d.rounded_rectangle([M, y, W - M, y + h], 26, fill=(250, 248, 240))
    d.text((M + 40, y + 45), "COPY KARO", font=F(28), fill=(120, 110, 80), anchor="lm")
    yy = y + 85
    for ln in lines:
        d.text((M + 40, yy), ln, font=F(32, "Regular"), fill=INK); yy += 32 * 1.4
    if s.get("pro"):
        para(d, (M, y + h + 28), "Pro tip: " + s["pro"], F(32, "Medium"), YEL, W - 2 * M, 1.3)

KIND = {"cover": cover, "tip": tip, "stat": stat, "cta": cta, "rules": rules, "template": template}

def render(spec, outdir):
    os.makedirs(outdir, exist_ok=True)
    n = len(spec["slides"]); paths = []
    for i, s in enumerate(spec["slides"], 1):
        im = bg(i); d = ImageDraw.Draw(im)
        KIND[s["type"]](im, d, s)
        d = ImageDraw.Draw(im)
        chrome(d, spec["tag"], i, n)
        p = os.path.join(outdir, f"slide_{i:02d}.png"); im.convert("RGB").save(p, quality=95); paths.append(p)
    return paths

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    for p in render(spec, sys.argv[2]): print(p)
