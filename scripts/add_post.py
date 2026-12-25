#!/usr/bin/env python3
"""Add a finished carousel to the queue as a DRAFT (never approved here).

python3 scripts/add_post.py --id 2026-11-27-icici-inox --title "..." --pillar CARDS \
    --series "Fine Print ka Hisaab" --style brand --slides path/to/pngs_or_jpgs \
    --caption path/to/caption.md [--suggested 2026-11-27T19:30] [--source carousel-kits/...]

- converts slides to JPEG 1080x1350 (Instagram API takes JPEG only)
- takes only the posting part of caption.md (stops at a line '---' or '## Notes'/'## Kit notes')
- also writes a line to feed/<date>.json so the panel's Activity tab shows it
"""
import argparse, glob, json, os, re
from datetime import datetime, timedelta, timezone
from PIL import Image

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def post_caption(text):
    m = re.search(r"^## Caption\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if m:
        text = m.group(1)
    text = re.split(r"^\s*---\s*$|^## (?:Notes|Kit notes)", text, flags=re.M)[0]
    return text.strip() + "\n"


def sources_from(text):
    """Every 'title: url' / '- url' line under a Sources heading, else every URL in the notes."""
    m = re.search(r"^#*\s*Sources?:?\s*$(.*)", text, re.S | re.M | re.I)
    block = m.group(1) if m else text
    out = []
    for line in block.splitlines():
        for url in re.findall(r"https?://[^\s)>;,]+", line):
            title = re.sub(r"https?://\S+", "", line).strip(" -*:;()") or url.split("/")[2]
            out.append({"title": title[:140], "url": url})
    return out


def why_from(text):
    x = re.search(r"Top content says[^\n]*", text)
    y = re.search(r"We add[^\n]*", text)
    if x and "We add" in x.group(0):
        return x.group(0)
    return " ".join(m.group(0) for m in (x, y) if m)


def feed(event):
    day = datetime.now(IST).strftime("%Y-%m-%d")
    p = os.path.join(ROOT, "feed", f"{day}.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rows = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
    rows.append(event)
    json.dump(rows, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    a = argparse.ArgumentParser()
    for k in ("id", "title", "pillar", "slides", "caption"):
        a.add_argument("--" + k, required=True)
    a.add_argument("--series", default="")
    a.add_argument("--style", default="brand", help="brand | tweetcard | other")
    a.add_argument("--suggested", default=None, help="IST, e.g. 2026-11-27T19:30")
    a.add_argument("--source", default="")
    a.add_argument("--task", default="manual", help="which scheduled task made it")
    a.add_argument("--hook-type", dest="hook_type", choices=["contradiction","loss","owed","deadline","myth","challenge"],
                   help="kis trigger wala hook hai (panel ka hook leaderboard)")
    a.add_argument("--review", help="JSON file: Claude ki rating {score, scores{hook,clarity,accuracy,useful,share,design}, better_hook, better[]}")
    a.add_argument("--category", required=True, choices=["CIBIL", "CARD", "LOAN", "BUDGET"],
                   help="panel tag + stats grouping")
    a.add_argument("--tags", default="", help="comma list, e.g. News,Quiz,Travel,Myth,Fine Print")
    a.add_argument("--why", default="", help="why we made it: 'Top content says X. We add Y.' (defaults to the X/Y lines in caption.md)")
    a.add_argument("--viral", required=True, help="why it can get saves/shares/comments, in plain Hinglish")
    a.add_argument("--shelf", default="evergreen", choices=["evergreen", "policy", "news"],
                   help="evergreen = kabhi bhi chalega; policy = rule/rate par tika; news = taaza khabar")
    a.add_argument("--expires", default=None, help="YYYY-MM-DD: is din ke baad post bekaar (news/policy ke liye zaroori)")
    a.add_argument("--checks", default=None, help="JSON file: pass/fail checklist {source_date, y_real, hook_rule, compliance, math} -> true/false")
    o = a.parse_args()
    if o.shelf != "evergreen" and not o.expires:
        raise SystemExit("--shelf news/policy ke saath --expires YYYY-MM-DD do")

    folder = os.path.join(ROOT, "posts", o.id)
    if os.path.exists(os.path.join(folder, "post.json")):
        raise SystemExit(f"{o.id} already exists; not overwriting (Kapil may have approved it)")
    os.makedirs(folder, exist_ok=True)
    src = o.slides if os.path.isfile(o.slides) else None
    files = [src] if src else sorted(f for f in glob.glob(os.path.join(o.slides, "*"))
                                     if f.lower().endswith((".png", ".jpg", ".jpeg")))
    slides = []
    for i, f in enumerate(files[:20], 1):
        im = Image.open(f).convert("RGB")
        if im.size != (1080, 1350):
            im = im.resize((1080, 1350), Image.LANCZOS)
        name = f"{i:02d}.jpg"; im.save(os.path.join(folder, name), "JPEG", quality=90, optimize=True)
        slides.append(name)
    full = open(o.caption, encoding="utf-8").read()
    cap = post_caption(full)
    open(os.path.join(folder, "caption.txt"), "w", encoding="utf-8").write(cap)
    sug = None
    if o.suggested:
        sug = datetime.fromisoformat(o.suggested).replace(tzinfo=IST).isoformat()
    post = {"id": o.id, "title": o.title, "pillar": o.pillar, "category": o.category, "hook_type": o.hook_type,
            "tags": [t.strip() for t in o.tags.split(",") if t.strip()],
            "why": o.why or why_from(full), "viral": o.viral, "sources": sources_from(full), "series": o.series, "style": o.style,
            "source": o.source, "created_at": datetime.now(IST).isoformat(timespec="minutes"),
            "slides": slides, "status": "draft", "suggested_at": sug, "scheduled_at": None,
            "shelf": o.shelf, "expires_at": o.expires,
            "order": 0, "ig_media_id": None, "permalink": None, "error": None,
            "history": [{"at": datetime.now(IST).isoformat(timespec="minutes"), "event": "draft", "by": o.task}]}
    if o.checks:
        post["checks"] = json.load(open(o.checks, encoding="utf-8"))
    if o.review:
        rv = json.load(open(o.review, encoding="utf-8"))
        rv.setdefault("reviewed_at", datetime.now(IST).isoformat(timespec="minutes"))
        post["review"] = {"claude": rv}
    json.dump(post, open(os.path.join(folder, "post.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    feed({"at": datetime.now(IST).isoformat(timespec="minutes"), "task": o.task, "kind": "post",
          "title": o.title, "post": o.id, "text": f"{len(slides)} slides draft mein"})
    print(folder, len(slides), "slides,", len(cap), "caption chars")


if __name__ == "__main__":
    main()
