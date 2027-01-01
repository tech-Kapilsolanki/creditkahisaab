const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const ROOT = path.resolve(__dirname, "..");
const DEFAULT_CLAUDE_MODEL = process.env.CLAUDE_MODEL || "claude-sonnet-5-5";
const DEFAULT_GEMINI_MODEL = process.env.GEMINI_MODEL || "gemini-3.8-flash";

function readTextSafe(relPath) {
  try {
    return fs.readFileSync(path.join(ROOT, relPath), "utf8").trim();
  } catch {
    return "";
  }
}

function readJsonSafe(relPath) {
  try {
    return JSON.parse(fs.readFileSync(path.join(ROOT, relPath), "utf8"));
  } catch {
    return null;
  }
}

function collectBundledTitles() {
  const titles = [];
  try {
    const postsDir = path.join(ROOT, "posts");
    for (const entry of fs.readdirSync(postsDir)) {
      const p = readJsonSafe(path.join("posts", entry, "post.json"));
      if (p && p.title) titles.push(`[POST/${p.status || "draft"}] ${p.title}`);
    }
  } catch {}
  try {
    const reelsDir = path.join(ROOT, "reels");
    for (const entry of fs.readdirSync(reelsDir)) {
      if (!entry.endsWith(".json")) continue;
      const r = readJsonSafe(path.join("reels", entry));
      if (r && r.title) titles.push(`[REEL/${r.status || "script"}] ${r.title}`);
    }
  } catch {}
  return titles;
}

function buildInsightsSummary(clientInsights) {
  const media = (clientInsights && clientInsights.media) || readJsonSafe("stats/media.json");
  const yt = (clientInsights && clientInsights.yt_auto) || readJsonSafe("stats/yt_auto.json");
  const advice = (clientInsights && clientInsights.advice) || readJsonSafe("stats/advice.json");
  const manual = (clientInsights && clientInsights.warroom_insights) || readJsonSafe("stats/warroom_insights.json");

  const lines = [];

  if (manual && Array.isArray(manual.notes) && manual.notes.length) {
    lines.push("Manual IG/YT Lessons (Highest Priority):");
    for (const n of manual.notes.slice(0, 8)) {
      const text = typeof n === "string" ? n : n.text;
      if (text) lines.push(`- ${text}`);
    }
  }

  if (advice && advice.pattern) {
    lines.push(`AI Weekly Pattern Advice: ${advice.pattern}`);
  }

  const igPosts = (media && Array.isArray(media.media) ? media.media : []).slice(0, 15);
  if (igPosts.length) {
    const scored = igPosts.map((m) => {
      const mt = m.metrics || {};
      const views = Number(mt.views || mt.reach || 0);
      const comments = Number(mt.comments || 0);
      const saves = Number(mt.saved || 0);
      const shares = Number(mt.shares || 0);
      return { title: m.title || "Post", cat: m.category || "OTHER", views, comments, saves, shares };
    });
    const top = [...scored].sort((a, b) => (b.saves + b.shares + b.comments) - (a.saves + a.shares + a.comments)).slice(0, 4);
    lines.push("Recent Top Instagram Posts:");
    for (const p of top) {
      lines.push(`- [${p.cat}] ${p.title} (${p.views} views, ${p.saves} saves, ${p.shares} shares, ${p.comments} comments)`);
    }
    const lowCommentHighView = scored.filter((p) => p.views >= 500 && p.comments / Math.max(1, p.views) < 0.005);
    if (lowCommentHighView.length >= 2) {
      lines.push("- Signal: High views/non-follower reach but low comment rate -> sharpen an effortless 1-word / 1-number / A-B-C comment CTA and pinned comment.");
    }
  }

  const ytVideos = (yt && Array.isArray(yt.videos) ? yt.videos : []).slice(0, 10);
  if (ytVideos.length) {
    const topYt = [...ytVideos]
      .sort((a, b) => Number(b.metrics?.views || 0) - Number(a.metrics?.views || 0))
      .slice(0, 3);
    lines.push("Recent Top YouTube Shorts/Videos:");
    for (const v of topYt) {
      lines.push(`- [${v.type || "SHORT"}] ${v.title} (${v.metrics?.views || 0} views, ${v.metrics?.comments || 0} comments)`);
    }
  }

  if (!lines.length) {
    lines.push("- Baseline growth rule: When non-follower views are strong but comments lag, use an unmistakable 1-word or 1-number comment trigger + <=60 char poll.");
  }

  return lines.join("\n");
}

function timingSafeEqualStr(a, b) {
  const ba = Buffer.from(String(a || ""), "utf8");
  const bb = Buffer.from(String(b || ""), "utf8");
  if (ba.length !== bb.length) return false;
  return crypto.timingSafeEqual(ba, bb);
}

