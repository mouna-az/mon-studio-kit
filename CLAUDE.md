# Mon Studio kit: instructions for Claude

This folder sets up **Mon Studio**: a private page on the person's own claude.ai account that gives them 5 TikTok video ideas every morning, built from what's working right now for creators in their niche. It also has a content calendar, a pipeline, every post with its cover, a post audit (performance vs their typical post + caption check), stats, competitors and trends.

The person is probably **not technical**. Talk in plain English (or in the language they write in), short sentences, no code talk. Say what you're doing in one line before each long step.

- `studio/page/mon-studio.html`: the page (English). It is generic: everything personal comes from the db doc `meta/config`. Don't edit it for one person; change `meta/config` instead.
- `studio/fetch_thumbs.py`: downloads post covers + captions (`python3 -I studio/fetch_thumbs.py <handle> <id>…`).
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
- "add @x" → add `creators/x` (`active:true`), or tell them they can add it on the page under Competitors.
- "it doesn't work": read `meta/status.error` and the last `studio/data/run-*.json`, explain in one line, fix, rerun.

## Rules
- Their page stays **private** (owner-only writes). This server can't share it; if they want to share it, they do it from claude.ai.
- Never type a password or sign in for them. If TikTok shows a login wall or a captcha, stop and tell them; never try to get around it.
- Refuse non-essential cookies on banners.
- Only read public TikTok pages, at a human pace. Never post, like, comment or follow on their behalf.
- Ideas borrow the *mechanism* of a winning video, never its wording, layout or brand.
- When they give lasting feedback ("never talking to camera", "more carousels"), save it in `meta/config` (`avoid`, or a `notes` field) so every morning follows it.
