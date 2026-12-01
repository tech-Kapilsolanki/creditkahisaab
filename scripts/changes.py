#!/usr/bin/env python3
"""Badlav requests from the panel.

  python3 scripts/changes.py            -> list pending requests (what Claude must apply)
  python3 scripts/changes.py learn      -> what Kapil usually accepts / skips (Claude + Gemini)
  python3 scripts/changes.py done <post-id> "<one line: kya badla>"   -> mark a request done
  python3 scripts/changes.py verify <post-id> "<source + what was checked>" -> clear "Fact check baaki"

Flow: Kapil ticks suggestions in the panel -> post.json change_request {status: pending, items, skipped, note}.
Claude re-renders the slides/caption with ONLY those changes (facts re-checked), commits them,
updates review.claude, then runs `done`. Gemini re-rates by itself because the slides changed.
"""
import glob, json, os, sys
from collections import Counter
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))


def posts():
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
        yield pj, json.load(open(pj, encoding="utf-8"))


def pending():
    n = 0
    for _, p in posts():
        cr = p.get("change_request") or {}
        if cr.get("status") != "pending":
            continue
        n += 1
        print(f"\n## {p['id']}  ({p['title']})  requested {cr.get('requested_at')}")
        for i in cr.get("items", []):
            print(f"  [x] ({i['from']}) {i['text']}")
        if cr.get("note"):
            print(f"  [note] {cr['note']}")
    print(f"\n{n} pending request(s)")


def learn():
    acc, skip = Counter(), Counter()
    picked, dropped = [], []
    for _, p in posts():
        for cr in [p.get("change_request")] + (p.get("change_history") or []):
            if not cr or cr.get("status") not in ("pending", "done"):
                continue
            for i in cr.get("items", []):
                acc[i["from"]] += 1; picked.append(i["text"])
            for i in cr.get("skipped", []):
                skip[i["from"]] += 1; dropped.append(i["text"])
    for who in sorted(set(acc) | set(skip)):
        t = acc[who] + skip[who]
        print(f"{who}: {acc[who]}/{t} suggestions accepted ({acc[who] / t * 100:.0f}%)")
    print("\nAccepted (do more of this kind):"); [print(" +", x) for x in picked[-20:]]
    print("\nSkipped (suggest less of this kind):"); [print(" -", x) for x in dropped[-20:]]


def done(pid, note):
    for pj, p in posts():
        if p["id"] != pid:
            continue
        cr = p.get("change_request") or {}
        cr.update({"status": "done", "done_at": datetime.now(IST).isoformat(timespec="minutes"), "done_note": note})
        p.setdefault("change_history", []).append(dict(cr))
        p["change_request"] = cr
        p.setdefault("history", []).append({"at": cr["done_at"], "event": "changes_applied", "by": "claude"})
        json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("marked done:", pid); return
    sys.exit(f"post not found: {pid}")


def verify(pid, note):
    for pj, p in posts():
        if p["id"] != pid:
            continue
        rc = p.setdefault("review", {}).setdefault("claude", {})
        rc.update({"check_pending": False, "stale": False, "fact_check_pending": False, "fact_checked_at": datetime.now(IST).isoformat(timespec="minutes"),
                   "fact_check_note": note})
        p.setdefault("history", []).append({"at": rc["fact_checked_at"], "event": "fact_checked", "by": "claude"})
        json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("fact check cleared:", pid); return
    sys.exit(f"post not found: {pid}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: pending()
    elif a[0] == "learn": learn()
    elif a[0] == "done" and len(a) >= 3: done(a[1], " ".join(a[2:]))
    elif a[0] == "verify" and len(a) >= 3: verify(a[1], " ".join(a[2:]))
    else: sys.exit(__doc__)