function checkAuth(req) {
  const expected = (process.env.WARROOM_ACCESS_KEY || "").trim();
  if (!expected) return { ok: true, authRequired: false };
  const authHeader = req.headers.authorization || "";
  const bearer = authHeader.startsWith("Bearer ") ? authHeader.slice(7).trim() : "";
  const headerKey = (req.headers["x-warroom-key"] || "").trim();
  const provided = bearer || headerKey;
  if (!provided || !timingSafeEqualStr(provided, expected)) {
    return { ok: false, authRequired: true };
  }
  return { ok: true, authRequired: true };
}

function extractJson(raw) {
  const cleaned = String(raw || "")
    .trim()
    .replace(/^```(?:json)?\s*/i, "")
    .replace(/\s*```$/i, "")
    .trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start === -1 || end === -1 || end < start) {
    throw new Error("Model did not return valid JSON");
  }
  return JSON.parse(cleaned.slice(start, end + 1));
}

async function callClaude(systemPrompt, userPrompt, modelOverride, maxTokens = 4800) {
  const key = (process.env.ANTHROPIC_API_KEY || "").trim();
  if (!key) return { status: "missing_key", error: "ANTHROPIC_API_KEY not configured in environment." };
  const model = (modelOverride || "").trim() || DEFAULT_CLAUDE_MODEL;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 50000);
  try {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: {
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
      },
      body: JSON.stringify({
        model,
        max_tokens: maxTokens,
        temperature: 0.4,
        system: systemPrompt,
        messages: [{ role: "user", content: userPrompt }],
      }),
      signal: controller.signal,
    });
    const text = await r.text();
    if (!r.ok) {
      throw new Error(`Claude API ${r.status}: ${text.slice(0, 260)}`);
    }
    const j = JSON.parse(text);
    const outText = (j.content || [])
      .filter((c) => c.type === "text")
      .map((c) => c.text)
      .join("");
    return { status: "ok", model, data: extractJson(outText) };
  } catch (err) {
    return { status: "error", model, error: err.name === "AbortError" ? "Claude API timed out (50s)" : err.message };
  } finally {
    clearTimeout(timer);
  }
}

async function callGemini(systemPrompt, userPrompt, modelOverride) {
  const key = (process.env.GEMINI_API_KEY || "").trim();
  if (!key) return { status: "missing_key", error: "GEMINI_API_KEY not configured in environment." };
  const model = (modelOverride || "").trim() || DEFAULT_GEMINI_MODEL;
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 50000);
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: {
        "x-goog-api-key": key,
        "content-type": "application/json",
      },
      body: JSON.stringify({
        system_instruction: { parts: [{ text: systemPrompt }] },
        contents: [{ role: "user", parts: [{ text: userPrompt }] }],
        generationConfig: {
          responseMimeType: "application/json",
          temperature: 0.4,
        },
      }),
      signal: controller.signal,
    });
    const text = await r.text();
    if (!r.ok) {
      throw new Error(`Gemini API ${r.status}: ${text.slice(0, 260)}`);
    }
    const j = JSON.parse(text);
    const outText = (j.candidates?.[0]?.content?.parts || []).map((p) => p.text || "").join("");
    return { status: "ok", model, data: extractJson(outText) };
  } catch (err) {
    return { status: "error", model, error: err.name === "AbortError" ? "Gemini API timed out (50s)" : err.message };
  } finally {
    clearTimeout(timer);
  }
}

const FORMAT_LABELS = {
  reel: "Instagram Reel (35-48s, Pastel Light-UI PastelUITemplate.tsx + Figma blue active-word captions + 3D Pixar boy mascot-pixar)",
  short: "YouTube Short (35-48s, Pastel Light-UI PastelUITemplate.tsx + Figma blue active-word captions + 3D Pixar boy mascot-pixar)",
  carousel: "Instagram Carousel (6-8 slides, 1080x1350 4:5, native Hisaab Studio spec.json)",
  static: "4:5 Static Single Post / Mini-Card (3 slides max or single punchy cover+proof+CTA in native spec.json, 1080x1350)",
};

