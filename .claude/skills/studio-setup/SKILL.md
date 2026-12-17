---
name: studio-setup
description: First-time setup of "Mon Studio", the person's own TikTok idea studio on claude.ai. Asks for their TikTok handle and niche, creates their private studio page, fills it with a first scan (ideas, stats, post covers) and schedules the daily morning refresh. Use on first run, when they paste the PROMPT.md message, or say "set up my studio", "create my studio", "change my handle / niche / posting times / colors".
---

# Studio setup (onboarding)

The person is probably **not technical**. Write in plain English, short sentences, no code talk. Say in one line what you're doing before each long step. Never type a password, never sign in for them.

Result at the end: a private page on **their** claude.ai account (it opens on their phone too), full on day one, refreshed every morning by their Claude desktop app.

## 0. Already set up?
Read `studio/config.json`. If `slug` is filled, the studio exists: don't create a new one. Ask what they want to change (handle, niche, times, colors), update `meta/config` with `db_write` (merge, with `ifVersion` from `db_get`), save the file, done.

## 1. Check the tools (silently)
- **Artifacts:** the `mcp__claude-artifacts__*` tools (`publish_files` or `publish_version`, `declare_capabilities`, `db_write`, `upload_asset`…). If they're missing: "To create your page, Claude needs to be able to make artifacts. Update the Claude app, open this folder in the Code tab, then tell me 'set up my studio' again." Stop there.
- **Browser:** the built-in browser (`mcp__Claude_Browser__*`), else Claude in Chrome (`mcp__claude-in-chrome__*`). Needed to read TikTok. If neither: explain they can turn on Claude in Chrome, and continue without stats (ideas still work from web search).
- **Python 3:** `python3 --version`. Needed for post covers (`studio/fetch_thumbs.py`). On a Mac it's usually there; if missing, skip covers (the page shows placeholders) and tell them in one line.
- **Scheduled tasks:** `mcp__scheduled-tasks__create_scheduled_task`. If missing, they'll say "new ideas" each morning instead.

## 2. Ask (one short message)
Send this, with the examples:

> To set up your studio, I need 6 quick answers:
> 1. Your **TikTok handle** (e.g. @myaccount)
> 2. Your **niche** in a few words and **3 topics** you talk about (e.g. "student productivity: revision, organisation, motivation")
> 3. The **language** of your videos (English, French, both…)
> 4. **When you post** (e.g. "every day at 6pm", "Mon/Wed/Fri at 12:30") and your **series** if you have any (e.g. "30 days to…")
> 5. **3 to 5 creators** you like in your niche (or I'll find them for you)
> 6. What you **don't want to do** (e.g. no talking to camera, no dancing, no personal life)
> Bonus: a name for your studio and 2–3 colors if you want to change the pastel look.

Wait for the answers. Fill gaps with sensible defaults (studio name "Mon Studio", time "18:00", English) and say which defaults you used.

## 3. Check the account
Open `https://www.tiktok.com/@<handle>` in the browser. Read followers, likes and the last few posts (the stats script from `studio-refresh` step 1). Show it back in one line: "I found @x: 1,240 followers, 38 videos, the latest on Dec 3. Is that you?" If the page says the account doesn't exist, ask for the handle again. A private account: say stats will stay empty, ideas will still come.

## 4. Create the page
1. Call `mcp__claude-artifacts__guide` with topic `pages` once (rules for publishing).
2. `publish_files` (or `publish_version` with the file's content) → **new** artifact, file `studio/page/mon-studio.html` as `index.html`, title = their studio name, icon `lightbulb`. Don't change the page.
3. `read_declaration` on the new slug, then `declare_capabilities` with
   `{"db":{"rules":[{"path":"","read":"view","write":"owner"}]},"assets":{}}`
   - `db`: their data, owner-only writes (only they can change it, even if they share the link).
   - `assets`: the post covers shown in Posts, Calendar and Post audit.
   The publish result may warn that the page uses `db` without declaring it: that's expected, this kit's page needs it and the person asked for their studio, so declare it.
4. Save to `studio/config.json`: `slug`, `url`, `handle`, `createdAt`.

## 5. Write the config and creators
`db_write` (no `ifVersion`: new docs):
- `meta/config`:
```json
{"handle":"myaccount","studioName":"Mon Studio","videoLanguage":"en","timezone":"Europe/London",
 "niche":"student productivity","topics":["revision","organisation","motivation"],
 "series":[{"name":"30 days to…","color":"#E58DA6"}],
 "slots":["18:00"],"extraSlots":{"6":["10:00"]},
 "avoid":["talking to camera"],"refreshHour":7,"colors":{},
 "discoveryTags":["studytok","productivity","studytips","motivation"]}
```
  - The page is in English. `videoLanguage` = the language of their videos (`en`, `fr`, `es`…): hooks, scripts and captions are written in it.
  - `timezone`: their IANA zone (from their city, or the computer's zone).
  - `slots`: posting times every day. `extraSlots`: extra times per weekday, `"0"` = Monday … `"6"` = Sunday. If they post only some days, put the times on those days in `extraSlots` and leave `slots` as their main time.
  - `series` colors: pick from the page palette (`#E58DA6` rose, `#E9BE45` honey, `#9BA27A` sage) unless they gave colors.
  - `colors` (optional look): CSS variables to override, hex values only, e.g. `{"--rose":"#7A5CFA","--blush":"#E5DDFF","--butter":"#FFE9A8","--khaki":"#2B2540","--cream":"#FBF8FF"}`. Leave `{}` for the default pastel look.
  - `discoveryTags`: 4–6 TikTok hashtags of their niche, without `#`, in the language(s) of their niche.
- `creators/<handle>` for each creator they named: `{handle, active:true, addedAt, addedFrom:"setup"}` (lowercase, no @).
- If they named none: open `https://www.tiktok.com/tag/<tag>` for 2–3 of the `discoveryTags` and pick 3–5 accounts in their niche, 5K–500K followers, same language. Add them as `active:true` with a `note` saying why (one short line).

## 6. First scan
Run the `studio-refresh` skill now, fully (including trends and covers for all their posts: it's day one). It takes a few minutes: say so. Then send the link: "Your studio is ready: <url>. Open it on your phone too, signed in to claude.ai."

## 7. Every morning
Create the scheduled task:
- `taskId`: `mon-studio-refresh`, title "Mon Studio: morning ideas", `cronExpression`: `0 <refreshHour> * * *`.
- `prompt` (self-contained): "Open the folder <absolute path of this kit> and follow `.claude/skills/studio-refresh/SKILL.md` to refresh my Mon Studio (slug in `studio/config.json`). Run every step, ask me nothing, record problems in meta/status."
Then tell them in plain words: "Every morning at 7:00 your studio fills itself, as long as the Claude app is open and the computer is on. Otherwise it does it as soon as you open the app. You can also tell me 'new ideas' any time."

## 8. How to use it (short message to end)
- **Today's ideas**: 5 ideas a day. "Approve this idea" sends it to your Pipeline. "Not for me" + a reason, and I stop suggesting that kind of idea.
- **Pipeline**: pick a day and a time on an approved idea and it shows up in the **Calendar**. Click "Posted ✓" once it's live.
- **Calendar**: your month at a glance, with your real posts (and their covers) and your planned ideas. Overdue ones are flagged.
- **Posts**: every post with its cover. Open one to see how it did vs your typical post, and a caption check (call to action, opening line, comment question, hashtags).
- **Competitors**: add a TikTok handle, it gets studied at the next update.
- **My stats**: views, followers, save rate, and a short review after every update.
- To change anything later (handle, times, colors): just tell Claude in this folder.
