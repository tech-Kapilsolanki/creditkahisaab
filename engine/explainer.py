#!/usr/bin/env python3
"""Hisaab Explainer Reel (Kapil approved 25 Dec 2026): 1080x1920, 30 fps, no audio. Kapil records his own
voiceover in Instagram's editor, reading the subtitle lines (voiceover.txt). Our own Hisaab Bold design.

python3 explainer.py reel.json outdir [preview]
  -> outdir/reel.mp4, outdir/cover.jpg (thumbnail, 1080x1920), outdir/voiceover.txt   (preview: outdir/preview.jpg only)

reel.json = {"tag": "CREDIT CARD · RBI · 1 JAN 2027", "category": "CARD", "scenes": [ ... ]}
Scene kinds (every scene: "dur" seconds, "chapter" tag (not on hook), "subs" = spoken lines, *word* = yellow):
  hook  : lines[3 short], hl [index of yellow line], was (struck value, optional), big [1-2 lines]
  facts : title, title2, source, rows [[label, value, ok_bool]], highlight (row index, optional)
  table : title, title2, head [left, right], rows [[label, int_for_countup_or_text, suffix]], notes [..]
  count : title, from, to, unit, compare [[label, value, ok_bool] x2]
  check : title, items [[text, ok_bool]] (max 4)
  cta   : receipt [3 lines], source
Keep text out of the right 12% below y=1100 (Instagram buttons) and leave y 1400-1560 for subtitles.
"""
import os, sys, subprocess, math, json
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ENG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + "/"
_SYS = {"RobotoFlex-Cond.ttf": "/usr/share/fonts/truetype/google-fonts/ofl/roboto/Roboto[wdth,wght].ttf"}
def _font(name):
    p = ENG + name
    if os.path.exists(p): return p
    if name in _SYS: return _SYS[name]
    return "/usr/share/fonts/truetype/google-fonts/" + name
NAVY, NAVY2, LINE = (10, 17, 40), (18, 30, 64), (52, 68, 112)
WHITE, MUTED, YEL, RED, GRN, INK = (244, 247, 255), (184, 196, 217), (255, 204, 41), (255, 92, 92), (52, 214, 138), (18, 18, 24)
ACC = (214, 51, 74)
M = 80
_fc = {}
def D(sz, wght=800, wdth=75):
    k = ("D", sz, wght, wdth)
    if k not in _fc:
        f = ImageFont.truetype(_font("RobotoFlex-Cond.ttf"), sz); f.set_variation_by_axes([wght, wdth]); _fc[k] = f
    return _fc[k]
def P(sz, w="Bold"):
    k = ("P", sz, w)
    if k not in _fc: _fc[k] = ImageFont.truetype(_font(f"Poppins-{w}.ttf"), sz)
    return _fc[k]

def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def wrap(d, s, f, maxw):
    out, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if d.textlength(t.replace("*", ""), font=f) <= maxw: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out

SPEC = {}; SCENES = []; ACC = (214, 51, 74)
CAT = {"CIBIL": (31, 157, 99), "CARD": (214, 51, 74), "LOAN": (47, 99, 216), "BUDGET": (201, 138, 0)}
def load(path):
    global SPEC, SCENES, ACC, BG
    SPEC = json.load(open(path, encoding="utf-8")); SCENES = SPEC["scenes"]; ACC = CAT.get(SPEC.get("category"), ACC); BG = None

def dur_of(i): return SCENES[i]["dur"]
def chrome(d, chapter, tg, si):
    # chapter tag
    f = D(40, 700, 90); w = d.textlength(chapter, font=f) + 40
    d.rounded_rectangle([M, 150, M + w, 210], 10, fill=YEL if si else ACC)
    d.text((M + 20, 180), chapter, font=f, fill=INK if si else WHITE, anchor="lm")
    d.text((W - M, 180), "@everysavingcounts", font=P(30, "Medium"), fill=MUTED, anchor="rm")
    # progress bar: one segment per scene
    n = len(SCENES); gap = 10; sw = (W - 2 * M - gap * (n - 1)) / n
    for i in range(n):
        x0 = M + i * (sw + gap)
        d.rounded_rectangle([x0, 240, x0 + sw, 250], 5, fill=LINE)
        start = sum(dur_of(k) for k in range(i)); dur = dur_of(i)
        frac = max(0, min(1, (tg - start) / dur))
        if frac > 0: d.rounded_rectangle([x0, 240, x0 + sw * frac, 250], 5, fill=YEL)

