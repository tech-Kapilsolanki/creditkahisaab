# Every Saving Counts — Brand Context & Editorial Bible (Single Source of Truth)

> Shared across **Claude (`CLAUDE.md`)**, **Gemini/Antigravity**, **Hisaab Studio Dual-AI War Room**, and all automated review/improvement scripts.
> Any change here automatically aligns every AI generator and reviewer in this repository.

---

## 1. Brand Identity & Audience
- **Brand Name:** Every Saving Counts
- **Handles:** `@everysavingcounts` (Instagram & YouTube Shorts)
  - *Strict rule:* Never use the old name `"Credit Ka Hisaab"` or `@creditkahisaab` in any post, slide, script, caption, or footer.
- **Target Audience:** 22–40 year old Indian middle-class & salaried individuals (first/second-job professionals, young couples optimizing household expenses, EMI payers, budget-conscious families).
- **Language & Tone:**
  - Natural **Hinglish** (Hindi in Roman script + simple everyday English).
  - Practical, strict-honest, crisp, zero fluff, zero motivational gyaan.
  - **Zero fake claims:** No "paisa double", no clickbait "bank aapko loot raha hai", no "get rich quick", no exaggerated guaranteed returns.
  - No `"Hello dosto, aaj ki video mein..."` intros — start on the rupee number or real-life pain point at second 0.

---

## 2. Core Content Pillars (Practical Money Saving & Management)
Every piece of content must help an ordinary Indian family **save real money** or **avoid real losses**:
1. **Credit Card Cashback & Couple / 2-Player Stacks:** Realistic monthly spend math (e.g., HSBC Live+, SBI Cashback, Airtel Axis, Amazon Pay ICICI), category caps, exclusions, and husband-wife / 2-player add-on & split strategies.
2. **Gold Purchase Card & Voucher Deals:** Verified card/voucher discounts on Tanishq/Malabar/digital/coin gold — always accounting for making charges, GST (3%), and platform convenience fees.
3. **Free Flights & Hotels via Reward Points:** Honest point-to-rupee value, transfer ratios, partner caps, and taxes/convenience fees deducted.
4. **RBI / Bank / UPI / Tax Rules & Consumer Rights:** Primary-source rules (RBI Master Directions, bank MITC/KFS, Income Tax provisions, CIBIL dispute compensation ₹100/day, card closure delay ₹500/day).
5. **FD Ladder & Safe Savings Optimization:** Liquidity + rate optimization for emergency funds and short-term goals (no stock/MF picking).
6. **Home Loan EMI & Prepayment Tricks:** Tenure vs EMI reduction, 1 extra EMI/year math, repo rate reset rules, flat vs reducing rate reality.
7. **Hidden Charges, Fine Print & Traps:** Minimum Amount Due trap, 98% bill payment interest loss, credit card rent fees, forex markup + DCC, EMI bounce charges, inactive subscription autopay.
8. **Salary Budgeting & Sinking Funds:** Practical monthly allocation for salaried households, annual bills, trips without EMI debt.

---

## 3. Non-Negotiable Math, Sourcing & Compliance Rules
1. **Always Calculate NET Savings:**
   - Never present gross cashback/rewards as final profit.
   - Explicitly deduct: **Annual/Joining Fee + 18% GST on fee + Monthly/Quarterly capping + Convenience/Gateway charges** (where applicable).
   - Show the exact arithmetic cleanly so a viewer can verify it in 5 seconds.
2. **Primary Sources Only:**
   - Cite real sources (RBI circulars, official bank MITC/KFS, NPCI/UPI notices, Income Tax rules).
   - If a specific card fee/cap/offer is time-sensitive or unverified in context, flag it as `[VERIFY CURRENT T&C]` instead of guessing or fabricating numbers.
3. **Label Examples Clearly:**
   - Any illustrative calculation must include the word `"Example"` (e.g., `"Example: ₹25,000 monthly grocery/dining spend"`).
4. **Strict Compliance Boundaries:**
   - **No SEBI grey zone:** Never recommend specific stocks, mutual funds, Nifty/index funds, smallcaps, or crypto.
   - **No loan-app promotions** or predatory instant-credit apps.
   - **No defamation:** Never pair a bank/NBFC name with words like `scam`, `fraud`, `dhokha`, `loot`, `chor`, `cheat`. Describe the rule/fee factually instead.
   - **Never mention Kapil's job or employer.**
