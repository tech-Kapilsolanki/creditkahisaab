#!/usr/bin/env python3
"""Render slides (01.jpg..0N.jpg) for War Room drafts that landed with spec.json + empty slides.

Runs automatically via .github/workflows/render-drafts.yml (or manually: python3 scripts/render_drafts.py).
Never touches approved/published posts or drafts that already have rendered slides unless needs_render is true.
"""
import glob, json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))


def render_spec(spec, look, cat, out_dir):
    eng = os.path.join(ROOT, "engine")
    with tempfile.TemporaryDirectory() as tmp:
        sp = os.path.join(tmp, "spec.json")
        json.dump(spec, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        env = dict(os.environ, CKH_FONTS=os.path.join(eng, "fonts") + "/")
        subprocess.run(
            [sys.executable, "looks.py", sp, out_dir, look or "bold", cat or "CARD"],
            cwd=eng,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
    return sorted(glob.glob(os.path.join(out_dir, "slide_*.png")))


def main():
    rendered = []
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
        folder = os.path.dirname(pj)
        p = json.load(open(pj, encoding="utf-8"))
        if p.get("status") != "draft":
            continue
        spec_path = os.path.join(folder, "spec.json")
        if not os.path.exists(spec_path):
            continue
        if not p.get("needs_render") and p.get("slides"):
            continue
        spec = json.load(open(spec_path, encoding="utf-8"))
        with tempfile.TemporaryDirectory() as out_dir:
            pngs = render_spec(spec, p.get("look") or "bold", p.get("category") or "CARD", out_dir)
            slides = []
            for i, png in enumerate(pngs, 1):
                name = f"{i:02d}.jpg"
                im = Image.open(png).convert("RGB")
                if im.size != (1080, 1350):
                    im = im.resize((1080, 1350), Image.LANCZOS)
                im.save(os.path.join(folder, name), "JPEG", quality=92, optimize=True)
                slides.append(name)
        now = datetime.now(IST).isoformat(timespec="minutes")
        p["slides"] = slides
        p["needs_render"] = False
        p.setdefault("history", []).append({"at": now, "event": "slides_rendered", "by": "render-drafts"})
        json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rendered.append(p["id"])
        print(f"{p['id']}: rendered {len(slides)} slides")
    print(f"{len(rendered)} draft(s) rendered")


if __name__ == "__main__":
    main()