function buildGeneratePrompts({ prompt, format, category, count, includeInsights, existingTitles, insights, brandContext }) {
  const safeFormat = FORMAT_LABELS[format] ? format : "reel";
  const safeCount = Math.max(1, Math.min(3, Number(count) || 2));
  const isVideo = safeFormat === "reel" || safeFormat === "short";
  const todayIst = new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(0, 10);

  const system = `You are the senior Indian personal finance content strategist & scriptwriter for "Every Saving Counts" (@everysavingcounts).
Strictly obey BRAND_CONTEXT.md below. Reply ONLY with valid JSON — no markdown prose outside JSON.

--- BRAND_CONTEXT.md ---
${brandContext}`;

  const dedupeList = existingTitles.slice(0, 45).join("\n");
  const insightsBlock = includeInsights ? buildInsightsSummary(insights) : "(Insights toggle OFF)";

  const schemaDesc = isVideo
    ? `{
  "options": [
    {
      "option_label": "Angle 1: <short angle name>",
      "title": "<=55 chars crisp Hinglish title",
      "category": "CARD|CIBIL|LOAN|BUDGET",
      "pillar": "CARDS|CIBIL|LOANS|BUDGET|NEWS",
      "series": "<short series tag>",
      "hook_type": "contradiction|loss|owed|deadline|myth|challenge",
      "format": "${safeFormat}",
      "duration_sec": 42,
      "hook": "0-3 sec scroll-stop hook in Hinglish, <=10 words, rupee/situation first",
      "net_math_summary": "Exact NET math (Gross - Annual Fee - 18% GST - Caps = Net) OR 'Rule-based: <exact rupee penalty/saving>'",
      "script_beats": [
        {"time": "0-3s", "visual": "PastelUITemplate card + mascot-pixar reaction + Figma blue caption", "on_screen_text": "<=8 words", "voiceover": "Natural Hinglish spoken line"},
        {"time": "3-12s", "visual": "...", "on_screen_text": "...", "voiceover": "..."}
      ],
      "caption": "Short scannable Hinglish caption (<115 words) + 1-word/1-number comment CTA + 100% bill auto-pay reminder (if card) + 'Sirf educational hai, financial advice nahi.' + 4-6 hashtags including #everysavingcounts",
      "pinned_comment": "1 short conversational reply-magnet comment to pin immediately",
      "poll": {"question": "STRICTLY <=60 chars Hinglish poll question", "options": ["Option A", "Option B", "Option C"]},
      "story_teaser": {"headline": "9:16 Story PNG punchy hook", "sticker_idea": "Poll/Question/Slider sticker text", "cta": "Full Reel dekho ->"},
      "remotion_brief": {"template": "PastelUITemplate.tsx", "avatar": "mascot-pixar", "caption_style": "figma-blue-active-word", "story_png_hook": "matching 9:16 story headline"},
      "why": "1-2 sentences: middle-class problem + what unique NET value we add",
      "viral": "1 sentence: why viewers save, share, and comment in 1 second",
      "sources": [{"title": "Primary source name (RBI/Bank MITC/etc.)", "url": "https://..."}],
      "unverified_flags": ["Flag any bank fee/cap/offer that Kapil must verify on current T&C before posting"]
    }
  ]
}`
    : `{
  "options": [
    {
      "option_label": "Angle 1: <short angle name>",
      "title": "<=55 chars crisp Hinglish cover title",
      "category": "CARD|CIBIL|LOAN|BUDGET",
      "pillar": "CARDS|CIBIL|LOANS|BUDGET|NEWS",
      "series": "<short series tag>",
      "look": "bold",
      "hook_type": "contradiction|loss|owed|deadline|myth|challenge",
      "format": "${safeFormat}",
      "hook": "Slide 1 cover hook in Hinglish, <=10 words, rupee/situation first",
      "net_math_summary": "Exact NET math (Gross - Annual Fee - 18% GST - Caps = Net) OR 'Rule-based: <exact rupee penalty/saving>'",
      "slides": [
        {"type": "cover", "title": "<=55 chars", "hl": "2-3 WORD HIGHLIGHT", "big": "<=10 plain chars e.g. ₹14,200", "sub": "Short subline <=55 chars"},
        {"type": "stat", "title": "NET Hisaab (Example)", "rows": [["Gross cashback", "₹18,000"], ["Fee + 18% GST", "-₹1,179"], ["NET bachat", "₹16,821"]], "note": "Example calculation. Apna spend check karo."},
        {"type": "tip", "n": 1, "title": "Crisp title <=55 chars", "body": "<=90 chars practical Hinglish", "visual": {"kind": "check", "items": [["Good habit", true], ["Trap to avoid", false]]}, "pro": "Actionable note <=180 chars"},
        {"type": "rules", "title": "3 Golden Rules", "rules": ["Rule 1 <=8 words", "Rule 2 <=8 words", "Rule 3 <=8 words"], "note": "100% auto-pay zaroori hai"},
        {"type": "cta", "title": "1-Second Comment Question?", "body": "Comment karo: A) ... B) ... C) ...", "hisaab": "1-line crisp takeaway"}
      ],
      "caption": "Short scannable Hinglish caption (<115 words) + 1-word/1-number comment CTA + 100% bill auto-pay reminder (if card) + 'Sirf educational hai, financial advice nahi.' + 4-6 hashtags including #everysavingcounts",
      "pinned_comment": "1 short conversational reply-magnet comment to pin immediately",
      "poll": {"question": "STRICTLY <=60 chars Hinglish poll question", "options": ["Option A", "Option B", "Option C"]},
      "story_teaser": {"headline": "9:16 Story PNG punchy hook", "sticker_idea": "Poll/Question sticker text", "cta": "Full Post dekho ->"},
      "why": "1-2 sentences: middle-class problem + what unique NET value we add",
      "viral": "1 sentence: why viewers save, share, and comment in 1 second",
      "sources": [{"title": "Primary source name (RBI/Bank MITC/etc.)", "url": "https://..."}],
      "unverified_flags": ["Flag any bank fee/cap/offer that Kapil must verify on current T&C before posting"]
    }
  ]
}`;

  const user = `Today's Date (IST): ${todayIst}
Requested Format: ${FORMAT_LABELS[safeFormat]}
Preferred Category (if applicable, else auto-pick best from CARD/CIBIL/LOAN/BUDGET): ${category || "AUTO"}
Number of Distinct Options to Generate: ${safeCount} (make each option a genuinely distinct angle/hook so Kapil's backlog stays stocked!)

KAPIL'S TOPIC / PROMPT:
${prompt}

EXISTING PUBLISHED & BACKLOG TITLES (DO NOT DUPLICATE):
${dedupeList || "(None yet)"}

LATEST IG & YT INSIGHTS / LEARNINGS:
${insightsBlock}

REQUIREMENTS:
1. Return EXACTLY ${safeCount} distinct option(s) in "options".
2. Every rupee calculation MUST show NET savings after annual/joining fees, 18% GST on fees, and monthly/quarterly caps. Label illustrations as "Example".
3. Never invent fake offers or unverified card T&Cs — if a cap/fee changes frequently, note it in "unverified_flags".
4. Poll question MUST be <= 60 characters.
5. Caption MUST have a sharp 1-word / 1-number / A-B-C comment CTA + responsible 100% bill auto-pay reminder (for card topics) + "Sirf educational hai, financial advice nahi." + #everysavingcounts.
6. For carousels/static posts: slides[0].type MUST be "cover", slides[last].type MUST be "cta", "rules" slide MUST have exactly 3 strings, and "big" on cover MUST be <=10 plain characters (no emoji/arrows). For static 4:5 post, keep 3 tight slides (cover, stat/tip breakdown, cta) or 4 slides max.

Reply ONLY with JSON matching this schema:
${schemaDesc}`;

  return { system, user };
}