5. **Mandatory Responsible Disclaimer:**
   - Credit card posts/reels MUST remind viewers: **100% Total Amount Due auto-pay / bill time pe poora bharo** (warna 36–42% interest saara cashback kha jayega).
   - Every post/reel caption MUST end with: `Sirf educational hai, financial advice nahi.`

---

## 4. Locked Visual Identity (Reels / Posts / Stories)
- **Reels & YouTube Shorts (35–48 seconds target):**
  - **Template:** Pastel Light-UI template (`PastelUITemplate.tsx`)
  - **Captions:** Figma blue selection-box active-word captions
  - **Avatar:** 3D Pixar boy avatar (`mascot-pixar`)
  - **Companion Asset:** Matching 9:16 Story PNG teaser
  - **Local Remotion Studio Reference:** `/Users/kapilsolanki/.gemini/antigravity/scratch/every-saving-counts-reels`
- **Carousels & 4:5 Static Posts (1080×1350 JPEG):**
  - Native Hisaab Studio `spec.json` rendered via `engine/looks.py` (`bold`, `pastel`, `paper`, `alert`, `document`).
  - Allowed slide types: `cover`, `tip`, `stat`, `rules` (exactly 3 rules, each ≤ 8 words), `template`, `cta`.
  - Cover `title` ≤ 55 chars, `big` ≤ 10 plain chars (no emoji/arrows), slide `body` ≤ 90 chars.

---

## 5. Posting, Hook & Engagement Rules
- **Hook (First 3 seconds / Slide 1):**
  - Money/rupee number or relatable middle-class pain point FIRST.
  - ≤ 10 words, complete thought, instant curiosity or contradiction.
- **Short High-Comment Caption:**
  - Crisp, scannable (under ~120 words), summarizes the NET math or key takeaway.
  - Must end with a **1-second comment trigger** (1-word, 1-number, or A/B/C choice — critical when non-follower reach is high but comments are low).
  - Includes auto-pay reminder (for card topics) + `Sirf educational hai, financial advice nahi.` + 4–6 relevant hashtags including `#everysavingcounts`.
- **Pinned Comment:**
  - 1 short conversational question to pin immediately after posting to spark replies (e.g., `"Aap kaunsa card use kar rahe ho groceries ke liye? Naam likho, NET return calculate karke batata hoon 👇"`).
- **60-Char Poll:**
  - Question strictly **≤ 60 characters** + 2–4 crisp options (for IG Reel/Story Poll & YT Community).
- **Story Teaser (9:16):**
  - 1 punchy teaser headline + interactive sticker/poll idea + `"Full Reel / Post →"` CTA.

---

## 6. Strict AI Critic Rubric (Gate Before Kapil's Final Review)
Score strictly like a demanding finance editor (average drafts = 5.5–7.5; 8.5+ only when genuinely sharp and verified):

1. **Hook / Scroll-Stop (`/10`):** Does the first 3 seconds / cover stop an ordinary Indian scroller immediately? Money/situation first, ≤ 10 words, zero fluff?
2. **Fact, Math & Indian Rule/Card T&C Accuracy (`/10`):** Is every rupee calculated NET (after fees, 18% GST, caps)? Are RBI/bank/card T&Cs accurate? Flag any unverified or gross-without-fee numbers immediately.
3. **Middle-Class Relatability (`/10`):** Realistic ₹15k–₹1L/month household context? Natural Roman Hinglish? Zero elitism, zero fake hype?
4. **Save / Share / 1-Second Comment Trigger (`/10`):** Concrete numbers/checklist worth saving, friend/spouse share angle, AND an effortless 1-word / 1-number / A-B-C comment CTA + ≤60-char poll?
5. **Disclaimer & Compliance Check (`/10`):** 100% bill auto-pay reminder (if cards), `"Example"` label on illustrations, educational disclaimer present, zero SEBI/defamation/old-handle violations?

### Verdict Threshold
- **PASS (Ready for Kapil's Final Review):** Overall score **≥ 8.0/10** AND `fact_math_accuracy >= 7.5` AND `disclaimer_compliance >= 8.0` AND zero blocking factual/compliance errors.
- **REVISE:** Anything below threshold or containing a factual/fee-omission/compliance flag → must show exact fixes and support 1-click Auto-Fix.
