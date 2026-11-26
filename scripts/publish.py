#!/usr/bin/env python3
"""Credit Ka Hisaab publisher.

Runs inside GitHub Actions. Publishes every post whose posts/<id>/post.json has
status "approved" and scheduled_at <= now, using the official Instagram API
(content publishing). Only posts Kapil approved in the panel are ever touched.

Env:
  IG_USER_ID        Instagram professional account id (secret)
  IG_ACCESS_TOKEN   long-lived token with instagram_business_content_publish (secret)
  IG_API_HOST       graph.instagram.com (Instagram Login, default) or graph.facebook.com
  IG_API_VERSION    default v27.0
  RAW_BASE          public base URL of the repo files, default
                    https://raw.githubusercontent.com/$GITHUB_REPOSITORY/$GITHUB_REF_NAME
  DRY_RUN=1         print what would happen, call nothing
  MAX_LATE_HOURS    approved post older than this is marked "missed", not posted (default 6)
"""
import glob, json, os, sys, time, hashlib
from datetime import datetime, timedelta, timezone
import requests

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = os.environ.get("IG_API_HOST", "graph.instagram.com")
VER = os.environ.get("IG_API_VERSION", "v27.0")
API = f"https://{HOST}/{VER}"
DRY = os.environ.get("DRY_RUN") == "1"
MAX_LATE = float(os.environ.get("MAX_LATE_HOURS", "6"))
RAW = os.environ.get("RAW_BASE") or (
    f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'OWNER/REPO')}/"
    f"{os.environ.get('GITHUB_REF_NAME', 'main')}")


def now():
    return datetime.now(IST)


def log(*a):
    print(f"[{now():%Y-%m-%d %H:%M} IST]", *a, flush=True)


def call(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.request(method, f"{API}/{path}", data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    js = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in js:
        err = js.get("error", {})
        raise RuntimeError(f"{method} {path}: {err.get('message', r.text)[:300]} "
                           f"(code {err.get('code')}, sub {err.get('error_subcode')})")
    return js


def wait_ready(container, tries=30):
    for _ in range(tries):
        st = call("GET", container, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container} status {st}")
        time.sleep(5)
    raise RuntimeError(f"container {container} not ready after {tries * 5}s")


def fingerprint(caption):
    return hashlib.sha1(caption.strip().split("\n")[0].encode()).hexdigest()[:12]


def already_live(uid, caption):
    """Guard against double posting: same first caption line in the last 10 posts."""
    fp = fingerprint(caption)
    for m in call("GET", f"{uid}/media", fields="caption,permalink", limit=10).get("data", []):
        if m.get("caption") and fingerprint(m["caption"]) == fp:
            return m
    return None


def publish(post, folder):
    uid = os.environ["IG_USER_ID"]
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    urls = [f"{RAW}/posts/{post['id']}/{s}" for s in post["slides"]]
    if DRY:
        log("DRY RUN would publish", post["id"], len(urls), "slides, caption", len(caption), "chars")
        return {"id": "dry-run", "permalink": None}
    live = already_live(uid, caption)
    if live:
        log("already on Instagram, not posting again:", post["id"])
        return {"id": live["id"], "permalink": live.get("permalink")}
    if len(urls) == 1:
        c = call("POST", f"{uid}/media", image_url=urls[0], caption=caption)["id"]
    else:
        kids = []
        for u in urls:
            kid = call("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"]
            wait_ready(kid); kids.append(kid)
        c = call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids),
                 caption=caption)["id"]
    wait_ready(c)
    mid = call("POST", f"{uid}/media_publish", creation_id=c)["id"]
    link = call("GET", mid, fields="permalink").get("permalink")
    return {"id": mid, "permalink": link}


def check(post, folder):
    """Basic checks before anything goes out."""
    problems = []
    cap = os.path.join(folder, "caption.txt")
    text = open(cap, encoding="utf-8").read() if os.path.exists(cap) else ""
    if not text.strip(): problems.append("caption.txt missing/empty")
    if len(text) > 2200: problems.append(f"caption {len(text)} chars (>2200)")
    if text.count("#") > 30: problems.append("more than 30 hashtags")
    if not 1 <= len(post.get("slides", [])) <= 20: problems.append("needs 1-20 slides")
    for s in post.get("slides", []):
        if not s.lower().endswith((".jpg", ".jpeg")): problems.append(f"{s} is not JPEG")
        if not os.path.exists(os.path.join(folder, s)): problems.append(f"{s} missing")
    return problems


def main():
    due, changed, failed = [], False, False
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
        post = json.load(open(pj, encoding="utf-8"))
        if post.get("status") != "approved" or not post.get("scheduled_at"):
            continue
        at = datetime.fromisoformat(post["scheduled_at"])
        if at <= now():
            due.append((at, post.get("order", 0), pj, post))
    due.sort(key=lambda x: (x[0], x[1]))
    log(f"{len(due)} approved post(s) due")
    for at, _, pj, post in due:
        folder = os.path.dirname(pj)
        hist = post.setdefault("history", [])
        if now() - at > timedelta(hours=MAX_LATE):
            post["status"], post["error"] = "missed", f"more than {MAX_LATE:g}h late; re-approve with a new time"
            hist.append({"at": now().isoformat(), "event": "missed"}); changed = True
        else:
            probs = check(post, folder)
            try:
                if probs: raise RuntimeError("; ".join(probs))
                res = publish(post, folder)
                if not DRY:
                    post.update(status="published", ig_media_id=res["id"], permalink=res["permalink"],
                                published_at=now().isoformat(), error=None)
                    hist.append({"at": now().isoformat(), "event": "published", "permalink": res["permalink"]})
                log("published", post["id"], res.get("permalink"))
            except Exception as e:  # noqa: BLE001
                failed = True
                post["status"], post["error"] = "failed", str(e)[:500]
                hist.append({"at": now().isoformat(), "event": "failed", "error": str(e)[:300]})
                log("FAILED", post["id"], e)
            changed = changed or not DRY
        if not DRY:
            with open(pj, "w", encoding="utf-8") as f:
                json.dump(post, f, ensure_ascii=False, indent=1)
    print(f"changed={int(changed)}")
    if failed:
        sys.exit(1)   # red run = GitHub emails you


if __name__ == "__main__":
    main()
