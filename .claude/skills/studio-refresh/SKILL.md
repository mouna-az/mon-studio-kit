---
name: studio-refresh
description: Morning refresh of the person's "Mon Studio" page: read their TikTok stats, scan the creators they watch for winning videos, write 5 new ideas with hooks and scripts, refresh trends, and rewrite the stats report every day. Use when the daily scheduled task runs, or when they say "new ideas", "refresh my studio", "update my studio".
---

# Studio refresh

**Where things are:** the artifact slug is in `studio/config.json` (`slug`). Everything about the person is in the db doc `meta/config`: `handle`, `videoLanguage`, `timezone`, `niche`, `topics`, `series`, `slots`, `extraSlots`, `avoid`, `discoveryTags`. If `slug` is empty, run the `studio-setup` skill instead.

Never republish the page from this routine: only write data, with `mcp__claude-artifacts__db_list` / `db_get` / `db_write` (≤ 50 ops per call, one call at a time, `ifVersion` on every doc that already exists, 2 s pause after a big call).

Run every step even if one fails; record failures in `meta/status.error`. This usually runs unattended: **ask no questions**.

## 0. Read current state
`db_get meta/config` and `db_list` on `creators`, `winners` (limit 300), `ideas` (limit 300), `posts`, `trends`, `meta`. Keep each doc's `version`. `TODAY` = today's date in `timezone` (YYYY-MM-DD). `MONDAY` = today is a Monday, or the `trends` collection is empty, or `meta/report` doesn't exist yet.

## 1. Their stats → `posts`, `snapshots`
Use the built-in browser (`mcp__Claude_Browser__*`; if unavailable, Claude in Chrome). Navigate to `https://www.tiktok.com/@<handle>`, then run in the page (replace `HANDLE`):

