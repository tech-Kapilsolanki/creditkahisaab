#!/usr/bin/env python3
"""Apply the suggestions Kapil ticked in the panel, automatically.

Kapil's decision (2 Dec 2026): GEMINI makes the edit (free key already in the repo), and CLAUDE cross-checks
afterwards inside his Claude subscription (chat or the daily task) - no paid Claude API.
Every auto-applied post gets review.claude.check_pending = true: the panel blocks Approve until Claude has
looked at the new slides, verified any new number/date against the source and run
`python3 scripts/changes.py verify <id> "<what was checked>"`.

Runs in GitHub Actions when a post.json changes (panel "Chune hue badlav karwao").
For every post with change_request.status == "pending" and a posts/<id>/spec.json:
  1. Claude edits spec.json (+ caption) with ONLY the ticked items + Kapil's note,
  2. engine/ re-renders the slides (same look + category),
  3. a fresh Claude rating is written, change_request -> done,
  4. if any number/date in the slides or caption changed -> review.fact_check_pending = true
     (panel blocks Approve until Claude checks the source in chat / the daily task).
Posts without spec.json (tweetcard photo posts) are left pending with a note: Claude does them in chat.
Provider: repo variable APPLY_WITH = "gemini" (default, secret GEMINI_API_KEY, variable GEMINI_MODEL) or
"claude" (secret ANTHROPIC_API_KEY, variable CLAUDE_MODEL).
"""
import glob, json, os, re, shutil, subprocess, sys, time, tempfile
from datetime import datetime, timedelta, timezone
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = timezone(timedelta(hours=5, minutes=30))
PROVIDER = (os.environ.get("APPLY_WITH") or "gemini").lower()
MODEL = (os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash") if PROVIDER == "gemini" else (os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5")
TYPES = {"cover", "tip", "stat", "cta", "rules", "template"}

def brand_context():
    try:
        return open(os.path.join(ROOT, "BRAND_CONTEXT.md"), encoding="utf-8").read().strip()
    except OSError:
        return ""


RULES = """You edit Instagram carousel specs for "Every Saving Counts" (@everysavingcounts), a Hinglish (Hindi in Roman
script + simple English) page on credit cards, gold deals, reward flights/hotels, CIBIL, RBI/tax rules, loans, FD ladders and budgeting for Indian middle-class & salaried families.
Never use the old name "Credit Ka Hisaab" or @creditkahisaab. Always preserve NET savings math (after annual fees/GST/caps) and responsible disclaimers.

Apply ONLY the changes Kapil ticked (and his note). Change nothing else: same slide order, same facts,
same numbers, same series tag, unless a ticked item explicitly asks for it.
Hard rules:
- Never invent a new fact, rate, date, rule or number. You may move, re-word, re-round or reuse numbers
  that already exist in the spec/caption, or compute a simple new one ONLY from numbers already there
  (and then show the arithmetic in that slide's "pro" or "note"). If an item needs information that is
  not in the spec, skip it and say why in "skipped".
- Illustrative numbers keep the word "Example". No stock/MF advice, no loan-app promotion, no
  "best card" recommendations, never mention Kapil's job or employer.
- Hinglish in Roman script, short words. Slide "body" max ~90 characters; titles max ~60; cover title
  max ~55; tip "pro" max ~200; "rules" = exactly 3 items, each <= 8 words.
- Allowed slide types and keys:
  cover {kicker,title,big,sub} · tip {n,title,body,visual?,pro?} · stat {title,rows:[[label,value],...],note?}
  rules {title,rules:[3 strings],note?,kicker?} · template {title,to?,message (use \\n for new lines),pro?}
  cta {title,body,hisaab}
  visual kinds: check {items:[[text,true|false],...]}, compare {items:[[label,value,true|false],[...]]},
  bar {label,value,max,ok,value_label?}
- "big" on the cover must be short (<= 10 characters) and use only plain characters (no emoji/arrows).
- Caption: keep it; update only lines affected by the changes; keep hashtags and the disclaimer line.
- If two ticked items conflict (e.g. two different cover hooks), follow Kapil's note; otherwise pick the
  one that fits the rules best and put the other in "skipped" with the reason.
- Items about fonts, colours, contrast or box sizes are engine/design changes, not spec changes: skip
  them with reason "design engine change: Claude chat mein karega".
- Today's date is given below. A date that is in the past is NOT a "future date"; if a ticked item
  claims otherwise, skip it and say so. Never remove a correct date or source.
- Also rate the NEW version honestly (0-10, strict, most 6.5-8.5) on hook, clarity, accuracy, useful,
  share, design, plus 2-3 short "better" ideas in Hinglish.

Reply ONLY with JSON:
{"spec": {...full spec...}, "caption": "full caption text", "suggested_at": "ISO datetime or empty",
 "done": ["what you changed, one short Hinglish line per ticked item"], "skipped": ["item - reason"],
 "review": {"score": n, "scores": {"hook": n, "clarity": n, "accuracy": n, "useful": n, "share": n, "design": n},
            "better_hook": "", "better": ["..."]}}"""


