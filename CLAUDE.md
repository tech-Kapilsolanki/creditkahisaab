# CLAUDE.md — Hisaab Studio (`@everysavingcounts`)

Before writing any content, script, carousel, reel, or code change in this repository, **always read [`BRAND_CONTEXT.md`](./BRAND_CONTEXT.md)** first. It is the single source of truth shared between Claude, Gemini/Antigravity, the Dual-AI War Room, and all automation scripts.

## Repository Map (Do Not Break Existing Schemas)
- `BRAND_CONTEXT.md` — Master brand rules, pillars, NET math rules, locked visual identity, and `/10` critic rubric.
- `docs/index.html` + `docs/warroom.js` — Hisaab Studio web panel (GitHub Pages + Vercel). All 10 existing tabs + War Room tab.
- `api/warroom.js` + `vercel.json` — Dual-AI War Room serverless API (Claude + Gemini parallel generate, cross-review, auto-fix, merge) with `WARROOM_ACCESS_KEY` auth.
- `posts/<id>/` — Native carousel/post drafts & published posts:
  - `post.json` (`status`: `draft|approved|published|failed|missed|skipped`, `category`: `CIBIL|CARD|LOAN|BUDGET`, `review.{claude,gemini,agent,warroom}`)
  - `spec.json` (rendered to `01.jpg..0N.jpg` via `engine/looks.py`)
  - `caption.txt`
- `reels/<id>.json` — Native Reel/Short script queue (`status`: `script|recorded|edited|posted` + optional War Room script/caption/poll/story/Remotion brief fields).
- `stats/` — `media.json` (IG), `account.json` (IG followers), `yt_auto.json` (YT), `youtube.json` (manual YPP), `advice.json` (AI post advice), `queue.json` (WIP cap), `warroom_insights.json` (manual/pinned insights injected into War Room).
- `scripts/` — Python automation (`gemini_review.py`, `apply_changes.py`, `improve.py`, `editor.py`, `insights.py`, `yt_insights.py`, `publish.py`, `build_index.py`, `add_post.py`, `add_reel.py`, `changes.py`).
- `.github/workflows/` — GitHub Actions for publishing, insights, Gemini review, auto-apply changes, draft slide auto-rendering, nightly editor, and `index.json` rebuild.

## Non-Negotiable Rules for Claude
1. Never auto-approve or auto-publish any post (`status` from generators/War Room must always be `"draft"` for posts and `"script"` for reels).
2. Always preserve existing `post.json` and `reels/*.json` fields when updating or adding metadata.
3. Never commit secrets, tokens, or `.env` files (this repository is public so Instagram API can fetch slide JPEGs).
4. Never reference the old `@creditkahisaab` handle in any user-facing content (`scripts/editor.py` lints against it).
5. Always verify NET savings (subtract annual fees + 18% GST + caps) and include the educational + 100% auto-pay disclaimer per `BRAND_CONTEXT.md`.
