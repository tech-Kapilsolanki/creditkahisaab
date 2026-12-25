#!/usr/bin/env python3
"""Attach a Hisaab Explainer Reel to a draft post (Kapil, 25 Dec 2026).

python3 scripts/add_reel.py <post_id> <reel.json>
Renders engine/explainer.py into posts/<id>/: reel.mp4 (1080x1920, no audio), cover.jpg (thumbnail),
voiceover.txt (Kapil reads this in Instagram's Voiceover), reel.json (the spec), and sets post.json["reel"].
The panel then shows the video, the thumbnail, the voiceover script and download buttons.
"""
import json, os, sys, shutil
from datetime import datetime, timezone, timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import explainer
IST = timezone(timedelta(hours=5, minutes=30))

def main(pid, spec):
    folder = os.path.join(ROOT, "posts", pid); pj = os.path.join(folder, "post.json")
    if not os.path.exists(pj): raise SystemExit(f"{pid}: post nahi mila")
    p = json.load(open(pj, encoding="utf-8"))
    if p.get("status") not in ("draft", None): raise SystemExit(f"{pid}: status {p.get('status')}, sirf draft badalte hain")
    secs = explainer.build(spec, folder)
    if os.path.abspath(spec) != os.path.join(folder, "reel.json"): shutil.copy(spec, os.path.join(folder, "reel.json"))
    now = datetime.now(IST).isoformat(timespec="minutes")
    p["reel"] = {"video": "reel.mp4", "cover": "cover.jpg", "voiceover": "voiceover.txt", "seconds": secs, "made_at": now}
    p.setdefault("history", []).append({"at": now, "event": "reel", "by": "claude", "note": f"explainer reel {secs}s"})
    json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(folder, secs, "s")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