```js
const HANDLE='HANDLE';
await new Promise(r=>setTimeout(r,2500));
for(let i=0;i<3;i++){scrollTo(0,document.body.scrollHeight);await new Promise(r=>setTimeout(r,2000));}
const ids=[...document.querySelectorAll('[data-e2e="user-post-item"] a')].map(a=>a.href.split('/').pop());
const prof={followers:document.querySelector('[data-e2e="followers-count"]')?.textContent,following:document.querySelector('[data-e2e="following-count"]')?.textContent,likes:document.querySelector('[data-e2e="likes-count"]')?.textContent};
const out=[];for(const id of ids.slice(0,40)){try{const html=await (await fetch('https://www.tiktok.com/@'+HANDLE+'/video/'+id)).text();
const d=JSON.parse(html.match(/<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>([\s\S]*?)<\/script>/)[1]);
const it=d.__DEFAULT_SCOPE__['webapp.video-detail'].itemInfo.itemStruct;const s=it.statsV2||it.stats;
out.push({id,type:it.imagePost?'carousel':'video',slides:it.imagePost?.images?.length,durationSec:it.video?.duration,postedAt:new Date(it.createTime*1000).toISOString(),views:+s.playCount,likes:+s.diggCount,comments:+s.commentCount,shares:+s.shareCount,saves:+s.collectCount,desc:(it.desc||'').slice(0,200)})}catch(e){out.push({id,err:String(e)})}}
({prof,out})
```
(Photo posts don't server-render: always fetch the `/video/<id>` URL.) If the grid is empty, take a screenshot: a cookie banner may hide it (refuse non-essential cookies), or the account is private (then skip to step 2 and note it in `meta/status.error`).

Upsert each into `posts/<id>`: `{id,url,type,slides,durationSec,postedAt,cover,series,niche,views,likes,comments,shares,saves,updated:TODAY}`.
- For NEW posts: `cover` = a short title (≤ 6 words) from the caption or first slide; `series` = the matching name from `meta/config.series`, else `"—"`; `niche` = `true` if it's about their niche topics, `false` for off-topic posts (holidays, random life posts). Existing posts keep `cover/series/niche`.
- Write `snapshots/<TODAY>` = `{date,followers,following,totalLikes,posts}` (convert "1.2K" → 1200, "3,4 M" → 3400000).

**Covers + captions** (the page's Posts grid, Calendar and Post audit use them). For every post with no `thumb` yet (all of them on day one):
1. From the kit folder: `python3 -I studio/fetch_thumbs.py <handle> <id> [<id> …]`. It saves a small JPEG per post in `studio/thumbs/` and writes `{caption, hashtags, durationSec, slides}` to `studio/thumbs/meta.json`.
2. `upload_asset` on their artifact (slug in `studio/config.json`) with those JPEGs, ≤ 25 per call, `name: "<id>.jpg"`.
3. In the same `posts/<id>` write add `thumb:"/_blob/<opaque_id>"` (from the upload result), `caption` (full text, trimmed) and `hashtags` (names without #).
Also refresh `caption`/`hashtags` from `desc` on posts that already have a thumb, in case they edited a caption. If a cover fails, leave `thumb` out and mention it in `meta/status.error`: the page shows a placeholder. If Python isn't available, skip covers but still write `caption`/`hashtags` from `desc`.
When a `planifie` idea matches a new post (same day, same format, similar title), set the idea's `status:"publie"` and `postId:"<post id>"`.

## 2. Creators they watch → `creators`, `winners`
For each `creators` doc with `active:true`: navigate to `https://www.tiktok.com/@<handle>` and run:

```js
await new Promise(r=>setTimeout(r,2500));
for(let i=0;i<3;i++){scrollTo(0,document.body.scrollHeight);await new Promise(r=>setTimeout(r,2000));}
const p=x=>{if(!x)return 0;x=x.trim();const n=parseFloat(x.replace(',','.'));return /M/i.test(x)?n*1e6:/K/i.test(x)?n*1e3:n};
const items=[...document.querySelectorAll('[data-e2e="user-post-item"]')].map(el=>({url:el.querySelector('a')?.href,views:p(el.querySelector('[data-e2e="video-views"]')?.textContent)}));
const vs=items.map(i=>i.views).sort((a,b)=>a-b);const med=vs[Math.floor(vs.length/2)]||1;
const top=items.map(i=>({...i,x:i.views/med})).filter(i=>i.x>=5).sort((a,b)=>b.x-a.x).slice(0,6);
for(const t of top){try{const h=await (await fetch(t.url.replace('/photo/','/video/'))).text();const d=JSON.parse(h.match(/<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>([\s\S]*?)<\/script>/)[1]);const it=d.__DEFAULT_SCOPE__['webapp.video-detail'].itemInfo.itemStruct;const s=it.statsV2||it.stats;Object.assign(t,{id:it.id,format:it.imagePost?'carousel':'video',durationSec:it.video?.duration,saves:+s.collectCount,shares:+s.shareCount,postedAt:new Date(it.createTime*1000).toISOString(),caption:(it.desc||'').slice(0,220)})}catch(e){}}
({followers:document.querySelector('[data-e2e="followers-count"]')?.textContent,n:items.length,median:med,top})
```
- Profile doesn't exist (0 items and a "couldn't find this account" message): `creators/<h>` → `note:"Account not found on TikTok"`, `active:false`.
- Update `creators/<handle>`: `followers, median, lastScanned:TODAY`.
- Upsert `winners/<videoId>`: `{handle,url,views,x,saves,shares,format,durationSec,postedAt,caption,hook,lesson,foundAt:TODAY}`. Only videos from the last 60 days (keep existing docs). `hook` = the opening line, short, in the creator's own language; `lesson` = one short English sentence on *why* it worked (e.g. "A list + “save it” = thousands of saves").
- If no creator gives a winner (≥ 5× their median), lower the bar to 3× for this run.
- **On MONDAY only, discovery:** visit `https://www.tiktok.com/tag/<tag>` for each `discoveryTags` entry. Patch `fetch`/`XMLHttpRequest` to capture `item_list` responses, scroll 6×, rank authors by `views / max(followers,1000)` on posts < 60 days. Add at most 2 new creators in their niche and language (5K–500K followers) as `{handle, active:false, suggested:true, note:"<why, one line>"}`. They tick them on the page if they like them.

## 3. Ideas → `ideas` (5 per run)
Write **5 new ideas**, status `new`, id `YYYYMMDD-n`. Mostly from this run's fresh winners (highest `x` first), at most 1 from `trends`, and 1 that tries a format they haven't posted yet (look at `posts.type` / durations). Never two ideas from the same winner.

```json
{"title":"…","hook":"…","altHooks":["…","…"],"format":"carousel|video","slides":7,"durationSec":35,
 "videoFormat":"Talking to camera | Screen recording + voiceover | Desk POV + voiceover | Text on screen + b-roll | Try with me",
 "script":["0-3 s: …","…"],"onScreen":"…","cta":"…?","hashtags":["#…"],
 "series":"<a series name from meta/config, or —>","why":"…",
 "inspiredBy":{"winnerId":"…","handle":"…","url":"https://…","x":18},
 "status":"new","createdAt":"<ISO now>"}
```
(For carousels, `script` lines are "Slide 1: …"; drop `durationSec`/`videoFormat`.)

Writing rules:
- **Language:** hooks, scripts, on-screen text and captions in the language of their videos (`meta/config.videoLanguage`, default English); `title` and `why` in English (the studio language).
- **Their niche only:** every idea is about one of `topics`. Respect `avoid` strictly (e.g. "no talking to camera" → no talking-head formats).
- **Never copy the creator's wording or layout.** Take the mechanism (list + "save it", "1, 2 or 3?" question, numbered series, quiz, comment keyword, before/after, myth vs fact) and apply it to their topics.
- **Short:** 4–7 script lines, no paragraphs.
- **Hook = an open question** the video answers, ≤ 12 words: follow `.claude/skills/hook-question/SKILL.md` for `hook` and the 2 `altHooks`.
- **Caption question gives a choice** ("Which one is you: 1, 2 or 3?", "Team A or team B?"): easy to answer = more comments.
- **Sounds human:** no em dashes (—), no "discover, incredible, revolutionary, ultimate, game changer, boost, unlock, dive into, elevate, journey, delve", no ALL CAPS, at most one emoji per line. Read each hook out loud in your head: would a real person say it?
- Read every `pas_pour_moi` idea and its `reason`: don't propose that angle or format again ("Too hard to film" → simpler formats; "Off my niche" → stay closer to `topics`).
- Skip anything already in `ideas` with the same angle.
- Leave older `new` ideas in place; if more than 15 are `new`, set the oldest extras to `status:"archive"`.

## 4. Trends (MONDAY only)
One web search (extended if available) for TikTok trends this month in their country and niche. Write 4–6 `trends/<slug>`: `{name, what, myVersion, verdict:"fits|adapt|skip", source, updated:TODAY}`. `myVersion` = how *they* could do it, one line. Delete trends older than 30 days.

## 5. Report (EVERY run) → `meta/report`
Rewrite it completely each run so the stats page never shows old results: `{updated:TODAY, week, working:[…], notWorking:[…], keep:[…], improve:[…], test:[…]}`: 2–4 short English bullets each, **each citing a current number** (never reuse an old bullet without re-checking it), computed from `posts` and `snapshots` (followers gained, total views vs the next goal) and `posts` (views, save rate = saves/views, comments, shares; which posting times and formats did best at 48 h). With fewer than 3 posts, say so kindly and give starter advice instead.

## 6. Status
Write `meta/status` = `{lastRun:<ISO>, ideasAdded:n, winnersAdded:n, creatorsScanned:n, error:null | "short English message"}`. If `meta/report.updated` is not TODAY, say so in `error`.
Also save a raw copy of what you read and wrote to `studio/data/run-<TODAY>.json`.

When run by hand (not by the schedule), end with one line: how many ideas, the best one's hook, and the page link.
