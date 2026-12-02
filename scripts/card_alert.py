#!/usr/bin/env python3
"""Card-news alarm. Runs every 15 min in GitHub Actions, 24x7.

Reads the feeds in alerts/feeds.json, keeps items that name a bank/card AND a change word
(devaluation, fee, revised, effective ...), skips ones already seen, then:
  1. pushes each new item to Kapil's phone via ntfy.sh (secret NTFY_TOPIC; app "ntfy"),
  2. appends it to alerts/inbox.json, which the Claude radar reads and VALIDATES next run.
These alerts are leads, not facts: nothing is posted until the radar opens the bank's own notice.
"""
import json, os, re, sys, time, hashlib, html
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "alerts")
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (CreditKaHisaab card-alert; +https://github.com)"}
BANKS = r"\b(hdfc|axis|icici|sbi ?card|sbi|state bank|amex|american express|idfc|au bank|au small|indusind|kotak|hsbc|yes bank|rbl|federal|bob ?card|bank of baroda|pnb|punjab national|canara|union bank|bank of india|idbi|standard chartered|dbs|onecard|scapia|tata neu|swiggy|flipkart|amazon pay|airtel|jupiter|fi money|slice|uni card|kiwi|super\.money|cred|paytm|phonepe|google pay|gpay|bhim|bajaj finserv|bajaj finance|tata capital|muthoot|manappuram|atlas|magnus|infinia|regalia|diners|millennia|emeralde|sapphiro|rubyx|coral|ace|burgundy|olympus|horizon|reserve|zenith|mrcc|platinum travel|rupay|visa|mastercard|cibil|transunion|experian|crif|equifax|rbi|reserve bank|npci|sebi|irdai|finance ministry|nbfc)\b"

# Every category Kapil cares about. Item is kept if it names a bank/card/regulator (BANKS) AND matches any category,
# or matches a category marked standalone (topic is clear on its own, e.g. "repo rate").
# (label, regex, priority, standalone)
CATS = [
 ("Fraud / scam alert", r"(fraud|scam|phishing|fake|cyber|hacked|data (leak|breach)|unauthori[sz]ed|otp|card skimm|vishing|warns customers)", "high", False),
 ("Bank outage", r"(outage|down\b|not working|server issue|technical glitch|maintenance|downtime)", "default", False),
 ("RBI / regulator", r"(repo rate|monetary policy|mpc\b|rbi (bans?|fine|penalt|directs|norms|rules|action|imposes|cancels)|licen[cs]e cancel|digital lending|loan app|recovery agent|ombudsman|sebi|irdai|npci (rule|limit|guideline))", "high", True),
 ("CIBIL / credit score", r"(cibil|credit score|credit report|credit bureau|credit information|experian|crif|equifax|transunion)", "high", True),
 ("Devaluation", r"(devalu|nerf|gutted|downgrad|revis|revamp|reduc|discontinu|remov|scrap|withdraw|no more|cap(ped)?\b|capping|lower(ed)?|slash)", "high", False),
 ("Offer", r"(offer|b1g1|bogo|buy ?(1|one) ?get ?(1|one)|free ticket|cashback|discount|doubl|increas|enhanc|upgrad|voucher|bonus|waiv|lifetime free|\bltf\b|sale|instant discount|no.cost emi)", "default", False),
 ("Naye charges / fee", r"(new charge|charges|fee|hike|surcharge|markup|penalt|late payment|gst|processing fee|foreclosure|prepayment|bounce|min(imum)? balance|atm|annual fee|joining fee)", "high", False),
 ("Naya card / launch", r"(launch|introduc|unveil|new (credit |debit )?card|co.?brand|rolls out|unveils|debut)", "default", False),
 ("Rewards / lounge / milestone", r"(reward|points?\b|milestone|lounge|transfer (ratio|partner)|conversion|redemption|miles|accelerat|cashback rate|airport)", "default", False),
 ("Loan / EMI / interest", r"(home loan|personal loan|car loan|gold loan|education loan|loan rate|interest rate|emi\b|mclr|ebll?r|floating rate|fixed rate|top.?up loan|balance transfer|loan against)", "default", False),
 ("UPI / payments", r"(upi|rupay credit|credit line on upi|npci|imps|neft|rtgs|autopay|e.?mandate|wallet|tokeni[sz])", "default", False),
 ("Rule change / effective date", r"(effective|w\.?e\.?f|from \d|from (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|new rule|rules?\b|guideline|circular|mandate|deadline|last date|kyc|chang)", "high", False),
]
NOISE = r"(share price|stock|shares? (rise|fall|jump|slip|surge)|q[1-4] results?|net profit|nifty|sensex|target price|dividend|ipo|market cap|brokerage)"
MAX_AGE_H = 48
FIRST_RUN_PUSH_H = 6  # first run: push only what is <6h old, save the rest silently


def text(el, tag):
    for t in (tag, "{http://www.w3.org/2005/Atom}" + tag):
        x = el.find(t)
        if x is not None:
            return (x.text or x.get("href") or "").strip()
    return ""


def parse(xml):
    root = ET.fromstring(xml)
    items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    out = []
    for it in items:
        link = text(it, "link")
        if not link:
            l = it.find("{http://www.w3.org/2005/Atom}link")
            link = l.get("href") if l is not None else ""
        when = text(it, "pubDate") or text(it, "published") or text(it, "updated")
        try:
            dt = parsedate_to_datetime(when) if "," in when else datetime.fromisoformat(when.replace("Z", "+00:00"))
        except Exception:
            dt = None
        out.append({"title": html.unescape(text(it, "title")), "link": link, "at": dt})
    return out


def classify(title):
    """Return (label, priority) or None."""
    t = title.lower()
    if re.search(NOISE, t):
        return None
    has_bank = bool(re.search(BANKS, t))
    for name, rx, prio, standalone in CATS:
        if re.search(rx, t) and (standalone or has_bank):
            return name, prio
    return None


def relevant(title):
    return classify(title) is not None


def label(title):
    c = classify(title)
    return c[0] if c else "Card alert"


def key(item):
    norm = re.sub(r"\W+", " ", item["title"].lower()).strip()
    return hashlib.sha1(norm.encode()).hexdigest()[:16]


def push(topic, feed, item):
    when = item["at"].astimezone(IST).strftime("%d %b %H:%M") if item["at"] else "time?"
    body = f"{item['title']}\n{feed['name']} · {when} IST\nLead hai, fact nahi: radar bank notice se check karega."
    r = requests.post(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), timeout=20,
                      headers={"Title": label(item["title"]), "Tags": "rotating_light", "Click": item["link"] or "",
                               "Priority": "high" if (feed["kind"] == "community" or (classify(item["title"]) or ("", ""))[1] == "high") else "default"})
    r.raise_for_status()


