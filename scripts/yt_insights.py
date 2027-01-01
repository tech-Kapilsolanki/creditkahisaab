#!/usr/bin/env python3
"""Public numbers of the YouTube channel -> stats/yt_auto.json for the panel.

Needs repo secret YT_API_KEY (free YouTube Data API key). Channel: repo variable YT_HANDLE.
Costs about 3 quota units a run (free limit: 10,000 a day). Watch time and retention are private
numbers that an API key cannot read: see them in YouTube Studio.
"""
import json, os, re
from datetime import datetime, timedelta, timezone
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))
API = "https://www.googleapis.com/youtube/v3"


def get(path, **p):
    r = requests.get(f"{API}/{path}", params=p, headers={"x-goog-api-key": os.environ["YT_API_KEY"]}, timeout=60)
    js = r.json()
    if "error" in js:
        raise SystemExit(f"YouTube API: {js['error'].get('message', 'error')}")
    return js


def seconds(iso):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    d, h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0, 0)
    return d * 86400 + h * 3600 + mi * 60 + s


def num(v):
    return int(v) if v is not None else None  # None = YouTube hides it (e.g. likes off)


def main():
    if not os.environ.get("YT_API_KEY"):
        print("::notice::YT_API_KEY nahi hai: YouTube ke numbers skip (SETUP.md, step 6)")
        return
    handle = os.environ.get("YT_HANDLE") or "everysavingcounts"
    items = get("channels", part="statistics,contentDetails", forHandle=handle).get("items") or []
    if not items:
        raise SystemExit(f"YouTube channel nahi mila: @{handle}")
    st = items[0]["statistics"]
    pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    videos = []
    if int(st.get("videoCount") or 0):
        ids = [i["contentDetails"]["videoId"] for i in get("playlistItems", part="contentDetails", playlistId=pl, maxResults=50).get("items", [])]
        for v in (get("videos", part="snippet,statistics,contentDetails", id=",".join(ids)).get("items", []) if ids else []):
            s, sec = v.get("statistics", {}), seconds(v["contentDetails"].get("duration"))
            videos.append({"id": v["id"], "title": v["snippet"]["title"], "timestamp": v["snippet"]["publishedAt"],
                           "permalink": f"https://www.youtube.com/watch?v={v['id']}", "seconds": sec,
                           "type": "SHORT" if sec <= 180 else "VIDEO",
                           "metrics": {"views": num(s.get("viewCount")), "likes": num(s.get("likeCount")), "comments": num(s.get("commentCount"))}})
    cut = datetime.now(timezone.utc) - timedelta(days=90)
    out = {"updated_at": datetime.now(IST).isoformat(timespec="minutes"), "handle": handle,
           "subs": num(st.get("subscriberCount")), "views": num(st.get("viewCount")),
           "uploads_90d": sum(datetime.fromisoformat(v["timestamp"].replace("Z", "+00:00")) > cut for v in videos),
           "videos": videos}
    os.makedirs(os.path.join(ROOT, "stats"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "stats", "yt_auto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(videos)} videos updated")


if __name__ == "__main__":
    main()
