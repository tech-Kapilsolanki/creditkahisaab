# Hisaab Studio: @everysavingcounts ka control room

Ek jagah se sab kuch: scheduled tasks ke banaye posts dekhna, din/time chunna, approve karna, aur tay time pe Instagram pe apne aap post hona.

```
Scheduled tasks (Claude)  ->  posts/<id>/  (status: draft)
        Aap, panel mein    ->  din + time chuno, "Haan" dabao  (status: approved)
GitHub Action (har 15 min) ->  Meta ka official Instagram API  ->  post live  (status: published)
```

- **Post karne ka faisla sirf aapka.** Draft kabhi post nahi hota. Sirf "approved" + time aa gaya = post.
- Har post ki file: `posts/<id>/post.json` (status, time), `caption.txt`, `01.jpg ... 0N.jpg` (1080x1350 JPEG).
- `feed/<date>.json`: scheduled tasks ne kya kiya (panel ka "Scheduled tasks ka kaam" tab).
- Har post mein: category (CIBIL / Credit Card / Loan / Budgeting), tags, "kyun banaya", "kyun chal sakta hai" aur sources.
- `stats/media.json`: har post ke views/likes/comments/saves/shares (panel ka "Kya chal raha hai" tab), din mein 2 baar update.

## Status

| Status | Matlab |
|---|---|
| draft | Bana hai, aapki "haan" ka intezaar |
| approved | Aapne time ke saath approve kiya; us time pe post hoga |
| published | Live; panel mein Instagram link |
| failed | API ne mana kiya; panel ke "Dikkat" tab mein reason |
| missed | Time se 6 ghante se zyada late ho gaya (jaise GitHub ruka); naye time ke saath dobara approve karo |
| skipped | Aapne mana kar diya |

## Safety

- `concurrency` lock: ek waqt mein ek hi publisher.
- Post karne se pehle check: last 10 Instagram posts mein wahi caption ki pehli line hai toh dobara nahi.
- Fail hone pe Action laal hota hai, aur GitHub aapko email karta hai.

## Files

- `docs/index.html`: panel (GitHub Pages)
- `scripts/publish.py`: publisher
- `scripts/add_post.py`: naya draft jodne ke liye (scheduled tasks yahi chalayenge)
- `.github/workflows/publish.yml`: har 15 min publisher
- `scripts/insights.py` + `.github/workflows/insights.yml`: stats din mein 2 baar
- `.github/workflows/refresh-token.yml`: har mahine Instagram token renew

Setup: `SETUP.md`.

## Naye tabs (26 Nov)
- **Growth & kamaai**: followers ka graph (stats/account.json, insights Action roz bharta hai), sends per reach, Instagram milestones 1k/5k/10k, YouTube YPP progress. YouTube ke numbers panel mein khud bharo → stats/youtube.json.
- **Reels**: reels/<id>.json scripts. Status: Script ready → Record kiya → Edit ho gaya → Post ho gaya. Weekly target 4.
- **Hook leaderboard** (Kya chal raha hai tab mein): post.json ka `hook_type` (add_post.py --hook-type) ke hisaab se average engagement.
- Database alag nahi chahiye: ye repo ki JSON files hi database hain.

## Naye tabs (1 Jan 2027)
- **Aaj kya daalun**: sirf wo drafts jo Claude + Gemini dono ke review se pass hain (dono score 7.5+, koi risk/lint nahi, date baaki; Gemini ka risk sirf reviewer agent ke PASS se hat sakta hai). Stock target: 5 posts, 3 reels. `post.json.review.agent` = {"verdict": "PASS|FIX|REJECT", "why": []} roz ke reviewer agent ka faisla.
- **Insights + sudhaar**: har live post ke Instagram/YouTube numbers aur use behtar karne ke sujhaav (`scripts/yt_insights.py` -> stats/yt_auto.json, `scripts/improve.py` -> stats/advice.json).
