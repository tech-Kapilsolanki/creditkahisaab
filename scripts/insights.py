#!/usr/bin/env python3
"""Pull views / likes / comments / saves / shares for the account's recent posts
(including posts made by hand in the app) and write stats/media.json for the panel.

Category: from posts/<id>/post.json when the post went out through the studio,
otherwise guessed from the caption (CIBIL / CARD / LOAN / BUDGET / OTHER).
Needs permission instagram_business_manage_insights on the token.
Meta note: numbers can lag up to 48 h; carousel slides have no separate numbers.
"""
import glob, hashlib, json, os, re
from datetime import datetime, timedelta, timezone
import requests

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = f"https://{os.environ.get('IG_API_HOST', 'graph.instagram.com')}/{os.environ.get('IG_API_VERSION', 'v27.0')}"
WANT = ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions"]
KEYWORDS = [("CIBIL", r"cibil|credit score|credit report|bureau|dispute"),
            ("LOAN", r"\bloan|\bemi\b|repo|home loan|prepay|tenure"),
            ("CARD", r"credit card|\bcard\b|forex|reward|lounge|mitc"),
            ("BUDGET", r"budget|saving|kharch|sinking|salary|trip")]


def get(path, **p):
    p["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.get(f"{API}/{path}", params=p, timeout=60)
    js = r.json()
    if "error" in js:
        raise RuntimeError(js["error"].get("message", "error"))
    return js


def fp(caption):
    return hashlib.sha1((caption or "").strip().split("\n")[0].encode()).hexdigest()[:12]


def guess(caption):
    c = (caption or "").lower()
    for cat, rx in KEYWORDS:
        if re.search(rx, c):
            return cat
    return "OTHER"


def metrics(mid):
    want = list(WANT)
    while want:   # drop any metric Meta refuses for this media and try again
        try:
            data = get(f"{mid}/insights", metric=",".join(want)).get("data", [])
            return {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value")) for d in data}
        except RuntimeError as e:
            bad = next((m for m in want if m in str(e)), None)
            if not bad:
                return {"error": str(e)[:200]}
            want.remove(bad)
    return {}


def sc(url):
    """Instagram shortcode from a /p/ or /reel/ link."""
    m = re.search(r"instagram\.com/(?:p|reels?)/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else ""


def main():
    if not (os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN")):
        print("::notice::IG_USER_ID / IG_ACCESS_TOKEN nahi hai: Instagram ke numbers skip (SETUP.md, step 3-4)")
        return
    uid = os.environ["IG_USER_ID"]
    ours = {}
    for pj in glob.glob(os.path.join(ROOT, "posts", "*", "post.json")):
        p = json.load(open(pj, encoding="utf-8"))
        cap = open(os.path.join(os.path.dirname(pj), "caption.txt"), encoding="utf-8").read()
        info = {"post_id": p["id"], "category": p.get("category"), "style": p.get("style"), "tags": p.get("tags", [])}
        if p.get("ig_media_id"): ours[p["ig_media_id"]] = info
        if p.get("permalink"): ours["pl:" + sc(p["permalink"])] = info  # manually posted (panel "khud post kiya")
        ours["fp:" + fp(cap)] = info
    media = get(f"{uid}/media", fields="id,caption,media_type,timestamp,permalink,like_count,comments_count", limit=50).get("data", [])
    out = []
    for m in media:
        info = ours.get(m["id"]) or ours.get("pl:" + sc(m.get("permalink"))) or ours.get("fp:" + fp(m.get("caption"))) or {}
        mt = metrics(m["id"])
        mt.setdefault("likes", m.get("like_count")); mt.setdefault("comments", m.get("comments_count"))
        out.append({"id": m["id"], "permalink": m.get("permalink"), "timestamp": m.get("timestamp"),
                    "type": m.get("media_type"), "title": (m.get("caption") or "").strip().split("\n")[0][:90], "caption": (m.get("caption") or "")[:600],
                    "category": info.get("category") or guess(m.get("caption")), "category_guessed": not info.get("category"),
                    "style": info.get("style") or ("reel" if m.get("media_type") == "VIDEO" else "unknown"),
                    "post_id": info.get("post_id"), "metrics": mt})
    os.makedirs(os.path.join(ROOT, "stats"), exist_ok=True)
    json.dump({"updated_at": datetime.now(IST).isoformat(timespec="minutes"), "media": out},
              open(os.path.join(ROOT, "stats", "media.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    account_history(uid)
    print(f"{len(out)} posts updated")


def account_history(uid):
    """One row per day in stats/account.json, for the Growth tab."""
    path = os.path.join(ROOT, "stats", "account.json")
    try:
        acc = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        acc = {"history": []}
    try:
        me = get(uid, fields="followers_count,media_count")
    except RuntimeError as e:
        print("account numbers skipped:", e)
        return
    day = datetime.now(IST).date().isoformat()
    row = {"date": day, "followers": me.get("followers_count"), "media": me.get("media_count")}
    acc["history"] = [h for h in acc.get("history", []) if h.get("date") != day] + [row]
    acc["history"] = acc["history"][-400:]
    json.dump(acc, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
