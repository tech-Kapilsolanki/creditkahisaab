# Dual-AI War Room Setup (Vercel Free Tier + Local Dev)

Hisaab Studio ka **⚔️ War Room** tab ek hi prompt pe **Claude + Gemini** ko parallel chalata hai, `BRAND_CONTEXT.md` + existing titles (dedupe) + latest IG/YT insights auto-inject karta hai, strict `/10` cross-review chalata hai, aur approved drafts ko seedhe native `posts/` ya `reels/` queue mein bhejta hai.

---

## Option 1: Vercel Free Deploy (Recommended — ₹0/month, 3 minute)

1. [vercel.com](https://vercel.com) pe login karo (GitHub account se).
2. **Add New → Project** → repo `tech-Kapilsolanki/creditkahisaab` import karo.
3. **Framework Preset:** `Other` (kuch change mat karo — `vercel.json` sab route kar lega).
4. **Environment Variables** mein ye add karo:

| Variable | Required? | Value |
|---|---|---|
| `ANTHROPIC_API_KEY` | Recommended | `sk-ant-...` (from [console.anthropic.com](https://console.anthropic.com)) |
| `GEMINI_API_KEY` | Recommended | `AIza...` (from [aistudio.google.com](https://aistudio.google.com)) |
| `WARROOM_ACCESS_KEY` | **Strongly Recommended** | Koi strong private passcode (sirf aapko pata ho — taaki public repo hone ke bawajood koi aur aapki API keys use na kar sake) |
| `CLAUDE_MODEL` | Optional | Default `claude-sonnet-5-5` (ya apna preferred Anthropic model ID) |
| `GEMINI_MODEL` | Optional | Default `gemini-3.8-flash` (ya apna preferred Gemini model ID) |

> **Graceful Fallback:** Agar abhi sirf ek key set hai (jaise sirf `GEMINI_API_KEY`), War Room single-provider mode mein cleanly chalega. Agar dono set nahi hain, Preview Mode mein UI test kar sakte ho.

5. **Deploy** dabao.
6. Apna Vercel URL kholo (`https://<project>.vercel.app/#warroom`):
   - Pehli baar `WARROOM_ACCESS_KEY` passcode daalo → **Unlock**.
   - **Settings** mein apna GitHub Fine-Grained Token (`Contents: Read and write` for this repo) daalo → Save.
   - *(Optional)* Agar aap abhi bhi GitHub Pages (`github.io`) link use karte ho, toh wahan **Settings → War Room API URL** mein `https://<project>.vercel.app/api/warroom` aur apna passcode paste kar do — dono jagah chalega.

---

## Option 2: Local Mac pe Test Karna (Zero Dependencies)

```bash
cp .env.example .env
# .env mein apni ANTHROPIC_API_KEY, GEMINI_API_KEY, aur WARROOM_ACCESS_KEY daalo
node scripts/dev_warroom.js
```

Browser mein kholo: `http://127.0.0.1:4173/#warroom`

---

## End-to-End Flow

1. **Single Prompt → Dual Drafts:** Topic likho, Format (`Reel 35–48s` / `Carousel` / `4:5 Static Post` / `YouTube Short`) aur Options (`1–3`) chuno → **Generate Claude + Gemini**.
2. **1-Click Cross-Review Gate:** **Run Strict AI Review** dabao (Claude critiques Gemini, Gemini critiques Claude) → `/10` scorecard across 5 criteria:
   - `PASS (≥8.0/10)` → Ready for Kapil's Final Review
   - `REVISE` → **🛠 Auto-Fix Draft** dabao, phir dobara review chalao.
3. **Approve / Merge → Native Queue:**
   - **Carousel / 4:5 Post:** Seedhe `posts/<id>/` (`post.json`, `spec.json`, `caption.txt`) commit hota hai → `.github/workflows/render-drafts.yml` ~30–45 sec mein `01.jpg..0N.jpg` render kar deta hai → **Aaj kya daalun** aur **Approve karna hai** mein dikh jaata hai.
   - **Reel / YouTube Short:** Seedhe `reels/<id>.json` (`status: "script"`) mein full script, NET math, caption, pinned comment, ≤60-char poll, 9:16 story teaser, aur Remotion `PastelUITemplate.tsx` brief ke saath save hota hai → **Reels** tab mein dikh jaata hai.
4. **Insights Feedback Loop:** `stats/media.json`, `stats/yt_auto.json`, `stats/advice.json`, aur aapke manual lessons (`stats/warroom_insights.json` — War Room tab se directly editable!) har naye prompt mein automatically inject hote hain.