function clampScore(v) {
  const n = Number(v);
  if (Number.isNaN(n)) return 0;
  return Math.max(0, Math.min(10, Math.round(n * 10) / 10));
}

function normalizeReview(raw, reviewerLabel, model) {
  const sc = raw.scores || {};
  const scores = {
    hook_scroll_stop: clampScore(sc.hook_scroll_stop ?? sc.hook),
    fact_math_accuracy: clampScore(sc.fact_math_accuracy ?? sc.accuracy),
    middle_class_relatability: clampScore(sc.middle_class_relatability ?? sc.relatability),
    engagement_trigger: clampScore(sc.engagement_trigger ?? sc.engagement),
    disclaimer_compliance: clampScore(sc.disclaimer_compliance ?? sc.compliance),
  };
  const avg =
    (scores.hook_scroll_stop +
      scores.fact_math_accuracy +
      scores.middle_class_relatability +
      scores.engagement_trigger +
      scores.disclaimer_compliance) /
    5;
  const overall = clampScore(raw.overall_score ?? raw.score ?? avg);
  const mathFlags = Array.isArray(raw.math_and_tc_flags) ? raw.math_and_tc_flags.map(String).filter(Boolean).slice(0, 6) : [];
  const blocking = Array.isArray(raw.blocking_issues) ? raw.blocking_issues.map(String).filter(Boolean).slice(0, 6) : [];
  const fixes = Array.isArray(raw.concrete_fixes) ? raw.concrete_fixes.map(String).filter(Boolean).slice(0, 6) : [];
  const pass =
    overall >= 8.0 &&
    scores.fact_math_accuracy >= 7.5 &&
    scores.disclaimer_compliance >= 8.0 &&
    blocking.length === 0;

  return {
    reviewer: reviewerLabel,
    model,
    overall_score: overall,
    verdict: pass ? "PASS" : "REVISE",
    scores,
    math_and_tc_flags: mathFlags,
    blocking_issues: blocking,
    concrete_fixes: fixes,
    better_hook: String(raw.better_hook || "").slice(0, 140),
    summary: String(raw.summary || "").slice(0, 320),
    reviewed_at: new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(0, 16) + "+05:30",
  };
}

