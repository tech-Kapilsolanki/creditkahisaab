/* Dual-AI War Room tab for Hisaab Studio (@everysavingcounts)
 * Works seamlessly with Vercel (/api/warroom) and local runner (scripts/dev_warroom.js),
 * and pushes approved drafts directly into native posts/<id>/ and reels/<id>.json queues.
 */
(function () {
  const S = {
    prompt: "",
    format: "reel",
    category: "AUTO",
    count: 2,
    includeInsights: true,
    reviewMode: "cross",
    optIdx: 0,
    busy: "",
    error: "",
    health: null,
    authLocked: false,
    claudeRes: null,
    geminiRes: null,
    claudeOpts: [],
    geminiOpts: [],
    reviews: { claude: {}, gemini: {}, merged: null },
    mergedDraft: null,
    mergeNotes: [],
    previewMode: false,
    insightsUsed: "",
    showInsightsEditor: false,
  };

  const STARTERS = [
    {
      label: "Couple 2-Player Cashback Stack",
      format: "reel",
      category: "CARD",
      prompt:
        "Couple / 2-player credit card cashback stack for Indian middle-class household (HSBC Live+ + SBI Cashback + Airtel Axis) with ₹45,000 monthly expenses — show exact NET savings after annual fees + 18% GST + monthly caps.",
    },
    {
      label: "Gold Purchase Card + Voucher Deal",
      format: "carousel",
      category: "CARD",
      prompt:
        "Smart middle-class trick to save money on ₹50,000 gold purchase using credit card + brand vouchers — calculate exact NET savings after making charges, 3% GST, and convenience/card fees.",
    },
    {
      label: "Home Loan 1 Extra EMI/Year Math",
      format: "reel",
      category: "LOAN",
      prompt:
        "₹40 lakh home loan at 8.75% for 20 years: paying just 1 extra EMI every year saves how many lakhs in interest and years off tenure? Clear Hinglish math for salaried families.",
    },
    {
      label: "FD Ladder vs Savings Account",
      format: "static",
      category: "BUDGET",
      prompt:
        "₹3 lakh emergency fund sitting in 3% savings account vs 3-step FD Ladder — show exact NET extra interest per year without losing liquidity.",
    },
  ];

  const CRIT_LABELS = [
    ["hook_scroll_stop", "Hook / Scroll-Stop"],
    ["fact_math_accuracy", "Fact, Math & Indian T&C"],
    ["middle_class_relatability", "Middle-Class Relatability"],
    ["engagement_trigger", "Save / Share / 1s Comment"],
    ["disclaimer_compliance", "Disclaimer & Compliance"],
  ];

  function hs() {
    return window.__HS;
  }

  function apiUrl() {
    const { cfg } = hs().getState();
    const custom = (cfg.wrUrl || "").trim();
    if (custom) return custom.replace(/\/$/, "");
    // On Vercel or localhost dev server, same-origin /api/warroom works directly
    if (!location.hostname.endsWith(".github.io")) return "/api/warroom";
    return "";
  }

  function authHeaders() {
    const { cfg } = hs().getState();
    const h = { "Content-Type": "application/json" };
    if (cfg.wrKey) h["X-Warroom-Key"] = cfg.wrKey;
    return h;
  }

  async function apiCall(payload) {
    const url = apiUrl();
    if (!url) {
      throw new Error(
        "War Room API URL set nahi hai. Vercel pe deploy karke Settings mein URL daalo (ya Vercel link se panel kholo)."
      );
    }
    const r = await fetch(url, {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(payload),
    });
    const j = await r.json().catch(() => ({}));
    if (r.status === 401) {
      S.authLocked = true;
      render();
      throw new Error("War Room passcode galat ya missing hai. Neeche passcode daal ke unlock karo.");
    }
    if (!r.ok) {
      throw new Error(j.error || `War Room API error (${r.status})`);
    }
    S.authLocked = false;
    return j;
  }

  async function checkHealth() {
    const url = apiUrl();
    if (!url) {
      S.health = { unreachable: true, reason: "GitHub Pages pe direct backend nahi hota — Settings mein Vercel API URL daalo." };
      render();
      return;
    }
    try {
      const r = await fetch(url, { method: "GET", cache: "no-store" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      S.health = await r.json();
      const { cfg } = hs().getState();
      S.authLocked = Boolean(S.health.authRequired && !cfg.wrKey);
    } catch (e) {
      S.health = { unreachable: true, reason: e.message };
    }
    render();
  }

  function curDraft(provider) {
    const list = provider === "claude" ? S.claudeOpts : S.geminiOpts;
    return list[S.optIdx] || list[0] || null;
  }

  function curReview(provider) {
    return S.reviews[provider][S.optIdx] || null;
  }

  function slugify(str) {
    return (
      String(str || "draft")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 38) || "warroom-draft"
    );
  }

  function nextFreeSuggestedISO() {
    const { posts } = hs().getState();
    const taken = new Set(
      posts
        .map((p) => p.scheduled_at || p.suggested_at)
        .filter(Boolean)
        .map((iso) => String(iso).slice(0, 10))
    );
    const d = new Date(Date.now() + 5.5 * 3600 * 1000);
    d.setUTCDate(d.getUTCDate() + 1);
    for (let i = 0; i < 60; i++) {
      const k = d.toISOString().slice(0, 10);
      if (!taken.has(k)) return `${k}T19:30:00+05:30`;
      d.setUTCDate(d.getUTCDate() + 1);
    }
    return `${d.toISOString().slice(0, 10)}T19:30:00+05:30`;
  }

  function sanitizeSpec(draft) {
    const cat = ["CIBIL", "CARD", "LOAN", "BUDGET"].includes(draft.category) ? draft.category : "CARD";
    let slides = Array.isArray(draft.slides) ? JSON.parse(JSON.stringify(draft.slides)) : [];
    const allowed = new Set(["cover", "tip", "stat", "cta", "rules", "template"]);
    slides = slides.filter((s) => s && allowed.has(s.type));
    if (!slides.length || slides[0].type !== "cover") {
      slides.unshift({
        type: "cover",
        title: String(draft.title || draft.hook || "Every Saving Counts").slice(0, 55),
        hl: cat,
        big: "NET",
        sub: String(draft.hook || "Swipe karo poora hisaab dekhne ke liye.").slice(0, 60),
      });
    }
    // Enforce engine/looks.py constraints
    if (slides[0].big) {
      slides[0].big = String(slides[0].big)
        .replace(/[^\x20-\x7E₹%.,+\-/]/g, "")
        .trim()
        .slice(0, 10);
    }
    if (slides[0].title) slides[0].title = String(slides[0].title).slice(0, 60);
    for (const s of slides) {
      if (s.type === "rules") {
        const rs = Array.isArray(s.rules) ? s.rules.map(String).filter(Boolean) : [];
        while (rs.length < 3) rs.push("Hamesha NET hisaab check karo");
        s.rules = rs.slice(0, 3);
      }
    }
    if (slides[slides.length - 1].type !== "cta") {
      slides.push({
        type: "cta",
        title: String(draft.poll?.question || "Aapka kya experience hai?").slice(0, 55),
        body: String(draft.pinned_comment || "Comment mein apna jawab likho 👇").slice(0, 110),
        hisaab: String(draft.net_math_summary || "Har rupaye ka NET hisaab rakho. Every saving counts.").slice(0, 150),
      });
    }
    return {
      tag: String(draft.series || `${cat} · HISAAB`).toUpperCase().slice(0, 28),
      category: cat,
      slides: slides.slice(0, 10),
    };
  }

  function mapReviewToNative(wrReview) {
    if (!wrReview || !wrReview.scores) return null;
    const sc = wrReview.scores;
    return {
      score: wrReview.overall_score,
      scores: {
        hook: sc.hook_scroll_stop ?? 0,
        clarity: sc.middle_class_relatability ?? 0,
        accuracy: sc.fact_math_accuracy ?? 0,
        useful: sc.fact_math_accuracy ?? 0,
        share: sc.engagement_trigger ?? 0,
        design: sc.disclaimer_compliance ?? 0,
      },
      better_hook: wrReview.better_hook || "",
      better: (wrReview.concrete_fixes || []).slice(0, 5),
      risk: (wrReview.blocking_issues || [])[0] || "",
      model: wrReview.model || "warroom",
      reviewed_at: wrReview.reviewed_at,
      by: wrReview.reviewer || "War Room Critic",
    };
  }

  async function appendFeedEvent(event) {
    const { gh, b64e, b64d, todayKey } = hs();
    const { cfg } = hs().getState();
    const day = todayKey();
    const p = `contents/feed/${day}.json`;
    let rows = [];
    let sha = undefined;
    try {
      const existing = await gh(`${p}?ref=${cfg.branch}`);
      rows = JSON.parse(b64d(existing.content)) || [];
      sha = existing.sha;
    } catch {}
    rows.push(event);
    await gh(p, {
      method: "PUT",
      body: JSON.stringify({
        message: `warroom: feed ${event.title || event.post || ""}`,
        content: b64e(JSON.stringify(rows, null, 1)),
        ...(sha ? { sha } : {}),
        branch: cfg.branch,
      }),
    });
  }

  async function sendToFinalReview(draft, sourceLabel, reviewObj) {
    const { gh, b64e, toast, load, todayKey } = hs();
    const { cfg } = hs().getState();
    if (!cfg.tok) {
      toast("Pehle Settings mein GitHub token daalo taaki draft repo mein save ho sake.");
      hs().openSet();
      return;
    }
    const isVideo = draft.format === "reel" || draft.format === "short" || (!draft.slides && draft.script_beats);
    const day = todayKey();
    const nowIso = new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(0, 16) + "+05:30";
    const id = `${day}-wr-${slugify(draft.title || draft.hook)}`;
    const cat = ["CIBIL", "CARD", "LOAN", "BUDGET"].includes(draft.category) ? draft.category : "CARD";

    S.busy = `Saving ${sourceLabel} to Final Review queue...`;
    S.error = "";
    render();

    try {
      if (isVideo) {
        const reelPayload = {
          id,
          title: draft.title || draft.hook || "War Room Reel",
          hook: draft.hook || "",
          category: cat,
          series: draft.series || "Every Saving Counts",
          date: day,
          status: "script",
          recorded_at: null,
          format: draft.format || "reel",
          duration_sec: draft.duration_sec || 42,
          hook_type: draft.hook_type || "loss",
          net_math_summary: draft.net_math_summary || "",
          script_beats: draft.script_beats || [],
          caption: draft.caption || "",
          pinned_comment: draft.pinned_comment || "",
          poll: draft.poll || null,
          story_teaser: draft.story_teaser || null,
          remotion_brief: draft.remotion_brief || {
            template: "PastelUITemplate.tsx",
            avatar: "mascot-pixar",
            caption_style: "figma-blue-active-word",
            story_png_hook: draft.story_teaser?.headline || draft.hook || "",
          },
          why: draft.why || "",
          viral: draft.viral || "",
          sources: draft.sources || [],
          unverified_flags: draft.unverified_flags || [],
          review: reviewObj || null,
          created_by: `warroom (${sourceLabel})`,
          created_at: nowIso,
        };
        await gh(`contents/reels/${id}.json`, {
          method: "PUT",
          body: JSON.stringify({
            message: `warroom: add reel script ${id}`,
            content: b64e(JSON.stringify(reelPayload, null, 1) + "\n"),
            branch: cfg.branch,
          }),
        });
        await appendFeedEvent({
          at: nowIso,
          task: "War Room",
          kind: "reel",
          title: reelPayload.title,
          text: `${sourceLabel} reel script (${reelPayload.duration_sec}s) -> Reels tab`,
        });
        toast("Reel script 'Reels' tab mein save ho gayi! Final review & Remotion ke liye ready.");
      } else {
        const spec = sanitizeSpec(draft);
        const cap = String(draft.caption || "").trim() + "\n";
        const nativeRev = mapReviewToNative(reviewObj);
        const reviewField = {};
        if (reviewObj) {
          reviewField.warroom = reviewObj;
          if (/claude/i.test(reviewObj.reviewer || "")) reviewField.claude = nativeRev;
          else if (/gemini/i.test(reviewObj.reviewer || "")) reviewField.gemini = nativeRev;
          else reviewField.claude = nativeRev;
          if (reviewObj.verdict === "PASS") {
            reviewField.agent = {
              verdict: "PASS",
              why: [reviewObj.summary || `War Room strict review PASS (${reviewObj.overall_score}/10)`],
              at: nowIso,
            };
          }
        }
        const postJson = {
          id,
          title: spec.slides[0].title || draft.title || "War Room Draft",
          pillar: draft.pillar || (cat === "CARD" ? "CARDS" : cat === "LOAN" ? "LOANS" : cat),
          category: cat,
          hook_type: draft.hook_type || "loss",
          tags: ["War Room", draft.format === "static" ? "4:5 Post" : "Carousel"],
          why: draft.why || "",
          viral: draft.viral || "",
          sources: Array.isArray(draft.sources) ? draft.sources : [],
          series: draft.series || "Every Saving Counts",
          style: "brand",
          look: draft.look || "bold",
          source: `warroom/${sourceLabel.toLowerCase().replace(/\s+/g, "-")}`,
          created_at: nowIso,
          slides: [],
          needs_render: true,
          status: "draft",
          suggested_at: nextFreeSuggestedISO(),
          scheduled_at: null,
          shelf: "evergreen",
          expires_at: null,
          order: 0,
          ig_media_id: null,
          permalink: null,
          error: null,
          warroom: {
            source: sourceLabel,
            net_math_summary: draft.net_math_summary || "",
            pinned_comment: draft.pinned_comment || "",
            poll: draft.poll || null,
            story_teaser: draft.story_teaser || null,
            unverified_flags: draft.unverified_flags || [],
          },
          ...(Object.keys(reviewField).length ? { review: reviewField } : {}),
          history: [
            {
              at: nowIso,
              event: "draft",
              by: `warroom (${sourceLabel})`,
            },
          ],
        };

        await gh(`contents/posts/${id}/spec.json`, {
          method: "PUT",
          body: JSON.stringify({
            message: `warroom: spec ${id}`,
            content: b64e(JSON.stringify(spec, null, 1) + "\n"),
            branch: cfg.branch,
          }),
        });
        await gh(`contents/posts/${id}/caption.txt`, {
          method: "PUT",
          body: JSON.stringify({
            message: `warroom: caption ${id}`,
            content: b64e(cap),
            branch: cfg.branch,
          }),
        });
        await gh(`contents/posts/${id}/post.json`, {
          method: "PUT",
          body: JSON.stringify({
            message: `warroom: add draft ${id}`,
            content: b64e(JSON.stringify(postJson, null, 1) + "\n"),
            branch: cfg.branch,
          }),
        });
        await appendFeedEvent({
          at: nowIso,
          task: "War Room",
          kind: "post",
          title: postJson.title,
          post: id,
          text: `${sourceLabel} draft (${spec.slides.length} slides) -> Final Review queue`,
        });
        toast("Draft Final Review queue mein bhej diya! GitHub Action ~45 sec mein slides render kar dega.");
      }
      S.busy = "";
      await load();
    } catch (e) {
      S.busy = "";
      S.error = "Final Review save failed: " + e.message;
      render();
    }
  }

  async function saveInsightsNotes(rawText) {
    const { gh, b64e, toast, load, todayKey } = hs();
    const { cfg, warroomInsights } = hs().getState();
    if (!cfg.tok) {
      toast("Insights save karne ke liye Settings mein GitHub token daalo.");
      return;
    }
    const notes = rawText
      .split(/\r?\n/)
      .map((s) => s.replace(/^[-•*]\s*/, "").trim())
      .filter(Boolean);
    const payload = {
      updated_at: `${todayKey()}T${new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(11, 16)}+05:30`,
      notes,
    };
    try {
      await gh("contents/stats/warroom_insights.json", {
        method: "PUT",
        body: JSON.stringify({
          message: "warroom: update IG/YT insights notes",
          content: b64e(JSON.stringify(payload, null, 2) + "\n"),
          ...(warroomInsights && warroomInsights._sha ? { sha: warroomInsights._sha } : {}),
          branch: cfg.branch,
        }),
      });
      toast("IG/YT insights lessons save ho gaye — agle prompt mein auto-inject honge.");
      S.showInsightsEditor = false;
      await load();
    } catch (e) {
      toast("Save nahi hua: " + e.message);
    }
  }

  async function doGenerate() {
    if (!S.prompt.trim()) {
      S.error = "Pehle koi topic ya prompt likho (ya upar quick starter chip dabao).";
      render();
      return;
    }
    const { cfg, posts, reels, stats, ytA, advice, warroomInsights } = hs().getState();
    const existingTitles = [
      ...posts.map((p) => `[POST/${p.status}] ${p.title}`),
      ...reels.map((r) => `[REEL/${r.status}] ${r.title}`),
    ];
    S.busy = "Claude aur Gemini dono parallel mein draft bana rahe hain (~10-25 sec)...";
    S.error = "";
    S.mergedDraft = null;
    S.mergeNotes = [];
    S.reviews = { claude: {}, gemini: {}, merged: null };
    S.optIdx = 0;
    render();
    try {
      const res = await apiCall({
        action: "generate",
        prompt: S.prompt.trim(),
        format: S.format,
        category: S.category,
        count: S.count,
        includeInsights: S.includeInsights,
        existingTitles,
        insights: S.includeInsights ? { media: stats, yt_auto: ytA, advice, warroom_insights: warroomInsights } : null,
        claudeModel: cfg.clM || "",
        geminiModel: cfg.gemM || "",
      });
      S.previewMode = Boolean(res.previewMode);
      S.insightsUsed = res.insightsUsed || "";
      S.claudeRes = res.claude || null;
      S.geminiRes = res.gemini || null;
      S.claudeOpts = (res.claude && res.claude.data && res.claude.data.options) || [];
      S.geminiOpts = (res.gemini && res.gemini.data && res.gemini.data.options) || [];
      S.busy = "";
      render();
    } catch (e) {
      S.busy = "";
      S.error = e.message;
      render();
    }
  }

  async function doCrossReview(targetOnlyMerged) {
    const { cfg } = hs().getState();
    const cd = targetOnlyMerged ? S.mergedDraft : curDraft("claude");
    const gd = targetOnlyMerged ? null : curDraft("gemini");
    if (!cd && !gd) return;
    S.busy = targetOnlyMerged
      ? "Strict Finance Critic merged draft check kar raha hai..."
      : "Strict Cross-Review chal raha hai (Claude ↔ Gemini parallel)...";
    S.error = "";
    render();
    try {
      const res = await apiCall({
        action: "review",
        mode: S.reviewMode,
        claudeDraft: cd,
        geminiDraft: gd,
        claudeModel: cfg.clM || "",
        geminiModel: cfg.gemM || "",
      });
      if (targetOnlyMerged) {
        S.reviews.merged = res.claudeReview?.review || res.claudeReview || null;
      } else {
        if (res.claudeReview) S.reviews.claude[S.optIdx] = res.claudeReview.review || res.claudeReview;
        if (res.geminiReview) S.reviews.gemini[S.optIdx] = res.geminiReview.review || res.geminiReview;
      }
      S.busy = "";
      render();
    } catch (e) {
      S.busy = "";
      S.error = e.message;
      render();
    }
  }

  async function doAutoFix(provider) {
    const { cfg } = hs().getState();
    const isMerged = provider === "merged";
    const draft = isMerged ? S.mergedDraft : curDraft(provider);
    const review = isMerged ? S.reviews.merged : curReview(provider);
    if (!draft || !review) return;
    S.busy = `Auto-Fix chal raha hai (${provider.toUpperCase()} draft)...`;
    S.error = "";
    render();
    try {
      const res = await apiCall({
        action: "autofix",
        draft,
        review,
        provider: isMerged ? "claude" : provider,
        claudeModel: cfg.clM || "",
        geminiModel: cfg.gemM || "",
      });
      if (isMerged) {
        S.mergedDraft = res.draft;
        S.reviews.merged = null;
      } else if (provider === "claude") {
        S.claudeOpts[S.optIdx] = res.draft;
        delete S.reviews.claude[S.optIdx];
      } else {
        S.geminiOpts[S.optIdx] = res.draft;
        delete S.reviews.gemini[S.optIdx];
      }
      hs().toast(`Auto-Fix done (${res.fixedBy}). Ab dobara Cross-Review chala ke PASS verify karo!`);
      S.busy = "";
      render();
    } catch (e) {
      S.busy = "";
      S.error = e.message;
      render();
    }
  }

  async function doMerge() {
    const { cfg } = hs().getState();
    const cd = curDraft("claude");
    const gd = curDraft("gemini");
    if (!cd || !gd) return;
    S.busy = "Claude + Gemini ke best parts merge ho rahe hain...";
    S.error = "";
    render();
    try {
      const res = await apiCall({
        action: "merge",
        claudeDraft: cd,
        geminiDraft: gd,
        claudeReview: curReview("claude"),
        geminiReview: curReview("gemini"),
        claudeModel: cfg.clM || "",
        geminiModel: cfg.gemM || "",
      });
      S.mergedDraft = res.draft;
      S.mergeNotes = res.merge_notes || [];
      S.reviews.merged = null;
      S.busy = "";
      hs().toast("Merged draft taiyaar! Review karke Final Review queue mein bhej sakte ho.");
      render();
    } catch (e) {
      S.busy = "";
      S.error = e.message;
      render();
    }
  }

  function scoreCol(v) {
    return v == null ? "var(--line)" : v >= 8 ? "var(--grn)" : v >= 6.5 ? "var(--yel)" : "var(--red)";
  }

  function renderScorecard(review, providerKey) {
    const { esc } = hs();
    if (!review) return "";
    if (review.status === "error" || review.error) {
      return `<div class="msg err" style="margin-top:10px">Review error: ${esc(review.error)}</div>`;
    }
    const pass = review.verdict === "PASS";
    return `<div class="wr-score ${pass ? "is-pass" : "is-revise"}">
      <div class="wr-sc-head">
        <div>
          <span class="vd ${pass ? "pass" : "fix"}">${pass ? "✓ PASS (≥8/10 · Ready for Kapil)" : "⚠ REVISE CHAHIYE"}</span>
          <div class="small" style="margin-top:4px">Critic: ${esc(review.reviewer || "AI Critic")}</div>
        </div>
        <div class="wr-big" style="color:${scoreCol(review.overall_score)}">${Number(review.overall_score || 0).toFixed(1)}<small>/10</small></div>
      </div>
      ${CRIT_LABELS.map(([k, l]) => {
        const val = review.scores?.[k] ?? 0;
        return `<div class="wr-crit"><span>${esc(l)}</span><span class="cb"><i style="width:${val * 10}%;background:${scoreCol(val)}"></i></span><b>${val}</b></div>`;
      }).join("")}
      ${review.summary ? `<p class="small" style="margin:8px 0 4px;color:var(--ink)">${esc(review.summary)}</p>` : ""}
      ${(review.math_and_tc_flags || []).length ? `<div class="wr-flag"><b>Math / T&C Flags:</b><ul>${review.math_and_tc_flags.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      ${(review.blocking_issues || []).length ? `<div class="wr-block"><b>Blocking Issues:</b><ul>${review.blocking_issues.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      ${(review.concrete_fixes || []).length ? `<div class="small" style="margin-top:6px"><b>Concrete Fixes:</b><ul class="src">${review.concrete_fixes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      ${review.better_hook ? `<p class="small" style="margin-top:6px"><b>Stronger Hook:</b> ${esc(review.better_hook)}</p>` : ""}
      <div class="btns" style="margin-top:8px">
        <button class="${pass ? "" : "pri"}" data-wr-fix="${esc(providerKey)}" ${S.busy ? "disabled" : ""}>🛠 Auto-Fix Draft</button>
      </div>
    </div>`;
  }

  function renderDraftBody(draft, providerKey, label, statusObj, reviewObj) {
    const { esc, catChip } = hs();
    if (!draft) {
      const reason =
        statusObj?.status === "missing_key"
          ? `${label} API key set nahi hai (${label === "Claude" ? "ANTHROPIC_API_KEY" : "GEMINI_API_KEY"}). Single-provider mode mein doosra AI kaam kar raha hai.`
          : statusObj?.error || `Abhi ${label} draft generate nahi hua.`;
      return `<div class="wr-col">
        <div class="wr-col-head"><h3>${esc(label)}</h3><span class="chip s-skipped">${esc(statusObj?.status || "idle")}</span></div>
        <div class="msg warn" style="margin-top:10px">${esc(reason)}</div>
      </div>`;
    }

    const pollLen = (draft.poll?.question || "").length;
    const isVideo = Boolean(draft.script_beats && draft.script_beats.length);
    const reviewPass = reviewObj && reviewObj.verdict === "PASS";

    return `<div class="wr-col ${providerKey === "merged" ? "wr-merged" : ""}">
      <div class="wr-col-head">
        <div>
          <h3>${esc(label)} ${statusObj?.model ? `<span class="small" style="font-weight:400">(${esc(statusObj.model)})</span>` : ""}</h3>
          <div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            ${catChip(draft.category || "CARD")}
            <span class="chip s-draft">${esc(draft.format || S.format)}${draft.duration_sec ? ` · ${draft.duration_sec}s` : ""}</span>
            ${draft.option_label ? `<span class="small">${esc(draft.option_label)}</span>` : ""}
          </div>
        </div>
        ${reviewObj ? `<span class="vd ${reviewPass ? "pass" : "fix"}">${Number(reviewObj.overall_score || 0).toFixed(1)}/10</span>` : ""}
      </div>

      <div class="wr-sec">
        <div class="wr-lbl">⚡ Hook (First 3 sec / Cover)</div>
        <div class="wr-hook">${esc(draft.hook || draft.title)}</div>
        <div class="small" style="margin-top:4px">Title: <b>${esc(draft.title || "")}</b></div>
      </div>

      ${draft.net_math_summary ? `<div class="wr-sec wr-math"><div class="wr-lbl">🧮 NET Math (After Fee + 18% GST + Caps)</div><div>${esc(draft.net_math_summary)}</div></div>` : ""}

      ${(draft.unverified_flags || []).length ? `<div class="wr-flag"><b>Verify Before Posting:</b><ul>${draft.unverified_flags.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}

      <div class="wr-sec">
        <div class="wr-lbl">${isVideo ? `🎬 Full Script (${draft.duration_sec || 42}s · Pastel Light-UI + Pixar Boy)` : `🖼 Slide-by-Slide Outline (${(draft.slides || []).length} slides)`}</div>
        ${
          isVideo
            ? `<div class="wr-beats">${draft.script_beats
                .map(
                  (b) => `<div class="wr-beat">
                    <div class="wr-bt">${esc(b.time || "")}</div>
                    <div>
                      <div><b>VO:</b> ${esc(b.voiceover || "")}</div>
                      ${b.on_screen_text ? `<div class="small"><b>Figma Caption:</b> ${esc(b.on_screen_text)}</div>` : ""}
                      ${b.visual ? `<div class="small"><b>Visual:</b> ${esc(b.visual)}</div>` : ""}
                    </div>
                  </div>`
                )
                .join("")}</div>`
            : `<div class="wr-slides">${(draft.slides || [])
                .map(
                  (sl, idx) => `<div class="wr-sl">
                    <div class="small"><b>Slide ${idx + 1} · ${esc(String(sl.type || "").toUpperCase())}</b></div>
                    <div><b>${esc(sl.title || "")}</b> ${sl.big ? `<span class="chip s-approved">${esc(sl.big)}</span>` : ""}</div>
                    ${sl.sub ? `<div class="small">${esc(sl.sub)}</div>` : ""}
                    ${sl.body ? `<div class="small">${esc(sl.body)}</div>` : ""}
                    ${Array.isArray(sl.rows) ? `<div class="small">${sl.rows.map((r) => `${esc(r[0])}: <b>${esc(r[1])}</b>`).join(" · ")}</div>` : ""}
                    ${Array.isArray(sl.rules) ? `<ul class="src">${sl.rules.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : ""}
                    ${sl.hisaab ? `<div class="small"><b>Hisaab:</b> ${esc(sl.hisaab)}</div>` : ""}
                    ${sl.pro ? `<div class="small"><b>Pro:</b> ${esc(sl.pro)}</div>` : ""}
                  </div>`
                )
                .join("")}</div>`
        }
      </div>

      <div class="wr-sec">
        <div class="wr-lbl">💬 Short High-Comment Caption <button class="wr-mini" data-wr-copy="cap|${esc(providerKey)}">Copy</button></div>
        <pre class="wr-pre">${esc(draft.caption || "")}</pre>
      </div>

      <div class="two" style="margin-top:8px">
        <div class="wr-sec">
          <div class="wr-lbl">📌 Pinned Comment <button class="wr-mini" data-wr-copy="pin|${esc(providerKey)}">Copy</button></div>
          <div class="small" style="color:var(--ink)">${esc(draft.pinned_comment || "—")}</div>
        </div>
        <div class="wr-sec">
          <div class="wr-lbl">📊 Poll <span class="chip ${pollLen <= 60 ? "s-published" : "s-failed"}">${pollLen}/60</span></div>
          <div class="small" style="color:var(--ink)"><b>${esc(draft.poll?.question || "—")}</b></div>
          ${Array.isArray(draft.poll?.options) ? `<div class="small">${draft.poll.options.map((o, i) => `${String.fromCharCode(65 + i)}) ${esc(o)}`).join(" · ")}</div>` : ""}
        </div>
      </div>

      ${draft.story_teaser ? `<div class="wr-sec" style="margin-top:8px"><div class="wr-lbl">📱 9:16 Story Teaser</div><div class="small" style="color:var(--ink)"><b>${esc(draft.story_teaser.headline || "")}</b> · Sticker: ${esc(draft.story_teaser.sticker_idea || "")} · CTA: ${esc(draft.story_teaser.cta || "")}</div></div>` : ""}

      ${isVideo ? `<div class="btns" style="margin-top:8px"><button class="wr-mini" data-wr-copy="remotion|${esc(providerKey)}">📋 Copy Remotion Brief JSON</button></div>` : ""}

      ${renderScorecard(reviewObj, providerKey)}

      <div class="btns" style="margin-top:12px">
        <button class="ok" data-wr-approve="${esc(providerKey)}" ${S.busy ? "disabled" : ""}>✅ Approve ${esc(label)} → Final Review</button>
      </div>
    </div>`;
  }

  function render(container) {
    const el = container || document.getElementById("main");
    if (!el || (location.hash || "#today").slice(1) !== "warroom") return;
    const { esc } = hs();
    const { warroomInsights } = hs().getState();

    if (!S.health) {
      checkHealth();
    }

    const h = S.health;
    const statusBar = h
      ? h.unreachable
        ? `<div class="msg warn"><b>War Room Backend Offline / Not Connected:</b> ${esc(h.reason)}<br><span class="small">Vercel pe deploy karke Settings mein War Room API URL daalo, ya Mac pe <code>node scripts/dev_warroom.js</code> chalao.</span></div>`
        : `<div class="wr-status">
            <span class="chip ${h.providers?.claude ? "s-published" : "s-skipped"}">Claude: ${h.providers?.claude ? "Ready (" + esc(h.models?.claude) + ")" : "Key missing"}</span>
            <span class="chip ${h.providers?.gemini ? "s-published" : "s-skipped"}">Gemini: ${h.providers?.gemini ? "Ready (" + esc(h.models?.gemini) + ")" : "Key missing"}</span>
            <span class="chip ${h.brandContextLoaded ? "s-published" : "s-failed"}">BRAND_CONTEXT.md: ${h.brandContextLoaded ? "Loaded" : "Missing"}</span>
            <span class="chip ${h.authRequired ? "s-approved" : "s-skipped"}">${h.authRequired ? "🔒 Private Passcode Active" : "🔓 Open (Set WARROOM_ACCESS_KEY in Vercel)"}</span>
          </div>`
      : `<div class="small" style="margin-bottom:10px">War Room backend status check ho raha hai...</div>`;

    const lockGate = S.authLocked
      ? `<div class="msg warn">
          <b>🔒 Private War Room Unlock</b>
          <p class="small" style="margin:4px 0 8px">Sirf aapke liye protected hai. Vercel ka <code>WARROOM_ACCESS_KEY</code> passcode daalo (sirf isi browser mein save hoga).</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <input id="wrUnlockIn" type="password" placeholder="War Room Passcode" style="flex:1;min-width:200px">
            <button class="pri" id="wrUnlockBtn">Unlock</button>
          </div>
        </div>`
      : "";

    const notesText = (warroomInsights?.notes || []).join("\n");
    const maxOpts = Math.max(S.claudeOpts.length, S.geminiOpts.length);
    const hasBoth = Boolean(curDraft("claude") && curDraft("gemini"));
    const hasAny = Boolean(curDraft("claude") || curDraft("gemini"));

    el.innerHTML = `
      <div class="wr-wrap">
        <div class="wr-head">
          <div>
            <h2>⚔️ Dual-AI War Room <span class="small" style="font-weight:500">Claude + Gemini Side-by-Side</span></h2>
            <p class="small" style="margin:4px 0 0">Ek prompt → dono AI ek saath draft banayenge (shared <code>BRAND_CONTEXT.md</code> + dedupe + IG/YT insights) → Cross-Review ≥8/10 → seedhe Final Review queue mein.</p>
          </div>
        </div>

        ${statusBar}
        ${lockGate}
        ${S.previewMode ? `<div class="msg warn"><b>Preview Mode Active:</b> Live AI drafts ke liye Vercel Environment Variables (ya local <code>.env</code>) mein <code>ANTHROPIC_API_KEY</code> aur/ya <code>GEMINI_API_KEY</code> add karo.</div>` : ""}
        ${S.error ? `<div class="msg err">${esc(S.error)}</div>` : ""}

        <div class="wr-composer">
          <div class="wr-starters">
            <span class="small" style="align-self:center">Quick ideas:</span>
            ${STARTERS.map((st, i) => `<button type="button" class="wr-chip-btn" data-wr-starter="${i}">${esc(st.label)}</button>`).join("")}
          </div>

          <label>Single Topic / Prompt (Hinglish ya English mein likho)
            <textarea id="wrPrompt" rows="3" style="min-height:86px" placeholder="Jaise: HSBC Live+ + SBI Cashback couple stack for ₹45,000 monthly family spend — calculate NET savings after fees + 18% GST + caps">${esc(S.prompt)}</textarea>
          </label>

          <div class="wr-controls">
            <label>Format
              <select id="wrFormat">
                <option value="reel" ${S.format === "reel" ? "selected" : ""}>Reel (35–48s · Pastel Light-UI)</option>
                <option value="carousel" ${S.format === "carousel" ? "selected" : ""}>Carousel (4:5 · 6–8 slides)</option>
                <option value="static" ${S.format === "static" ? "selected" : ""}>4:5 Static Post (3–4 tight slides)</option>
                <option value="short" ${S.format === "short" ? "selected" : ""}>YouTube Short (35–48s)</option>
              </select>
            </label>
            <label>Category
              <select id="wrCat">
                <option value="AUTO" ${S.category === "AUTO" ? "selected" : ""}>Auto-detect</option>
                <option value="CARD" ${S.category === "CARD" ? "selected" : ""}>Credit Card</option>
                <option value="CIBIL" ${S.category === "CIBIL" ? "selected" : ""}>CIBIL Score</option>
                <option value="LOAN" ${S.category === "LOAN" ? "selected" : ""}>Loan / EMI</option>
                <option value="BUDGET" ${S.category === "BUDGET" ? "selected" : ""}>Budget / FD / Gold</option>
              </select>
            </label>
            <label>Options (Backlog Stock)
              <select id="wrCount">
                <option value="1" ${S.count === 1 ? "selected" : ""}>1 Option</option>
                <option value="2" ${S.count === 2 ? "selected" : ""}>2 Options (Recommended)</option>
                <option value="3" ${S.count === 3 ? "selected" : ""}>3 Options</option>
              </select>
            </label>
            <label style="justify-content:flex-end">
              <span style="display:flex;align-items:center;gap:8px;min-height:44px;color:var(--ink)">
                <input id="wrInsToggle" type="checkbox" style="width:18px;height:18px" ${S.includeInsights ? "checked" : ""}>
                Include Latest IG/YT Insights
              </span>
            </label>
          </div>

          <div class="btns" style="margin-top:10px;align-items:center">
            <button class="pri" id="wrGenBtn" ${S.busy ? "disabled" : ""}>🚀 Generate Claude + Gemini</button>
            <button type="button" id="wrInsEditBtn">${S.showInsightsEditor ? "Hide Insights Notes" : "📝 Edit IG/YT Insights Notes"}</button>
            ${S.busy ? `<span class="small" style="color:var(--blue);font-weight:600">⏳ ${esc(S.busy)}</span>` : ""}
          </div>

          ${
            S.showInsightsEditor
              ? `<div class="box" style="margin-top:12px">
                  <h3>Pinned IG & YT Insights Lessons (stats/warroom_insights.json)</h3>
                  <p class="small" style="margin:4px 0 8px">Har line ek lesson — ye automatically har War Room prompt mein inject hota hai (saath mein <code>stats/media.json</code>, <code>yt_auto.json</code>, aur <code>advice.json</code> bhi).</p>
                  <textarea id="wrInsBox" rows="4" style="min-height:96px">${esc(notesText)}</textarea>
                  <div class="btns" style="margin-top:8px"><button class="pri" id="wrInsSave">Save Insights to Repo</button></div>
                </div>`
              : ""
          }
        </div>

        ${
          hasAny
            ? `<div class="wr-toolbar">
                <div class="btns">
                  ${
                    maxOpts > 1
                      ? Array.from({ length: maxOpts }, (_, i) => `<button class="${S.optIdx === i ? "pri" : ""}" data-wr-opt="${i}">Option ${i + 1}</button>`).join("")
                      : ""
                  }
                </div>
                <div class="btns">
                  <select id="wrRevMode" style="width:auto;min-height:44px">
                    <option value="cross" ${S.reviewMode === "cross" ? "selected" : ""}>Cross-Review (Claude ↔ Gemini)</option>
                    <option value="strict" ${S.reviewMode === "strict" ? "selected" : ""}>Strict Finance Critic</option>
                  </select>
                  <button class="pri" id="wrRevBtn" ${S.busy ? "disabled" : ""}>⚖️ Run Strict AI Review</button>
                  ${hasBoth ? `<button id="wrMergeBtn" ${S.busy ? "disabled" : ""}>✨ Merge Best of Both</button>` : ""}
                </div>
              </div>

              ${
                S.mergedDraft
                  ? `<div style="margin-bottom:16px">
                      ${S.mergeNotes.length ? `<div class="msg rec"><b>Merged Best of Both:</b> ${S.mergeNotes.map(esc).join(" · ")}</div>` : ""}
                      <div class="btns" style="margin-bottom:8px"><button id="wrRevMergedBtn" ${S.busy ? "disabled" : ""}>⚖️ Run Strict Review on Merged Draft</button></div>
                      ${renderDraftBody(S.mergedDraft, "merged", "Merged Master Draft", { model: "Claude + Gemini" }, S.reviews.merged)}
                    </div>`
                  : ""
              }

              <div class="wr-grid">
                ${renderDraftBody(curDraft("claude"), "claude", "Claude", S.claudeRes, curReview("claude"))}
                ${renderDraftBody(curDraft("gemini"), "gemini", "Gemini", S.geminiRes, curReview("gemini"))}
              </div>`
            : ""
        }
      </div>
    `;

    wireEvents(el);
  }

  function wireEvents(el) {
    const pEl = el.querySelector("#wrPrompt");
    if (pEl) pEl.oninput = (e) => (S.prompt = e.target.value);
    const fEl = el.querySelector("#wrFormat");
    if (fEl) fEl.onchange = (e) => (S.format = e.target.value);
    const cEl = el.querySelector("#wrCat");
    if (cEl) cEl.onchange = (e) => (S.category = e.target.value);
    const nEl = el.querySelector("#wrCount");
    if (nEl) nEl.onchange = (e) => (S.count = Number(e.target.value) || 2);
    const tEl = el.querySelector("#wrInsToggle");
    if (tEl) tEl.onchange = (e) => (S.includeInsights = e.target.checked);
    const rmEl = el.querySelector("#wrRevMode");
    if (rmEl) rmEl.onchange = (e) => (S.reviewMode = e.target.value);

    const gBtn = el.querySelector("#wrGenBtn");
    if (gBtn) gBtn.onclick = doGenerate;
    const rBtn = el.querySelector("#wrRevBtn");
    if (rBtn) rBtn.onclick = () => doCrossReview(false);
    const rmBtn = el.querySelector("#wrRevMergedBtn");
    if (rmBtn) rmBtn.onclick = () => doCrossReview(true);
    const mBtn = el.querySelector("#wrMergeBtn");
    if (mBtn) mBtn.onclick = doMerge;

    const ieBtn = el.querySelector("#wrInsEditBtn");
    if (ieBtn)
      ieBtn.onclick = () => {
        S.showInsightsEditor = !S.showInsightsEditor;
        render();
      };
    const isBtn = el.querySelector("#wrInsSave");
    if (isBtn) isBtn.onclick = () => saveInsightsNotes(el.querySelector("#wrInsBox").value);

    const uBtn = el.querySelector("#wrUnlockBtn");
    if (uBtn) {
      uBtn.onclick = async () => {
        const val = (el.querySelector("#wrUnlockIn").value || "").trim();
        if (!val) return;
        hs().setWrKey(val);
        try {
          await apiCall({ action: "auth_check" });
          hs().toast("War Room unlocked!");
          render();
        } catch (e) {
          S.error = e.message;
          render();
        }
      };
    }

    el.querySelectorAll("[data-wr-starter]").forEach((btn) => {
      btn.onclick = () => {
        const st = STARTERS[Number(btn.dataset.wrStarter)];
        if (!st) return;
        S.prompt = st.prompt;
        S.format = st.format;
        S.category = st.category;
        render();
      };
    });

    el.querySelectorAll("[data-wr-opt]").forEach((btn) => {
      btn.onclick = () => {
        S.optIdx = Number(btn.dataset.wrOpt) || 0;
        render();
      };
    });

    el.querySelectorAll("[data-wr-fix]").forEach((btn) => {
      btn.onclick = () => doAutoFix(btn.dataset.wrFix);
    });

    el.querySelectorAll("[data-wr-approve]").forEach((btn) => {
      btn.onclick = () => {
        const key = btn.dataset.wrApprove;
        const draft = key === "merged" ? S.mergedDraft : curDraft(key);
        const rev = key === "merged" ? S.reviews.merged : curReview(key);
        const label = key === "merged" ? "Merged Master" : key === "claude" ? "Claude" : "Gemini";
        if (draft) sendToFinalReview(draft, label, rev);
      };
    });

    el.querySelectorAll("[data-wr-copy]").forEach((btn) => {
      btn.onclick = async () => {
        const [kind, key] = btn.dataset.wrCopy.split("|");
        const draft = key === "merged" ? S.mergedDraft : curDraft(key);
        if (!draft) return;
        let text = "";
        if (kind === "cap") text = draft.caption || "";
        else if (kind === "pin") text = draft.pinned_comment || "";
        else if (kind === "remotion") {
          text = JSON.stringify(
            {
              title: draft.title,
              hook: draft.hook,
              duration_sec: draft.duration_sec || 42,
              remotion_brief: draft.remotion_brief,
              script_beats: draft.script_beats,
              poll: draft.poll,
              story_teaser: draft.story_teaser,
            },
            null,
            2
          );
        }
        try {
          await navigator.clipboard.writeText(text);
          hs().toast("Copy ho gaya!");
        } catch {
          hs().toast("Clipboard access blocked.");
        }
      };
    });
  }

  window.WarRoom = { render, checkHealth };
})();