def subtitle(d, phrases, t, dur):
    words = [len(p.split()) for p in phrases]; tot = sum(words); acc = 0
    for p, wn in zip(phrases, words):
        a = acc / tot * dur; b = (acc + wn) / tot * dur; acc += wn
        if a <= t < b or (p is phrases[-1] and t >= b): break
    f = P(54); lines = wrap(d, p, f, W - 2 * M - 60)
    y = 1460 - (len(lines) - 1) * 36
    for ln in lines:
        parts = ln.split("*"); total = sum(d.textlength(x, font=f) for x in parts)
        x = (W - total) / 2
        for k, part in enumerate(parts):
            col = YEL if k % 2 else WHITE
            # outline for readability
            d.text((x, y), part, font=f, fill=col, stroke_width=3, stroke_fill=NAVY)
            x += d.textlength(part, font=f)
        y += 74

def arrow(d, x, y, w, col, th=10):
    d.line([(x, y), (x + w - 22, y)], fill=col, width=th)
    d.polygon([(x + w, y), (x + w - 30, y - 22), (x + w - 30, y + 22)], fill=col)

def slide_text(d, xy, text, f, col, t, start, dy=40):
    e = ease((t - start) / 0.45)
    if e <= 0: return
    x, y = xy
    c = tuple(int(NAVY[i] + (col[i] - NAVY[i]) * e) for i in range(3))
    d.text((x, y + (1 - e) * dy), text, font=f, fill=c)

def money(v): s = f"{int(v):,}"; return "₹" + s

def scene_hook(d, t, S):
    f = D(150); hl = S.get("hl", [1])
    for i, ln in enumerate(S["lines"][:3]):
        slide_text(d, (M, 330 + i * 150), ln.upper(), f, YEL if i in hl else WHITE, t, 0.1 + i * 0.25)
    y = 330 + len(S["lines"][:3]) * 150 + 40
    if S.get("was") and t > 1.4:
        fw = D(96, 700, 85); txt = S["was"]; ww = d.textlength(txt, font=fw)
        slide_text(d, (M, y), txt, fw, MUTED, t, 1.4, 20)
        e = ease((t - 2.0) / 0.4)
        if e > 0: d.line([(M - 6, y + 65), (M - 6 + (ww + 12) * e, y + 53)], fill=RED, width=12)
        if t > 2.3: arrow(d, M + ww + 30, y + 60, 90 * ease((t - 2.3) / 0.3) + 1, MUTED)
    if S.get("was"): y += 130
    big = S.get("big", [])
    for j, ln in enumerate(big[:2]):
        f2 = D(210 if j == 0 else 150)
        while d.textlength(ln.upper(), font=f2) > W - 2 * M and f2.size > 90: f2 = D(f2.size - 10)
        slide_text(d, (M - 6, y), ln.upper(), f2, YEL, t, 2.7 + j * 0.4, 60); y += f2.size * 0.95

def scene_facts(d, t, S):
    slide_text(d, (M, 330), S["title"].upper(), D(200), YEL, t, 0.1)
    if S.get("title2"): slide_text(d, (M, 560), S["title2"].upper(), D(110), WHITE, t, 0.35)
    # source card
    e = ease((t - 1.2) / 0.5)
    if e > 0:
        y0 = 760 + (1 - e) * 40
        d.rounded_rectangle([M, y0, W - M, y0 + 520], 18, fill=NAVY2, outline=LINE, width=3)
        d.text((M + 40, y0 + 40), S.get("source", "").upper(), font=D(34, 700, 90), fill=MUTED)
        rows = S["rows"][:3]; step = (S["dur"] - 3.5) / max(1, len(rows))
        for j, (a, b, ok) in enumerate(rows):
            ej = ease((t - 2.2 - j * step) / 0.4)
            if ej <= 0: continue
            yy = y0 + 130 + j * 125
            if j == S.get("highlight", -1) and t > 2.6 + (j + 0.6) * step:  # highlight the key line
                d.rounded_rectangle([M + 24, yy - 50, W - M - 24, yy + 50], 12, outline=YEL, width=5)
            col = GRN if ok else RED
            d.ellipse([M + 50, yy - 24, M + 98, yy + 24], fill=col)
            d.text((M + 125, yy), a, font=P(38, "Medium"), fill=WHITE, anchor="lm")
            d.text((W - M - 50, yy), b, font=D(52), fill=col, anchor="rm")

