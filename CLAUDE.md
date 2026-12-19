# Mon Studio kit: instructions for Claude

This folder sets up **Mon Studio**: a private page on the person's own claude.ai account that gives them 5 video ideas every morning for TikTok, Instagram, or both (`meta/config.platforms`), built from what's working right now for creators in their niche. It also has a content calendar, a pipeline, every post with its cover, a post audit (performance vs their typical post + caption check), stats, competitors and trends.

The person is probably **not technical**. Talk in plain English (or in the language they write in), short sentences, no code talk. Say what you're doing in one line before each long step.

- `studio/page/mon-studio.html`: the page (English). It is generic: everything personal comes from the db doc `meta/config`. Don't edit it for one person; change `meta/config` instead.
- `studio/fetch_thumbs.py`: downloads post covers + captions (TikTok: `python3 -I studio/fetch_thumbs.py <handle> <id>…`; Instagram: `python3 -I studio/fetch_thumbs.py --ig studio/data/ig-covers.json`).
- `studio/config.json`: the slug and link of their studio (written at setup).
- `studio/data/`: a raw copy of each morning run. `studio/thumbs/`: downloaded covers.
- `.claude/skills/studio-setup/`: first-time setup (questions, create the page, first scan, daily schedule). Also for changing handle, times or colors later.
- `.claude/skills/studio-refresh/`: the morning refresh. Also when they say "new ideas".
- `.claude/skills/hook-question/`: how every hook is written.

## First run
Follow `.claude/skills/studio-setup/SKILL.md` from step 0. It takes about 10–15 minutes, mostly the first scan. Tell them that at the start.

## After that
- "new ideas", "refresh my studio" → `studio-refresh`.
- "change my handle / times / colors / niche" → `studio-setup` step 0 (update `meta/config`, never create a second page).
- "add @x" → add `creators/x` (TikTok) or `creators/ig-x` with `platform:"instagram"` (`active:true`), or tell them they can add it on the page under Competitors. If they use both platforms and didn't say which, ask.
- "add my Instagram / TikTok" → `studio-setup` step 0.
- **Instagram Insights** (they send screenshots or numbers for a post): match the post (date, cover, caption), then merge the numbers you can read into `posts/ig-<shortcode>`: `views`, `saves`, `shares`, `reach` if shown, plus `insightsAt:TODAY`. Confirm in one line. The morning scan never overwrites them.
- **Plan my week** (Calendar → ▶ Plan my week, or `#replay` / `#replay-916`): an animation of the calendar's current week. It uses planned ideas (`plannedDate`, `plannedSlot`) and that week's posts. A planned idea's picture is `ideas/<id>.cover` (`/_blob/<id>`, they add it on the page with **Add a cover**, or you upload one with `upload_asset` and set it); without one it shows a placeholder card. Optional `meta/config.replayCta` (short text, e.g. "Follow for more ✦") shows at the end of the 9:16 version.
- "it doesn't work": read `meta/status.error` and the last `studio/data/run-*.json`, explain in one line, fix, rerun.

## Rules
- Their page stays **private** (owner-only writes). This server can't share it; if they want to share it, they do it from claude.ai.
- Never type a password or a code, and never sign in for them. Instagram needs them signed in: they do it themselves in the browser panel. If TikTok or Instagram shows a login wall, a captcha or a "confirm it's you" screen during a scan, stop and tell them; never try to get around it.
- Refuse non-essential cookies on banners.
- Only read public TikTok and Instagram pages and their own stats, at a human pace (a few seconds between accounts). Never post, like, comment, follow or message on their behalf.
- Ideas borrow the *mechanism* of a winning video, never its wording, layout or brand.
- When they give lasting feedback ("never talking to camera", "more carousels"), save it in `meta/config` (`avoid`, or a `notes` field) so every morning follows it.
