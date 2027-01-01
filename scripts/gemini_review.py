#!/usr/bin/env python3
"""Gemini's rating (out of 10) + "aur behtar kaise" for every draft, written into post.json -> review.gemini.

Runs in GitHub Actions on every push to posts/** (and by hand). Needs repo secret GEMINI_API_KEY.
Model: repo variable GEMINI_MODEL (default below). Only drafts are reviewed; a draft is reviewed again
only if its slides or caption changed (hash). Gemini only rates and suggests: it never changes a post.
"""
import base64, glob, hashlib, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
import io
import requests
try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
CRIT = ["hook", "clarity", "accuracy", "useful", "share", "design"]


def brand_context():
    p = os.path.join(ROOT, "BRAND_CONTEXT.md")
    try:
        return open(p, encoding="utf-8").read().strip()
    except OSError:
        return ""


PROMPT = """You review Instagram carousel drafts for "Every Saving Counts" (@everysavingcounts), a Hinglish
(Hindi in Roman script + English) page that helps middle class Indian families save and manage money:
card discounts, gold deals, reward points for trips, bills, CIBIL, loans and budgeting.
Judge whether an ordinary family would relate to it and could really do it.
Follow the Brand Context below strictly: NET savings after annual fees/GST/caps, primary sources,
illustrative numbers labelled "Example", 100% auto-pay & educational disclaimer, no stock/MF advice,
no loan-app promotion, never overclaim, never use old handle @creditkahisaab.

Rate this draft strictly, like a demanding editor (most drafts should land 5-8; 9+ only if exceptional).
Score each criterion 0-10 (one decimal allowed):
- hook: does slide 1 stop the scroll in 2 seconds? money/person first, one trigger, <= 10 words
- clarity: can a non-finance person follow every slide quickly?
- accuracy: do claims look correct and properly qualified for the sources listed? flag anything risky
- useful: would people SAVE it (actionable steps, numbers, checklist)?
- share: would people SEND it to a friend/family?
- design: phone readability, text density, contrast, visual hierarchy across slides
Then an overall "score" (your judgement, not just the average).

Reply ONLY with JSON:
{"score": n, "scores": {"hook": n, "clarity": n, "accuracy": n, "useful": n, "share": n, "design": n},
 "better_hook": "one stronger cover line in the same Hinglish style, <= 10 words",
 "better": ["3 to 5 concrete changes, each one short sentence in simple Hinglish, most important first"],
 "risk": "ONLY if a claim is wrong, outdated, misleading or breaks a brand rule: one sentence. Tips and nice-to-have additions go in better, not here. Otherwise empty string"}"""


def full_prompt():
    ctx = brand_context()
    return f"{PROMPT}\n\n--- BRAND_CONTEXT.md ---\n{ctx}" if ctx else PROMPT


def fingerprint(d, p):
    h = hashlib.sha1()
    for s in p.get("slides", []):
        h.update(open(os.path.join(d, s), "rb").read())
    h.update(open(os.path.join(d, "caption.txt"), "rb").read())
    return h.hexdigest()[:16]


def ask(key, d, p):
    caption = open(os.path.join(d, "caption.txt"), encoding="utf-8").read()
    info = (f"Today's date: {datetime.now(IST).date()} (dates up to this are real, not typos)\nTitle: {p.get('title')}\nCategory: {p.get('category')}\nWhy we made it: {p.get('why', '')}\n"
            f"Sources: {json.dumps(p.get('sources', []), ensure_ascii=False)}\n\nCaption:\n{caption}")
    parts = [{"text": full_prompt()}, {"text": info}]
    for i, s in enumerate(p.get("slides", [])[:20], 1):
        parts.append({"text": f"Slide {i}:"})
        if Image:
            im = Image.open(os.path.join(d, s)).convert("RGB"); im.thumbnail((640, 800))
            b = io.BytesIO(); im.save(b, "JPEG", quality=80); raw = b.getvalue()  # small copy: faster, fewer tokens
        else:
            raw = open(os.path.join(d, s), "rb").read()
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(raw).decode()}})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}}
    for attempt in range(5):  # free tier: few requests/minute -> wait and retry on 429/5xx
        try:
            r = requests.post(URL, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json=body, timeout=180)
        except requests.exceptions.Timeout:
            if attempt < 2:
                print("  timeout, 30s ruk ke dobara"); time.sleep(30); continue
            raise
        if r is not None and r.status_code in (429, 500, 503) and attempt < 4:
            wait = min(60, int(r.headers.get("Retry-After") or 0) or 20 * (attempt + 1))
            print(f"  {r.status_code}, {wait}s ruk ke dobara")
            time.sleep(wait)
            continue
        break
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
    txt = "".join(pt.get("text", "") for pt in r.json()["candidates"][0]["content"]["parts"])
    txt = re.sub(r"^```(json)?|```$", "", txt.strip()).strip()
    out = json.loads(txt)
    clamp = lambda v: max(0.0, min(10.0, round(float(v), 1)))
    return {"score": clamp(out["score"]),
            "scores": {k: clamp(out.get("scores", {}).get(k, 0)) for k in CRIT},
            "better_hook": str(out.get("better_hook", ""))[:120],
            "better": [str(x)[:220] for x in out.get("better", [])][:5],
            "risk": str(out.get("risk", ""))[:300]}


def main():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("GEMINI_API_KEY not set: skipping (add it in repo Settings > Secrets > Actions)")
        return
    only = sys.argv[1:]  # optional post ids
    done = 0
    start = time.time()
    budget = int(os.environ.get("REVIEW_BUDGET_SEC", "720"))  # stop early so the job can still save
    rank = {"hot": 0, "warm": 1, "old": 2}
    def order(pj):
        try:
            q = json.load(open(pj, encoding="utf-8"))
            return (rank.get(q.get("priority"), 1), q.get("suggested_at") or "")
        except Exception:
            return (9, "")
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json")), key=order):
        d = os.path.dirname(pj)
        p = json.load(open(pj, encoding="utf-8"))
        if only and p["id"] not in only:
            continue
        if p.get("status") != "draft":
            continue
        if (p.get("change_request") or {}).get("status") == "pending":
            continue  # auto-apply job will change the slides first, then re-rate
        if time.time() - start > budget:
            print("time budget over: baaki drafts agli run mein")
            break
        fp = fingerprint(d, p)
        g = (p.get("review") or {}).get("gemini") or {}
        if g.get("fp") == fp:
            continue
        try:
            rv = ask(key, d, p)
        except Exception as e:
            print("!", p["id"], str(e)[:200], flush=True)
            continue
        rv.update({"model": MODEL, "fp": fp, "reviewed_at": datetime.now(IST).isoformat(timespec="minutes")})
        p.setdefault("review", {})["gemini"] = rv
        json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done += 1
        print(f"{p['id']}: Gemini {rv['score']}/10")
        time.sleep(8)  # stay under per-minute limits
    print(f"{done} draft(s) reviewed")


if __name__ == "__main__":
    main()