def scene_table(d, t, S):
    slide_text(d, (M, 330), S["title"].upper(), D(110), WHITE, t, 0.1)
    if S.get("title2"): slide_text(d, (M, 460), S["title2"].upper(), D(70, 700, 85), MUTED, t, 0.4)
    rows = S["rows"][:3]; head = S.get("head", ["", ""])
    y0 = 620
    if t > 0.8:
        d.rounded_rectangle([M, y0, W - M, y0 + 520], 18, fill=NAVY2, outline=LINE, width=3)
        d.text((M + 40, y0 + 45), head[0].upper(), font=D(34, 700, 90), fill=MUTED)
        d.text((W - M - 40, y0 + 45), head[1].upper(), font=D(34, 700, 90), fill=MUTED, anchor="ra")
    for j, row in enumerate(rows):
        loss, get = row[0], row[1]; star = row[2] if len(row) > 2 else ""
        st = 1.5 + j * 2.2; e = ease((t - st) / 0.4)
        if e <= 0: continue
        yy = y0 + 170 + j * 130
        if j: d.line([(M + 30, yy - 65), (W - M - 30, yy - 65)], fill=LINE, width=2)
        d.text((M + 40, yy), str(loss), font=P(46, "Medium"), fill=WHITE, anchor="lm")
        if isinstance(get, (int, float)):
            txt = money(get * ease((t - st - 0.3) / 0.8)) + star; col = YEL if get else RED
        else: txt = str(get) + star; col = YEL
        d.text((W - M - 40, yy), txt, font=D(84), fill=col, anchor="rm")
    for k, note in enumerate(S.get("notes", [])[:2]):
        slide_text(d, (M, 1180 + k * 50), note, P(34 if k == 0 else 30, "Medium" if k == 0 else "Regular"), MUTED, t, S["dur"] * 0.7 + k * 0.3, 10)

