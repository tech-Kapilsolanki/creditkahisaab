#!/usr/bin/env python3
"""Extra carousel looks for Credit Ka Hisaab (same spec.json as carousel.py, plus "look").

Looks (patterns common in Indian finance Instagram, drawn in our own brand system):
  classic  -> carousel.py (navy + yellow)            : default / anything
  paper    -> notebook page, ink + highlighter        : explainers, CIBIL, budgeting
  alert    -> white page, bold category bar, big red   : NEWS / rule change
  document -> grey desk + white notice with highlights : Fine Print (MITC/KFS/RBI text)
  pastel   -> soft category colour, rounded stickers   : myths, budgeting, quizzes
Category accent (matches the panel tags): CIBIL green, CARD red, LOAN blue, BUDGET amber.
alert header: prints spec["tag"] (series) when present, else "<CATEGORY> • NEWS" (27 Nov 2026).
Slide types: cover, tip, stat, cta, rules (3 Golden Rules), template (copy-ready message) — 2 Dec 2026.

python3 looks.py spec.json outdir [look] [category]
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFilter
import reel_v2 as R
import carousel as C

W, H, M = 1080, 1350, 80
F = R.F
CAT = {"CIBIL": (31, 157, 99), "CARD": (214, 51, 74), "LOAN": (47, 99, 216), "BUDGET": (201, 138, 0)}
CAT_NAME = {"CIBIL": "CIBIL SCORE", "CARD": "CREDIT CARD", "LOAN": "LOAN", "BUDGET": "BUDGETING"}
INK = (22, 26, 38)


def theme(look, cat):
    a = CAT.get(cat, (214, 51, 74))
    if look == "paper":
        return dict(bg=(251, 248, 238), ink=INK, mute=(98, 98, 110), accent=a, hl=(255, 226, 92),
                    box=(255, 255, 255), line=(210, 204, 186), big=INK)
    if look == "alert":
        return dict(bg=(255, 255, 255), ink=INK, mute=(100, 104, 118), accent=a, hl=(255, 226, 92),
                    box=(245, 246, 250), line=(225, 228, 236), big=a)
    if look == "document":
        return dict(bg=(226, 229, 236), ink=INK, mute=(95, 100, 115), accent=a, hl=(255, 233, 120),
                    box=(255, 255, 255), line=(205, 210, 222), big=INK)
    # pastel
    soft = tuple(int(c + (255 - c) * 0.85) for c in a)
    return dict(bg=soft, ink=INK, mute=(85, 88, 100), accent=a, hl=(255, 255, 255),
                box=(255, 255, 255), line=tuple(int(c + (255 - c) * 0.6) for c in a), big=a)


def base(t, look, i):
    im = Image.new("RGBA", (W, H), t["bg"] + (255,)); d = ImageDraw.Draw(im)
    if look == "paper":
        for y in range(210, H - 120, 64):
            d.line([(0, y), (W, y)], fill=(232, 226, 208), width=2)
        d.line([(M - 24, 0), (M - 24, H)], fill=(240, 170, 170), width=3)
    elif look == "alert":
        d.rectangle([0, 0, W, 130], fill=t["accent"])
    elif look == "document":
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([46, 128, W - 34, H - 106], 18, fill=(0, 0, 0, 60))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([40, 120, W - 40, H - 112], 16, fill=t["box"])
    elif look == "pastel":
        for cx, cy, r in [(W - 120, 260, 170), (90, H - 260, 120)]:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(min(255, c + 12) for c in t["bg"]))
    return im


def chrome(d, t, look, spec, i, n):
    cat = spec.get("category", "")
    if look == "alert":
        d.text((M, 65), "  " + (spec.get("tag") or CAT_NAME.get(cat, "UPDATE") + "  •  NEWS"), font=F(34), fill=(255, 255, 255), anchor="lm")
        d.text((W - M, 65), f"{i}/{n}", font=F(30, "Medium"), fill=(255, 255, 255), anchor="rm")
    else:
        y = 70 if look != "document" else 165
        pill = CAT_NAME.get(cat, "")
        x = M
        if pill:
            w = d.textlength(pill, font=F(24)) + 36
            d.rounded_rectangle([x, y - 22, x + w, y + 22], 22, fill=t["accent"])
            d.text((x + w / 2, y), pill, font=F(24), fill=(255, 255, 255), anchor="mm"); x += w + 16
        d.text((x, y), R.HANDLE, font=F(28, "Medium"), fill=t["mute"], anchor="lm")
        d.text((W - M, y), f"{i}/{n}", font=F(28, "Medium"), fill=t["mute"], anchor="rm")
    fy = H - 75 if look != "document" else H - 60
    d.text((M, fy), R.HANDLE, font=F(26, "Medium"), fill=t["mute"], anchor="lm")
    if i < n:
        d.rounded_rectangle([W - M - 180, fy - 24, W - M, fy + 24], 24, outline=t["ink"], width=3)
        d.text((W - M - 90, fy), "Swipe  >", font=F(26, "Medium"), fill=t["ink"], anchor="mm")


def para(d, xy, s, f, fill, maxw, lh=1.3, hl=None):
    x, y = xy
    for ln in C.wrap(d, s, f, maxw):
        if hl:
            w = d.textlength(ln, font=f)
            d.rectangle([x - 6, y + f.size * 0.45, x + w + 6, y + f.size * 1.08], fill=hl)
        d.text((x, y), ln, font=f, fill=fill); y += f.size * lh
    return y


def top_y(look):
    return {"alert": 190, "document": 230}.get(look, 160)


def cover(im, d, t, look, s):
    y = top_y(look) + 10
    k = s.get("kicker", "EVERY SAVING COUNTS")
    kw = d.textlength(k, font=F(30)) + 50
    d.rounded_rectangle([M, y, M + kw, y + 60], 30, fill=t["ink"])
    d.text((M + kw / 2, y + 30), k, font=F(30), fill=(255, 255, 255), anchor="mm")
    y = para(d, (M, y + 110), s["title"], F(80), t["ink"], W - 2 * M, 1.15, hl=t["hl"] if look == "paper" else None)
    big = s.get("big", "")
    if look == "document":
        d.rounded_rectangle([M, y + 70, W - M, y + 330], 18, outline=t["accent"], width=6)
        d.text((W // 2, y + 200), big, font=F(200), fill=t["accent"], anchor="mm")
    elif look == "pastel":
        f = F(170); cx, cy = W // 2, y + 220
        bw = min(W - 2 * M, d.textlength(big, font=f) + 120)
        d.rounded_rectangle([cx - bw / 2, cy - 140, cx + bw / 2, cy + 140], 140, fill=(255, 255, 255))
        d.text((cx, cy), big, font=f, fill=t["accent"], anchor="mm")
    else:
        d.text((W // 2, y + 210), big, font=F(250), fill=t["big"], anchor="mm")
    para(d, (M, y + 420), s.get("sub", ""), F(38, "Medium"), t["mute"], W - 2 * M)


def box(d, t, look, xy):
    x0, y0, x1, y1 = xy
    if look == "pastel":
        d.rounded_rectangle(xy, 36, fill=t["box"])
    elif look == "paper":
        d.rounded_rectangle(xy, 14, fill=t["box"], outline=t["ink"], width=3)
    else:
        d.rounded_rectangle(xy, 18, fill=t["box"] if look != "document" else (246, 247, 250), outline=t["line"], width=2)


def visual(d, t, look, v, top):
    G, Rr = (31, 157, 99), (214, 51, 74)
    if v["kind"] == "check":
        h = 60 + 90 * len(v["items"]); box(d, t, look, [M, top, W - M, top + h]); y = top + 65
        for txt, ok in v["items"]:
            col = G if ok else Rr
            d.ellipse([M + 36, y - 26, M + 88, y + 26], fill=col); cx = M + 62
            if ok: d.line([(cx - 13, y + 1), (cx - 4, y + 11), (cx + 14, y - 10)], fill=(255, 255, 255), width=6, joint="curve")
            else:
                d.line([(cx - 10, y - 10), (cx + 10, y + 10)], fill=(255, 255, 255), width=6)
                d.line([(cx - 10, y + 10), (cx + 10, y - 10)], fill=(255, 255, 255), width=6)
            d.text((M + 115, y), txt, font=F(36, "Medium"), fill=t["ink"], anchor="lm"); y += 90
        return top + h
    if v["kind"] == "compare":
        box(d, t, look, [M, top, W - M, top + 280]); half = (W - 2 * M) // 2
        for j, (lab, val, ok) in enumerate(v["items"]):
            cx = M + half * j + half // 2
            d.text((cx, top + 75), lab, font=F(32, "Medium"), fill=t["mute"], anchor="mm")
            d.text((cx, top + 170), val, font=F(66), fill=G if ok else Rr, anchor="mm")
        d.line([(W // 2, top + 40), (W // 2, top + 240)], fill=t["line"], width=3)
        return top + 280
    if v["kind"] == "bar":
        box(d, t, look, [M, top, W - M, top + 240])
        d.text((M + 40, top + 60), v["label"], font=F(34, "Medium"), fill=t["mute"], anchor="lm")
        x0, x1, yb = M + 40, W - M - 40, top + 140
        d.rounded_rectangle([x0, yb, x1, yb + 46], 23, fill=t["line"])
        col = G if v.get("ok", True) else Rr
        d.rounded_rectangle([x0, yb, x0 + (x1 - x0) * v["value"] / v["max"], yb + 46], 23, fill=col)
        d.text((x1, top + 60), v.get("value_label", f'{v["value"]}%'), font=F(42), fill=col, anchor="rm")
        return top + 240
    return top


def tip(im, d, t, look, s):
    y0 = top_y(look)
    d.ellipse([M, y0, M + 110, y0 + 110], fill=t["accent"])
    d.text((M + 55, y0 + 55), str(s["n"]), font=F(62), fill=(255, 255, 255), anchor="mm")
    y = para(d, (M + 140, y0 + 8), s["title"], F(54), t["ink"], W - 2 * M - 140, 1.15)
    y = max(y, y0 + 130) + 24
    y = para(d, (M, y), s["body"], F(40, "Regular"), t["ink"], W - 2 * M, 1.35) + 40
    if "visual" in s: y = visual(d, t, look, s["visual"], y) + 28
    if "pro" in s:
        lines = C.wrap(d, "Pro tip: " + s["pro"], F(32, "Medium"), W - 2 * M - 60)
        h = 40 + len(lines) * 32 * 1.3
        d.rounded_rectangle([M, y, W - M, y + h], 20, fill=t["hl"] if look != "pastel" else (255, 248, 214))
        para(d, (M + 30, y + 20), "Pro tip: " + s["pro"], F(32, "Medium"), t["ink"], W - 2 * M - 60, 1.3)


def stat(im, d, t, look, s):
    y = para(d, (M, top_y(look)), s["title"], F(56), t["ink"], W - 2 * M, 1.15) + 34
    rows = s["rows"]; h = 50 + 100 * len(rows)
    box(d, t, look, [M, y, W - M, y + h]); yy = y + 75
    for j, (lab, val) in enumerate(rows):
        if j: d.line([(M + 30, yy - 50), (W - M - 30, yy - 50)], fill=t["line"], width=2)
        d.text((M + 36, yy), lab, font=F(36, "Medium"), fill=t["ink"], anchor="lm")
        d.text((W - M - 36, yy), val, font=F(42), fill=t["accent"], anchor="rm"); yy += 100
    if s.get("note"): para(d, (M, y + h + 26), s["note"], F(27, "Regular"), t["mute"], W - 2 * M)


def cta(im, d, t, look, s):
    y = para(d, (M, top_y(look) + 10), s["title"], F(64), t["ink"], W - 2 * M, 1.15) + 24
    y = para(d, (M, y), s["body"], F(38, "Medium"), t["mute"], W - 2 * M, 1.35) + 34
    if s.get("hisaab"):
        y0 = y; y = C.receipt(d, y, s["hisaab"])
        if look in ("paper", "pastel", "alert"):
            d.line([(M, y0), (W - M, y0)], fill=t["line"], width=3)
            d.line([(M, y0), (M, y - 16)], fill=t["line"], width=3); d.line([(W - M, y0), (W - M, y - 16)], fill=t["line"], width=3)
        y += 34
        d.text((W // 2, y), "Hisaab clear?", font=F(44), fill=t["accent"], anchor="mm"); y += 60
    bw = (W - 2 * M - 40) / 3
    for j, (lab, col, fg) in enumerate([("SAVE karo", t["ink"], (255, 255, 255)), ("SHARE karo", t["accent"], (255, 255, 255)), ("FOLLOW", (255, 214, 63), INK)]):
        x0 = M + j * (bw + 20)
        d.rounded_rectangle([x0, y, x0 + bw, y + 88], 44, fill=col)
        d.text((x0 + bw / 2, y + 44), lab, font=F(32), fill=fg, anchor="mm")
    para(d, (M, H - 190 if look != "document" else H - 175), "Sirf educational content. Financial advice nahi.", F(25, "Regular"), t["mute"], W - 2 * M)



def rules(im, d, t, look, s):
    y0 = top_y(look)
    d.text((M, y0 + 14), s.get("kicker", "GOLDEN RULES"), font=F(32), fill=t["accent"], anchor="lm")
    y = para(d, (M, y0 + 52), s["title"], F(56), t["ink"], W - 2 * M, 1.15) + 36
    for j, r in enumerate(s["rules"][:3], 1):
        lines = C.wrap(d, r, F(40, "Medium"), W - 2 * M - 170)
        h = max(140, 56 + len(lines) * 40 * 1.3)
        box(d, t, look, [M, y, W - M, y + h])
        d.ellipse([M + 30, y + h / 2 - 42, M + 114, y + h / 2 + 42], fill=t["accent"])
        d.text((M + 72, y + h / 2), str(j), font=F(50), fill=(255, 255, 255), anchor="mm")
        para(d, (M + 145, y + h / 2 - len(lines) * 40 * 1.3 / 2 + 4), r, F(40, "Medium"), t["ink"], W - 2 * M - 170, 1.3)
        y += h + 24
    if s.get("note"): para(d, (M, y + 6), s["note"], F(27, "Regular"), t["mute"], W - 2 * M)


def template(im, d, t, look, s):
    y = para(d, (M, top_y(look)), s["title"], F(54), t["ink"], W - 2 * M, 1.15) + 26
    if s.get("to"): y = para(d, (M, y), s["to"], F(32, "Medium"), t["mute"], W - 2 * M, 1.3) + 20
    lines = []
    for p_ in s["message"].split("\n"):
        lines += C.wrap(d, p_, F(31, "Regular"), W - 2 * M - 80) or [""]
    h = 105 + len(lines) * 31 * 1.4
    box(d, t, look, [M, y, W - M, y + h])
    d.text((M + 40, y + 44), "COPY KARO", font=F(27), fill=t["accent"], anchor="lm")
    yy = y + 82
    for ln in lines:
        d.text((M + 40, yy), ln, font=F(31, "Regular"), fill=t["ink"]); yy += 31 * 1.4
    if s.get("pro"):
        pl = C.wrap(d, "Pro tip: " + s["pro"], F(30, "Medium"), W - 2 * M - 60); ph = 40 + len(pl) * 30 * 1.3
        d.rounded_rectangle([M, y + h + 24, W - M, y + h + 24 + ph], 20, fill=t["hl"] if look != "pastel" else (255, 248, 214))
        para(d, (M + 30, y + h + 44), "Pro tip: " + s["pro"], F(30, "Medium"), t["ink"], W - 2 * M - 60, 1.3)

KIND = {"cover": cover, "tip": tip, "stat": stat, "cta": cta, "rules": rules, "template": template}


def render(spec, outdir, look=None, cat=None):
    look = look or spec.get("look", "classic"); cat = cat or spec.get("category", "CARD")
    if look == "classic":
        return C.render(spec, outdir)
    spec = dict(spec, category=cat); t = theme(look, cat)
    os.makedirs(outdir, exist_ok=True); n = len(spec["slides"]); out = []
    for i, s in enumerate(spec["slides"], 1):
        im = base(t, look, i); d = ImageDraw.Draw(im)
        KIND[s["type"]](im, d, t, look, s); chrome(d, t, look, spec, i, n)
        p = os.path.join(outdir, f"slide_{i:02d}.png"); im.convert("RGB").save(p); out.append(p)
    return out


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    print(*render(spec, sys.argv[2], *(sys.argv[3:5])), sep="\n")