function buildReviewPrompts(draft, authorLabel, brandContext) {
  const todayIst = new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(0, 10);
  const system = `You are the ruthless, strict Indian Personal Finance Chief Editor for "Every Saving Counts" (@everysavingcounts).
Your job is to catch math errors, gross-without-fee traps, outdated/unverified card T&Cs, weak hooks, long captions, missing disclaimers, or non-relatable claims BEFORE Kapil sees the draft.
Most first drafts should score 6.0-7.9; give >=8.0 ONLY if it is genuinely sharp, accurate, and ready to shoot/publish.
Reply ONLY with valid JSON.

--- BRAND_CONTEXT.md ---
${brandContext}`;

  const user = `Today (IST): ${todayIst}
Draft Author: ${authorLabel}

DRAFT TO CRITIQUE:
${JSON.stringify(draft, null, 2)}

CHECK RIGOROUSLY:
1. hook_scroll_stop (0-10): Money/situation first? <=10 words? Stops an Indian scroller in 2-3 seconds?
2. fact_math_accuracy (0-10): Re-check EVERY number! Are annual fee + 18% GST + monthly/quarterly caps deducted to show NET savings? Are RBI/bank/card rules accurate? Flag ANY unverified/outdated T&C or gross-without-fee claim in math_and_tc_flags and blocking_issues.
3. middle_class_relatability (0-10): Natural Hinglish? Realistic Indian salaried/middle-class spends? Zero fake hype?
4. engagement_trigger (0-10): Strong Save/Share reason + effortless 1-word/1-number/A-B-C comment CTA + pinned comment + poll <=60 chars?
5. disclaimer_compliance (0-10): Includes 100% bill auto-pay note (if credit card), "Example" label on illustrations, "Sirf educational hai, financial advice nahi.", #everysavingcounts, NO old @creditkahisaab, NO stock/MF advice, NO bank+scam/fraud defamation?

Reply ONLY with JSON:
{
  "overall_score": 7.6,
  "scores": {
    "hook_scroll_stop": 7.5,
    "fact_math_accuracy": 7.0,
    "middle_class_relatability": 8.2,
    "engagement_trigger": 7.8,
    "disclaimer_compliance": 8.5
  },
  "math_and_tc_flags": ["Flag any unverified T&C or gross-without-fee math"],
  "blocking_issues": ["Only hard blockers that MUST be fixed before PASS (math error, missing fee/GST, wrong rule, missing disclaimer, poll >60 chars, old handle)"],
  "concrete_fixes": ["3 to 5 crisp, actionable fixes in Hinglish"],
  "better_hook": "Stronger <=10 word Hinglish hook",
  "summary": "1-2 short honest Hinglish sentences verdict"
}`;
  return { system, user };
}

function buildAutoFixPrompts(draft, review, brandContext) {
  const system = `You are the senior finance editor for "Every Saving Counts" (@everysavingcounts).
Fix EVERY blocking issue, math/T&C flag, and concrete fix from the critic review while preserving the exact JSON draft schema.
Never invent fake numbers; if a bank T&C needs live verification, keep it clearly noted in "unverified_flags" and label math as "Example".
Reply ONLY with valid JSON.

--- BRAND_CONTEXT.md ---
${brandContext}`;

  const user = `CURRENT DRAFT:
${JSON.stringify(draft, null, 2)}

CRITIC REVIEW TO FIX:
${JSON.stringify(review, null, 2)}

Return ONLY valid JSON:
{
  "draft": { ...full fixed draft in the EXACT same JSON structure as CURRENT DRAFT... },
  "changes_made": ["Short Hinglish bullet per fix applied"]
}`;
  return { system, user };
}

function buildMergePrompts(claudeDraft, geminiDraft, claudeReview, geminiReview, brandContext) {
  const system = `You are the Executive Producer for "Every Saving Counts" (@everysavingcounts).
Merge the BEST elements of Claude's draft and Gemini's draft (strongest <=10-word hook, cleanest NET-after-fee/GST math, sharpest 1-second comment CTA, best <=60-char poll, cleanest compliance) into ONE publication-grade master draft.
Follow BRAND_CONTEXT.md strictly. Reply ONLY with valid JSON.

--- BRAND_CONTEXT.md ---
${brandContext}`;

  const user = `CLAUDE DRAFT:
${JSON.stringify(claudeDraft, null, 2)}

CLAUDE REVIEW (if any):
${JSON.stringify(claudeReview || null, null, 2)}

GEMINI DRAFT:
${JSON.stringify(geminiDraft, null, 2)}

GEMINI REVIEW (if any):
${JSON.stringify(geminiReview || null, null, 2)}

Return ONLY valid JSON:
{
  "draft": { ...one unified master draft keeping the exact schema of the input drafts... },
  "merge_notes": ["What was taken from Claude vs Gemini in short Hinglish bullets"]
}`;
  return { system, user };
}