def scene_count(d, t, S):
    slide_text(d, (M, 330), S["title"].upper(), D(100), WHITE, t, 0.1)
    a0, a1 = S.get("from", 1), S["to"]
    n = round(a0 + (a1 - a0) * ease((t - 0.8) / 2.0)) if t > 0.8 else None
    if n is not None:
        txt = f"{n} {S.get('unit', '')}".strip(); fb = D(400)
        while d.textlength(txt, font=fb) > W - 2 * M and fb.size > 160: fb = D(fb.size - 20)
        d.text((M - 10, 450), txt, font=fb, fill=YEL)
    if t > 3.5:
        e = ease((t - 3.5) / 0.5); y0 = 960 + (1 - e) * 40
        d.rounded_rectangle([M, y0, W - M, y0 + 260], 18, fill=NAVY2, outline=LINE, width=3)
        half = (W - 2 * M) // 2
        for j, (lab, val, ok) in enumerate(S["compare"][:2]):
            col = GRN if ok else RED
            cx = M + half * j + half // 2
            d.text((cx, y0 + 70), lab, font=P(36, "Medium"), fill=MUTED, anchor="mm")
            d.text((cx, y0 + 170), val, font=D(96), fill=col, anchor="mm")
        d.line([(W // 2, y0 + 40), (W // 2, y0 + 220)], fill=LINE, width=3)

def scene_check(d, t, S):
    slide_text(d, (M, 330), S["title"].upper(), D(120), WHITE, t, 0.1)
    items = S["items"][:4]; step = (S["dur"] - 2.5) / max(1, len(items))
    for j, (txt, ok) in enumerate(items):
        st = 1.0 + j * step; e = ease((t - st) / 0.4)
        if e <= 0: continue
        y0 = 540 + j * 175 + (1 - e) * 30
        d.rounded_rectangle([M, y0, W - M, y0 + 145], 18, fill=NAVY2)
        d.rounded_rectangle([M, y0, M + 12, y0 + 145], 6, fill=GRN if ok else RED)
        cx, cy = M + 80, y0 + 72
        d.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=GRN if ok else RED)
        if ok: d.line([(cx - 15, cy + 1), (cx - 4, cy + 13), (cx + 17, cy - 12)], fill=WHITE, width=8, joint="curve")
        else:
            d.line([(cx - 12, cy - 12), (cx + 12, cy + 12)], fill=WHITE, width=8); d.line([(cx - 12, cy + 12), (cx + 12, cy - 12)], fill=WHITE, width=8)
        d.text((M + 140, cy), txt, font=P(42, "Medium"), fill=WHITE, anchor="lm")

def scene_cta(d, t, S):
    e = ease((t - 0.1) / 0.5)
    if e > 0:
        y0 = 330 + (1 - e) * 40; x0, x1 = M, W - M
        d.rectangle([x0, y0, x1, y0 + 470], fill=(250, 248, 240))
        zz = [(x0, y0 + 470)]
        for i in range(int((x1 - x0) / 36) + 1):
            zz += [(min(x1, x0 + i * 36 + 18), y0 + 490), (min(x1, x0 + i * 36 + 36), y0 + 470)]
        d.polygon(zz + [(x1, y0 + 470)], fill=(250, 248, 240))
        d.text((W // 2, y0 + 60), "AAJ KA HISAAB", font=D(64), fill=INK, anchor="mm")
        d.line([(x0 + 50, y0 + 110), (x1 - 50, y0 + 110)], fill=(190, 185, 170), width=4)
        y = y0 + 150
        for ln in S["receipt"][:3]:
            fr = P(54, "Bold" if ln.startswith("=") else "Medium")
            while d.textlength(ln, font=fr) > x1 - x0 - 120 and fr.size > 34: fr = P(fr.size - 2, "Bold" if ln.startswith("=") else "Medium")
            d.text((x0 + 60, y), ln, font=fr, fill=INK); y += 90
    slide_text(d, (M, 900), "HISAAB CLEAR?", D(150), YEL, t, 3.2)
    if t > 4.5:
        bw = (W - 2 * M - 40) / 3
        for j, (lab, col, fg) in enumerate([("SAVE KARO", WHITE, INK), ("SHARE KARO", YEL, INK), ("FOLLOW", ACC, WHITE)]):
            ej = ease((t - 4.5 - j * 0.25) / 0.3)
            if ej <= 0: continue
            x0 = M + j * (bw + 20)
            d.rounded_rectangle([x0, 1110, x0 + bw, 1200], 14, fill=col)
            d.text((x0 + bw / 2, 1155), lab, font=D(44, 700, 90), fill=fg, anchor="mm")
    d.text((M, 1250), "Sirf educational. " + S.get("source", ""), font=P(28, "Regular"), fill=MUTED)

KIND = {"hook": scene_hook, "facts": scene_facts, "table": scene_table, "count": scene_count, "check": scene_check, "cta": scene_cta}

BG = None
def background():
    global BG
    if BG is None:
        im = Image.new("RGB", (W, H), NAVY)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
        for r, a in [(760, 16), (560, 20), (360, 24)]: g.ellipse([W - r, -r, W + r, r], fill=ACC + (a,))
        BG = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    return BG

def frame(si, t):
    S = SCENES[si]; dur = S["dur"]
    im = background().copy(); d = ImageDraw.Draw(im)
    tg = sum(dur_of(k) for k in range(si)) + t
    chrome(d, S.get("chapter") or SPEC.get("tag", "EVERY SAVING COUNTS"), tg, si)
    KIND[S["kind"]](d, t, S)
    subtitle(d, S["subs"], t, dur)
    if si and t < 0.2:
        im = Image.blend(Image.new("RGB", (W, H), NAVY), im, t / 0.2)
    return im

def render(si, outdir="segs"):
    os.makedirs(outdir, exist_ok=True); dur = dur_of(si); n = int(dur * FPS)
    tmp = f"{outdir}/s{si:02d}.tmp.mp4"; fin = f"{outdir}/s{si:02d}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    for k in range(n): p.stdin.write(frame(si, k / FPS).tobytes())
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, fin)
    return fin

def build(spec_path, outdir, preview=False):
    load(spec_path); os.makedirs(outdir, exist_ok=True)
    if preview:
        thumbs = []
        for si, S in enumerate(SCENES):
            for t in (0.5, S["dur"] * 0.5, S["dur"] - 0.3): thumbs.append(frame(si, t).resize((216, 384)))
        cols = 9; rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGB", (cols * 222 + 6, rows * 390 + 6), (40, 40, 40))
        for i, th in enumerate(thumbs): sheet.paste(th, (6 + (i % cols) * 222, 6 + (i // cols) * 390))
        sheet.save(os.path.join(outdir, "preview.jpg"), quality=85); return
    seg = os.path.join(outdir, "_segs")
    for si in range(len(SCENES)): render(si, seg)
    with open(os.path.join(seg, "list.txt"), "w") as f:
        for si in range(len(SCENES)): f.write(f"file 's{si:02d}.mp4'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(seg, "list.txt"), "-c", "copy",
                    "-movflags", "+faststart", os.path.join(outdir, "reel.mp4")], check=True)
    # thumbnail = finished hook frame (no subtitle), 1080x1920
    S0 = SCENES[0]; im = background().copy(); d = ImageDraw.Draw(im)
    chrome(d, S0.get("chapter") or SPEC.get("tag", ""), 0, 0); KIND[S0["kind"]](d, S0["dur"], S0)
    im.save(os.path.join(outdir, "cover.jpg"), quality=92)
    open(os.path.join(outdir, "voiceover.txt"), "w", encoding="utf-8").write(
        "\n\n".join(" ".join(p.replace("*", "") for p in S["subs"]) for S in SCENES) + "\n")
    for f in os.listdir(seg): os.remove(os.path.join(seg, f))
    os.rmdir(seg)
    return sum(dur_of(i) for i in range(len(SCENES)))

if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2], len(sys.argv) > 3 and sys.argv[3] == "preview"))