def full_rules():
    ctx = brand_context()
    return f"{RULES}\n\n--- BRAND_CONTEXT.md ---\n{ctx}" if ctx else RULES


def claude(key, user):
    body = {"model": MODEL, "max_tokens": 8000, "system": full_rules(),
            "messages": [{"role": "user", "content": user}]}
    for attempt in range(4):
        r = requests.post("https://api.anthropic.com/v1/messages", json=body, timeout=300,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                   "content-type": "application/json"})
        if r.status_code in (429, 500, 529) and attempt < 3:
            time.sleep(20 * (attempt + 1)); continue
        break
    if r.status_code >= 400:
        raise RuntimeError(f"Claude API {r.status_code}: {r.text[:300]}")
    txt = "".join(c.get("text", "") for c in r.json().get("content", []) if c.get("type") == "text").strip()
    txt = re.sub(r"^```(json)?|```$", "", txt).strip()
    return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])


def gemini(key, user):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {"system_instruction": {"parts": [{"text": full_rules()}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    for attempt in range(5):
        r = requests.post(url, json=body, timeout=300, headers={"x-goog-api-key": key, "content-type": "application/json"})
        if r.status_code in (429, 500, 503) and attempt < 4:
            time.sleep(int(r.headers.get("Retry-After") or 0) or 20 * (attempt + 1)); continue
        break
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini API {r.status_code}: {r.text[:300]}")
    txt = "".join(pt.get("text", "") for pt in r.json()["candidates"][0]["content"]["parts"]).strip()
    txt = re.sub(r"^```(json)?|```$", "", txt).strip()
    return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])


def ask(key, user):
    return gemini(key, user) if PROVIDER == "gemini" else claude(key, user)


def numbers(obj):
    s = json.dumps(obj, ensure_ascii=False) if not isinstance(obj, str) else obj
    return set(re.findall(r"\d[\d,]*(?:\.\d+)?", s))


def validate(spec):
    assert isinstance(spec.get("slides"), list) and 3 <= len(spec["slides"]) <= 10, "slides count"
    assert spec["slides"][0]["type"] == "cover" and spec["slides"][-1]["type"] == "cta", "cover/cta"
    for s in spec["slides"]:
        assert s.get("type") in TYPES, f"bad type {s.get('type')}"
        if s["type"] == "rules": assert len(s.get("rules", [])) == 3, "rules must be 3"


def render(spec, look, cat, out):
    eng = os.path.join(ROOT, "engine")
    tmp = tempfile.mkdtemp()
    sp = os.path.join(tmp, "spec.json"); json.dump(spec, open(sp, "w"), ensure_ascii=False)
    env = dict(os.environ, CKH_FONTS=os.path.join(eng, "fonts") + "/")
    subprocess.run([sys.executable, "looks.py", sp, out, look or "classic", cat], cwd=eng, env=env, check=True,
                   capture_output=True, text=True)
    return sorted(glob.glob(os.path.join(out, "slide_*.png")))


def apply_one(key, d, p):
    cr = p["change_request"]
    spec = json.load(open(os.path.join(d, "spec.json"), encoding="utf-8"))
    cap = open(os.path.join(d, "caption.txt"), encoding="utf-8").read()
    items = "\n".join(f"- ({i['from']}) {i['text']}" for i in cr.get("items", []))
    user = (f"Today (IST): {datetime.now(IST).date()}. Post: {p['title']} | category {p['category']} | look {p.get('look')}\n"
            f"Current suggested date: {p.get('suggested_at')}\n\nTICKED CHANGES:\n{items or '- (none)'}\n"
            f"KAPIL'S NOTE: {cr.get('note') or '-'}\n\nCURRENT spec.json:\n{json.dumps(spec, ensure_ascii=False)}\n\n"
            f"CURRENT caption:\n{cap}")
    out = ask(key, user)
    new = out["spec"]; validate(new)
    with tempfile.TemporaryDirectory() as tmp:
        pngs = render(new, p.get("look"), p["category"], tmp)
        from PIL import Image
        for old in p.get("slides", []):
            fp = os.path.join(d, old)
            if os.path.exists(fp): os.remove(fp)
        slides = []
        for i, png in enumerate(pngs, 1):
            name = f"{i:02d}.jpg"; Image.open(png).convert("RGB").save(os.path.join(d, name), quality=92); slides.append(name)
    json.dump(new, open(os.path.join(d, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if out.get("caption", "").strip():
        open(os.path.join(d, "caption.txt"), "w", encoding="utf-8").write(out["caption"].strip() + "\n")
    added = (numbers(new) | numbers(out.get("caption", ""))) - (numbers(spec) | numbers(cap))
    now = datetime.now(IST).isoformat(timespec="minutes")
    p["slides"] = slides
    if new["slides"][0].get("title"): p["title"] = new["slides"][0]["title"]
    if out.get("suggested_at"): p["suggested_at"] = out["suggested_at"]
    rv = out.get("review") or {}
    rv.update({"reviewed_at": now, "by": f"{PROVIDER} ({MODEL}, auto-apply)"})
    p.setdefault("review", {})
    if PROVIDER == "gemini":
        old = p["review"].get("claude") or {}
        p["review"]["gemini"] = rv           # gemini_review.py re-rates the new slides right after
        p["review"]["claude"] = {**{k: old.get(k) for k in ("score", "scores", "better_hook", "better") if k in old},
                                 "check_pending": True, "stale": True,
                                 "fact_check_pending": bool(added), "fact_check_numbers": sorted(added)[:20],
                                 "reviewed_at": old.get("reviewed_at"), "by": "Claude (purani rating, naye slides check baaki)"}
    else:
        rv["fact_check_pending"] = bool(added)
        if added: rv["fact_check_numbers"] = sorted(added)[:20]
        p["review"]["claude"] = rv
        p["review"].pop("gemini", None)
    cr.update({"status": "done", "done_at": now, "done_by": "auto",
               "done_note": "; ".join(out.get("done", []))[:600], "skipped_items": out.get("skipped", [])})
    p.setdefault("change_history", []).append(dict(cr))
    p.setdefault("history", []).append({"at": now, "event": "changes_applied", "by": "auto"})
    return added


def main():
    key = os.environ.get("GEMINI_API_KEY" if PROVIDER == "gemini" else "ANTHROPIC_API_KEY")
    if not key:
        print(f"{PROVIDER} API key not set: skipping"); return
    changed = []
    for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
        d = os.path.dirname(pj); p = json.load(open(pj, encoding="utf-8"))
        cr = p.get("change_request") or {}
        if cr.get("status") != "pending" or p.get("status") != "draft":
            continue
        if not os.path.exists(os.path.join(d, "spec.json")):
            if not cr.get("auto_note"):
                cr["auto_note"] = "Photo wali post hai: ye badlav Claude chat mein karega (bolo 'badlav kar do')."
                json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1); changed.append(p["id"])
            continue
        try:
            added = apply_one(key, d, p)
            print(p["id"], "done", "FACT CHECK:" if added else "", ",".join(sorted(added)))
        except Exception as e:
            cr.update({"status": "failed", "error": str(e)[:300]}); print("!", p["id"], e)
        json.dump(p, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=1); changed.append(p["id"])
    open(os.path.join(ROOT, ".applied_ids"), "w").write(" ".join(changed))


if __name__ == "__main__":
    main()
