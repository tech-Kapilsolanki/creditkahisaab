#!/usr/bin/env python3
"""Build index.json: every post.json + recent feed + reels + stats in ONE file.
The panel reads this through raw.githubusercontent.com when it has no token (or the
GitHub API rate limit is hit), so a page load costs 1 request instead of 30+."""
import hashlib, json, os, glob, datetime

def blob_sha(b): return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()
def rj(p):
    try: return json.load(open(p))
    except Exception: return None

posts = []
for f in sorted(glob.glob("posts/*/post.json")):
    b = open(f, "rb").read()
    try: p = json.loads(b)
    except Exception: continue
    p["_sha"] = blob_sha(b); posts.append(p)

feed = []
for f in sorted(glob.glob("feed/*.json"), reverse=True)[:10]:
    feed += rj(f) or []

reels = []
for f in sorted(glob.glob("reels/*.json")):
    r = rj(f)
    if r: r["_file"] = os.path.basename(f); reels.append(r)

out = {"built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
       "posts": posts, "feed": feed, "reels": reels,
       "stats": rj("stats/media.json"), "account": rj("stats/account.json"), "youtube": rj("stats/youtube.json"),
       "yt_auto": rj("stats/yt_auto.json"), "advice": rj("stats/advice.json"),
       "warroom_insights": rj("stats/warroom_insights.json")}
new = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
old = open("index.json").read() if os.path.exists("index.json") else ""
strip = lambda s: s.split('"posts"', 1)[-1]
if strip(old) != strip(new):
    open("index.json", "w").write(new); print("index.json updated:", len(posts), "posts")
else:
    print("index.json unchanged")