function buildPreviewFallback(prompt, format, category, count) {
  const isVideo = format === "reel" || format === "short";
  const cat = category && category !== "AUTO" ? category : "CARD";
  const topicShort = String(prompt || "Credit card cashback NET math").trim().slice(0, 44);
  const makeOpt = (idx, provider) => {
    const base = {
      option_label: `Preview Angle ${idx + 1} (${provider})`,
      title: `${topicShort} — NET Hisaab`,
      category: cat,
      pillar: cat === "CARD" ? "CARDS" : cat === "LOAN" ? "LOANS" : cat,
      series: "Every Saving Counts",
      look: "bold",
      hook_type: idx === 0 ? "loss" : "contradiction",
      format,
      hook: idx === 0 ? "₹18,000 cashback dikha — haath mein sirf ₹10,821?" : "Fee + GST katne ke baad asli cashback kitna?",
      net_math_summary:
        "Example: ₹12,000 gross cashback - ₹999 annual fee - ₹180 GST (18%) = ₹10,821 NET savings/year (subject to monthly cap).",
      caption:
        "Cashback offer dekh ke turant card mat lo — pehle NET hisaab dekho 👇\n\n" +
        "Example:\n• Gross cashback: ₹12,000/saal\n• Annual fee + 18% GST: -₹1,179\n• Asli NET bachat: ₹10,821\n\n" +
        "100% Total Amount Due auto-pay pe rakho, warna 42% interest poora cashback kha jayega.\n\n" +
        "Comment karo: aapka primary cashback card kaunsa hai? (1 word)\n\n" +
        "Sirf educational hai, financial advice nahi.\n#everysavingcounts #creditcardindia #personalfinanceindia #cashback",
      pinned_comment: "Apna monthly grocery + online spend likho (e.g. 25k) — main NET cashback calculate karke reply karunga 👇",
      poll: {
        question: "Card lene se pehle fee + GST ginte ho?",
        options: ["Haan, hamesha", "Sirf cashback % dekhta hoon", "Ab se ginunga"],
      },
      story_teaser: {
        headline: "₹12,000 cashback ≠ ₹12,000 profit!",
        sticker_idea: "Poll: Kya aapne kabhi GST on card fee count kiya?",
        cta: "Poora NET hisaab Reel/Post mein →",
      },
      why: "Preview Mode draft — add ANTHROPIC_API_KEY and/or GEMINI_API_KEY in Vercel Environment Variables (or .env locally) for live Dual-AI generation.",
      viral: "NET-after-fee breakdown triggers saves and 1-word card name comments.",
      sources: [{ title: "Verify current bank MITC & fee schedule before posting", url: "" }],
      unverified_flags: ["[PREVIEW MODE] Add API keys in .env / Vercel to generate live topic-specific math & verified rules."],
    };
    if (isVideo) {
      base.duration_sec = 42;
      base.script_beats = [
        {
          time: "0-3s",
          visual: "PastelUITemplate card + mascot-pixar shocked + Figma blue active caption",
          on_screen_text: "₹12,000 cashback = ₹10,821 NET?",
          voiceover: "₹12,000 cashback sun ke card le liya? Asli profit utna nahi hota.",
        },
        {
          time: "3-18s",
          visual: "Pastel receipt breakdown card animating line by line",
          on_screen_text: "Fee ₹999 + 18% GST = ₹1,179",
          voiceover: "Example dekho: ₹12,000 cashback mila, par ₹999 fee aur ₹180 GST kat ke haath mein ₹10,821 aata hai.",
        },
        {
          time: "18-34s",
          visual: "Checklist card + mascot-pixar pointing",
          on_screen_text: "Cap + 100% Auto-Pay check",
          voiceover: "Monthly cap check karo aur bill 100% auto-pay pe rakho, warna ek late payment saara faayda khatam kar dega.",
        },
        {
          time: "34-42s",
          visual: "CTA pill + Figma blue highlight",
          on_screen_text: "Apna card comment karo 👇",
          voiceover: "Comment mein apna main card likho — NET value check karte hain. Every saving counts!",
        },
      ];
      base.remotion_brief = {
        template: "PastelUITemplate.tsx",
        avatar: "mascot-pixar",
        caption_style: "figma-blue-active-word",
        story_png_hook: base.story_teaser.headline,
      };
    } else {
      base.slides = [
        { type: "cover", title: base.title, hl: "NET HISAAB", big: "₹10,821", sub: "Gross nahi, fee + GST ke baad asli bachat." },
        {
          type: "stat",
          title: "Asli NET Hisaab (Example)",
          rows: [
            ["Gross cashback", "₹12,000"],
            ["Annual fee + 18% GST", "-₹1,179"],
            ["Asli NET bachat", "₹10,821"],
          ],
          note: "Example calculation. Card MITC mein monthly cap zaroor check karo.",
        },
        {
          type: "rules",
          title: "3 Card Rules",
          rules: ["Hamesha NET after fee-GST gino", "Monthly cap pehle check karo", "100% Total Due auto-pay rakho"],
          note: "Sirf educational hai, financial advice nahi.",
        },
        {
          type: "cta",
          title: "Aapka main card kaunsa hai?",
          body: "Comment mein card ka naam likho 👇",
          hisaab: "Gross offer nahi, fee + GST katne ke baad NET bachat dekho.",
        },
      ];
    }
    return base;
  };
  return { options: Array.from({ length: Math.max(1, Math.min(3, Number(count) || 1)) }, (_, i) => makeOpt(i, "Preview")) };
}

function setCors(res) {
  res.setHeader("Access-Control-Allow-Origin", process.env.WARROOM_ALLOWED_ORIGIN || "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Warroom-Key");
}

async function parseBody(req) {
  if (req.body && typeof req.body === "object") return req.body;
  if (typeof req.body === "string") return JSON.parse(req.body || "{}");
  const chunks = [];
  for await (const ch of req) chunks.push(ch);
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? JSON.parse(raw) : {};
}