def main(dry=False):
    feeds = json.load(open(os.path.join(A, "feeds.json"), encoding="utf-8"))["feeds"]
    seen_p, inbox_p = os.path.join(A, "seen.json"), os.path.join(A, "inbox.json")
    seen = json.load(open(seen_p)) if os.path.exists(seen_p) else {}
    inbox = json.load(open(inbox_p)) if os.path.exists(inbox_p) else []
    first_run = not seen
    topic = os.environ.get("NTFY_TOPIC", "")
    now = datetime.now(timezone.utc)
    new, errors = [], []
    for f in feeds:
        try:
            r = requests.get(f["url"], headers=UA, timeout=25)
            r.raise_for_status()
            items = parse(r.content)
        except Exception as e:
            errors.append(f"{f['name']}: {str(e)[:120]}")
            continue
        for it in items:
            if not it["title"] or not relevant(it["title"]):
                continue
            if it["at"] and now - it["at"] > timedelta(hours=MAX_AGE_H):
                continue
            k = key(it)
            if k in seen:
                continue
            seen[k] = now.isoformat(timespec="minutes")
            new.append((f, it))
    for f, it in new:
        inbox.append({"found_at": now.astimezone(IST).isoformat(timespec="minutes"), "source": f["name"],
                      "kind": f["kind"], "title": it["title"], "link": it["link"], "category": label(it["title"]),
                      "published": it["at"].astimezone(IST).isoformat(timespec="minutes") if it["at"] else None,
                      "status": "new"})
        # first run only fills memory (no flood of old items); later runs push
        fresh = it["at"] and now - it["at"] < timedelta(hours=FIRST_RUN_PUSH_H)
        if topic and (not first_run or fresh) and not dry:
            try:
                push(topic, f, it)
                time.sleep(1)
            except Exception as e:
                errors.append(f"push failed: {str(e)[:120]}")
    cutoff = (now - timedelta(days=30)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    inbox = inbox[-300:]
    json.dump(seen, open(seen_p, "w"), indent=0)
    json.dump(inbox, open(inbox_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(new)} new alert(s){' (first run: saved, not pushed)' if first_run else ''}")
    for f, it in new:
        print(" -", f["name"], "|", it["title"])
    for e in errors:
        print(" ! feed error:", e)


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
