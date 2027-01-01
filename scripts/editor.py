#!/usr/bin/env python3
"""Editor agent, free part. Runs nightly in GitHub Actions (and on demand).

1. Draft with expires_at in the past  -> removed (git keeps history; Kapil can restore).
2. Draft whose suggested date has passed (not expired) -> moved to the next free day at 19:30.
3. Writes stats/queue.json: how many drafts wait for Kapil. The carousel task reads it and
   makes no new evergreen draft while 5 or more are waiting (WIP cap; BIG news is exempt).
4. Compliance lint: flags drafts whose caption puts a bank next to words like scam/fraud/loot
   or names a mutual fund / Nifty; the flag shows in post.json["lint"] for Claude/Kapil.
Never approves or publishes anything.
"""
import json, os, glob, re, shutil, sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))
WIP_CAP = 5
BANK = r"(hdfc|axis|icici|sbi|kotak|idfc|indusind|yes bank|rbl|amex|hsbc|au bank|federal|pnb|canara|bajaj|tata capital|onecard|scapia)"
BAD = r"\b(scam|fraud|dhokha|dhokhebaaz|loot|lootera|chor|cheat)\w*"
SEBI = r"(mutual fund|\bsip\b.*(fund|nifty)|nifty ?50|index fund|smallcap|midcap|stock (lo|kharido))"


def lint(text):
    t = text.lower()
    out = []
    for line in re.split(r"[\n.!?]", t):
        if re.search(BANK, line) and re.search(BAD, line) and "fraud se bach" not in line and "card fraud" not in line:
            out.append("bank ke naam ke saath scam/fraud/loot jaisa shabd: " + line.strip()[:90])
    if re.search(SEBI, t):
        out.append("fund/Nifty ka naam: SEBI grey zone, sirf 'Example: X% return' likho")
    if "creditkahisaab" in t or "credit ka hisaab" in t:
        out.append("page ka purana naam (creditkahisaab) likha hai")
    return out


def main(dry=False):
    now = datetime.now(IST)
    today = now.date()
    posts = []
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
        p = json.load(open(pj, encoding="utf-8"))
        posts.append((pj, p))
    taken = set()
    for _, p in posts:
        at = p.get("scheduled_at") or (p.get("suggested_at") if p.get("status") in ("draft", "approved") else None)
        if at:
            taken.add(datetime.fromisoformat(at).astimezone(IST).date())
    removed, moved, flagged, waiting = [], [], [], []
    for pj, p in posts:
        if p.get("status") != "draft":
            continue
        exp = p.get("expires_at")
        if exp and datetime.fromisoformat(exp).date() < today:
            removed.append(p["id"])
            if not dry:
                shutil.rmtree(os.path.dirname(pj))
            continue
        changed = False
        sug = p.get("suggested_at")
        if sug and datetime.fromisoformat(sug).astimezone(IST) < now:
            d = today + timedelta(days=1)
            limit = datetime.fromisoformat(exp).date() if exp else None
            while d in taken:
                d += timedelta(days=1)
            if limit and d > limit:  # no free day before it expires: double up on the earliest day
                d = today + timedelta(days=1)
            taken.add(d)
            new = datetime(d.year, d.month, d.day, 19, 30, tzinfo=IST).isoformat()
            p.setdefault("history", []).append({"at": now.isoformat(timespec="minutes"), "event": "rescheduled",
                                                "by": "editor", "from": sug, "to": new})
            p["suggested_at"] = new
            moved.append(f"{p['id']} -> {d}")
            changed = True
        cap_p = os.path.join(os.path.dirname(pj), "caption.txt")
        cap = open(cap_p, encoding="utf-8").read() if os.path.exists(cap_p) else ""
        lt = lint(p.get("title", "") + "\n" + cap)
        if lt != p.get("lint", []):
            p["lint"] = lt
            changed = True
        if lt:
            flagged.append(p["id"])
        if changed and not dry:
            json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        waiting.append({"id": p["id"], "title": p.get("title"), "suggested_at": p.get("suggested_at"),
                        "shelf": p.get("shelf", "evergreen"), "expires_at": exp})
    os.makedirs(os.path.join(ROOT, "stats"), exist_ok=True)
    q = {"updated": now.isoformat(timespec="minutes"), "waiting": len(waiting), "wip_cap": WIP_CAP,
         "make_new_evergreen": len(waiting) < WIP_CAP, "drafts": sorted(waiting, key=lambda x: x["suggested_at"] or "")}
    if not dry:
        json.dump(q, open(os.path.join(ROOT, "stats", "queue.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"waiting {len(waiting)} (cap {WIP_CAP}) | removed {len(removed)} | moved {len(moved)} | lint {len(flagged)}")
    for x in removed: print(" - removed (expired):", x)
    for x in moved: print(" - moved:", x)
    for x in flagged: print(" - lint:", x)


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