module.exports = async function handler(req, res) {
  setCors(res);
  if (req.method === "OPTIONS") {
    res.statusCode = 204;
    return res.end();
  }

  const hasClaude = Boolean((process.env.ANTHROPIC_API_KEY || "").trim());
  const hasGemini = Boolean((process.env.GEMINI_API_KEY || "").trim());
  const authRequired = Boolean((process.env.WARROOM_ACCESS_KEY || "").trim());

  if (req.method === "GET") {
    res.statusCode = 200;
    res.setHeader("Content-Type", "application/json");
    return res.end(
      JSON.stringify({
        ok: true,
        authRequired,
        providers: { claude: hasClaude, gemini: hasGemini },
        models: { claude: DEFAULT_CLAUDE_MODEL, gemini: DEFAULT_GEMINI_MODEL },
        brandContextLoaded: Boolean(readTextSafe("BRAND_CONTEXT.md")),
      })
    );
  }

  if (req.method !== "POST") {
    res.statusCode = 405;
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ error: "Method not allowed" }));
  }

  const auth = checkAuth(req);
  if (!auth.ok) {
    res.statusCode = 401;
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ error: "Unauthorized: valid War Room Access Key required." }));
  }

  let body;
  try {
    body = await parseBody(req);
  } catch (e) {
    res.statusCode = 400;
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ error: "Invalid JSON body" }));
  }

  const action = body.action || "generate";
  const brandContext = readTextSafe("BRAND_CONTEXT.md");

  if (action === "auth_check") {
    res.statusCode = 200;
    res.setHeader("Content-Type", "application/json");
    return res.end(
      JSON.stringify({
        ok: true,
        authRequired,
        providers: { claude: hasClaude, gemini: hasGemini },
        models: { claude: DEFAULT_CLAUDE_MODEL, gemini: DEFAULT_GEMINI_MODEL },
        brandContextLoaded: Boolean(brandContext),
      })
    );
  }

  try {
    if (action === "generate") {
      const prompt = String(body.prompt || "").trim();
      if (!prompt) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "Topic / prompt is required." }));
      }
      const format = body.format || "reel";
      const category = body.category || "AUTO";
      const count = Math.max(1, Math.min(3, Number(body.count) || 2));
      const includeInsights = body.includeInsights !== false;

      if (!hasClaude && !hasGemini) {
        const preview = buildPreviewFallback(prompt, format, category, count);
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json");
        return res.end(
          JSON.stringify({
            ok: true,
            previewMode: true,
            message:
              "Preview mode: ANTHROPIC_API_KEY aur GEMINI_API_KEY dono set nahi hain. Vercel Environment Variables ya .env mein keys daalo.",
            claude: { status: "preview", model: "preview", data: preview },
            gemini: { status: "preview", model: "preview", data: preview },
            insightsUsed: includeInsights ? buildInsightsSummary(body.insights) : "",
          })
        );
      }

      const existingTitles = Array.from(
        new Set([...(Array.isArray(body.existingTitles) ? body.existingTitles : []), ...collectBundledTitles()])
      );
      const { system, user } = buildGeneratePrompts({
        prompt,
        format,
        category,
        count,
        includeInsights,
        existingTitles,
        insights: body.insights,
        brandContext,
      });

      const [claudeRes, geminiRes] = await Promise.all([
        callClaude(system, user, body.claudeModel),
        callGemini(system, user, body.geminiModel),
      ]);

      res.statusCode = 200;
      res.setHeader("Content-Type", "application/json");
      return res.end(
        JSON.stringify({
          ok: true,
          previewMode: false,
          claude: claudeRes,
          gemini: geminiRes,
          insightsUsed: includeInsights ? buildInsightsSummary(body.insights) : "",
        })
      );
    }

    if (action === "review") {
      const { claudeDraft, geminiDraft, mode = "cross", claudeModel, geminiModel } = body;
      if (!claudeDraft && !geminiDraft) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "At least one draft is required for review." }));
      }

      if (!hasClaude && !hasGemini) {
        const mockReview = (who) =>
          normalizeReview(
            {
              overall_score: 7.4,
              scores: {
                hook_scroll_stop: 7.8,
                fact_math_accuracy: 7.0,
                middle_class_relatability: 8.0,
                engagement_trigger: 7.5,
                disclaimer_compliance: 8.5,
              },
              math_and_tc_flags: ["Preview mode: Live API keys add karke real card T&C aur math cross-check chalao."],
              blocking_issues: ["Preview mode draft — live AI cross-review requires API keys."],
              concrete_fixes: [
                "Vercel mein ANTHROPIC_API_KEY aur GEMINI_API_KEY set karo.",
                "Card cap aur exact fee schedule MITC se verify karo.",
              ],
              better_hook: "₹12,000 cashback? Fee + GST ke baad sirf ₹10,821",
              summary: "Preview review: format solid hai, live keys ke saath full cross-review chalega.",
            },
            who,
            "preview"
          );
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json");
        return res.end(
          JSON.stringify({
            ok: true,
            previewMode: true,
            claudeReview: claudeDraft ? mockReview("Preview Critic") : null,
            geminiReview: geminiDraft ? mockReview("Preview Critic") : null,
          })
        );
      }

      const tasks = [];
      // Review Claude's draft -> Gemini critiques it in cross mode (fallback to Claude strict critic if Gemini missing)
      if (claudeDraft) {
        const { system, user } = buildReviewPrompts(claudeDraft, "Claude", brandContext);
        if (mode === "cross" && hasGemini) {
          tasks.push(
            callGemini(system, user, geminiModel).then((r) => ({
              target: "claude",
              result:
                r.status === "ok"
                  ? { status: "ok", review: normalizeReview(r.data, "Gemini (Cross-Review)", r.model) }
                  : r,
            }))
          );
        } else if (hasClaude) {
          tasks.push(
            callClaude(system, user, claudeModel, 2400).then((r) => ({
              target: "claude",
              result:
                r.status === "ok"
                  ? { status: "ok", review: normalizeReview(r.data, "Claude (Strict Finance Critic)", r.model) }
                  : r,
            }))
          );
        }
      }

      // Review Gemini's draft -> Claude critiques it in cross mode (fallback to Gemini strict critic if Claude missing)
      if (geminiDraft) {
        const { system, user } = buildReviewPrompts(geminiDraft, "Gemini", brandContext);
        if (mode === "cross" && hasClaude) {
          tasks.push(
            callClaude(system, user, claudeModel, 2400).then((r) => ({
              target: "gemini",
              result:
                r.status === "ok"
                  ? { status: "ok", review: normalizeReview(r.data, "Claude (Cross-Review)", r.model) }
                  : r,
            }))
          );
        } else if (hasGemini) {
          tasks.push(
            callGemini(system, user, geminiModel).then((r) => ({
              target: "gemini",
              result:
                r.status === "ok"
                  ? { status: "ok", review: normalizeReview(r.data, "Gemini (Strict Finance Critic)", r.model) }
                  : r,
            }))
          );
        }
      }

      const settled = await Promise.all(tasks);
      const out = { ok: true, previewMode: false, claudeReview: null, geminiReview: null };
      for (const item of settled) {
        if (item.target === "claude") out.claudeReview = item.result;
        if (item.target === "gemini") out.geminiReview = item.result;
      }
      res.statusCode = 200;
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify(out));
    }

    if (action === "autofix") {
      const { draft, review, provider = "claude", claudeModel, geminiModel } = body;
      if (!draft || !review) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "Both draft and review are required for autofix." }));
      }
      if (!hasClaude && !hasGemini) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "Configure ANTHROPIC_API_KEY or GEMINI_API_KEY to use Auto-Fix." }));
      }
      const { system, user } = buildAutoFixPrompts(draft, review, brandContext);
      const useClaude = (provider === "claude" && hasClaude) || !hasGemini;
      const resCall = useClaude
        ? await callClaude(system, user, claudeModel, 4200)
        : await callGemini(system, user, geminiModel);

      if (resCall.status !== "ok") {
        res.statusCode = 502;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: resCall.error || "Auto-fix failed" }));
      }
      res.statusCode = 200;
      res.setHeader("Content-Type", "application/json");
      return res.end(
        JSON.stringify({
          ok: true,
          fixedBy: useClaude ? `Claude (${resCall.model})` : `Gemini (${resCall.model})`,
          draft: resCall.data.draft || resCall.data,
          changes_made: resCall.data.changes_made || [],
        })
      );
    }

    if (action === "merge") {
      const { claudeDraft, geminiDraft, claudeReview, geminiReview, claudeModel, geminiModel } = body;
      if (!claudeDraft || !geminiDraft) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "Both Claude and Gemini drafts are required to merge." }));
      }
      if (!hasClaude && !hasGemini) {
        res.statusCode = 400;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: "Configure at least one API key to merge drafts." }));
      }
      const { system, user } = buildMergePrompts(claudeDraft, geminiDraft, claudeReview, geminiReview, brandContext);
      const resCall = hasClaude
        ? await callClaude(system, user, claudeModel, 4500)
        : await callGemini(system, user, geminiModel);

      if (resCall.status !== "ok") {
        res.statusCode = 502;
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify({ error: resCall.error || "Merge failed" }));
      }
      res.statusCode = 200;
      res.setHeader("Content-Type", "application/json");
      return res.end(
        JSON.stringify({
          ok: true,
          mergedBy: hasClaude ? `Claude (${resCall.model})` : `Gemini (${resCall.model})`,
          draft: resCall.data.draft || resCall.data,
          merge_notes: resCall.data.merge_notes || [],
        })
      );
    }

    res.statusCode = 400;
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ error: `Unknown action: ${action}` }));
  } catch (err) {
    res.statusCode = 500;
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ error: err.message || "Internal War Room error" }));
  }
};
