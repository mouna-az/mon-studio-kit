---
name: studio-refresh
description: Morning refresh of the person's "Mon Studio" page: read their TikTok and/or Instagram stats, scan the creators they watch for winning videos, write 5 new ideas with hooks and scripts, refresh trends, and rewrite the stats report every day. Use when the daily scheduled task runs, or when they say "new ideas", "refresh my studio", "update my studio".
---

# Studio refresh

**Where things are:** the artifact slug is in `studio/config.json` (`slug`). Everything about the person is in the db doc `meta/config`: `platforms` (`["tiktok"]` if missing), `handle` (TikTok), `igHandle` (Instagram), `videoLanguage`, `timezone`, `niche`, `topics`, `series`, `slots`, `extraSlots`, `avoid`, `discoveryTags`. If `slug` is empty, run the `studio-setup` skill instead.

Never republish the page from this routine: only write data, with `mcp__claude-artifacts__db_list` / `db_get` / `db_write` (≤ 50 ops per call, one call at a time, `ifVersion` on every doc that already exists, 2 s pause after a big call).

Run every step even if one fails; record failures in `meta/status.error`. This usually runs unattended: **ask no questions**.

## 0. Read current state
`db_get meta/config` and `db_list` on `creators`, `winners` (limit 300), `ideas` (limit 300), `posts`, `trends`, `meta`. Keep each doc's `version`. `TODAY` = today's date in `timezone` (YYYY-MM-DD). `MONDAY` = today is a Monday, or the `trends` collection is empty, or `meta/report` doesn't exist yet.

**Platforms.** Do every TikTok part only if `platforms` has `"tiktok"`, every Instagram part only if it has `"instagram"`. Docs without a `platform` field are TikTok. Instagram docs carry `platform:"instagram"` and their ids start with `ig-` (`posts/ig-<shortcode>`, `winners/ig-<shortcode>`, `creators/ig-<handle>`), so the two never clash.

## 1. Their stats → `posts`, `snapshots`
Use the built-in browser (`mcp__Claude_Browser__*`; if unavailable, Claude in Chrome).

### 1A. TikTok
Navigate to `https://www.tiktok.com/@<handle>`, then run in the page (replace `HANDLE`):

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
- Write `snapshots/<TODAY>` = `{date,followers,following,totalLikes,posts}` (convert "1.2K" → 1200, "3,4 M" → 3400000). If Instagram also runs, the same doc gets an `ig` field (step 1B): merge, don't overwrite.

**Covers + captions** (the page's Posts grid, Calendar and Post audit use them). For every post with no `thumb` yet (all of them on day one):
1. From the kit folder: `python3 -I studio/fetch_thumbs.py <handle> <id> [<id> …]`. It saves a small JPEG per post in `studio/thumbs/` and writes `{caption, hashtags, durationSec, slides}` to `studio/thumbs/meta.json`.
2. `upload_asset` on their artifact (slug in `studio/config.json`) with those JPEGs, ≤ 25 per call, `name: "<id>.jpg"`.
3. In the same `posts/<id>` write add `thumb:"/_blob/<opaque_id>"` (from the upload result), `caption` (full text, trimmed) and `hashtags` (names without #).
Also refresh `caption`/`hashtags` from `desc` on posts that already have a thumb, in case they edited a caption. If a cover fails, leave `thumb` out and mention it in `meta/status.error`: the page shows a placeholder. If Python isn't available, skip covers but still write `caption`/`hashtags` from `desc`.
### 1B. Instagram
Instagram shows no likes or views to logged-out visitors, so this reads **their own signed-in session** in the browser (Instagram's old data addresses no longer answer, even signed in). Never type a password or a code.
1. Navigate (a real page load) to `https://www.instagram.com/` and wait 3 s. Refuse non-essential cookies if a banner shows.
2. Run this script in the page, replacing `HANDLE` (`ME=true` for their own account). It opens the profile **inside** Instagram (so the page loads its own data and the script listens to it), scrolls to read up to 40 posts, then opens the Reels tab to read Reel views from the grid. Takes about 20 s.

```js
await (async()=>{
const H='HANDLE', ME=true, N=ME?40:24;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
if(!/(^|;\s*)ds_user_id=/.test(document.cookie)) return {needLogin:true};
// listen to what Instagram's own page loads (works only after a full page load of instagram.com)
window.__G=window.__G||[];
if(!window.__igHook){ window.__igHook=1;
 const of=window.fetch; window.fetch=async function(...a){ const r=await of.apply(this,a); try{ const u=String(a[0]&&a[0].url||a[0]); if(/graphql/.test(u)) r.clone().text().then(t=>__G.push(t)).catch(()=>{}); }catch(e){} return r; };
 const oo=XMLHttpRequest.prototype.open, os=XMLHttpRequest.prototype.send;
 XMLHttpRequest.prototype.open=function(m,u){ this.__u=String(u); return oo.apply(this,arguments); };
 XMLHttpRequest.prototype.send=function(){ this.addEventListener('load',()=>{ try{ if(/graphql/.test(this.__u)) __G.push(this.responseText); }catch(e){} }); return os.apply(this,arguments); }; }
const J=t=>{ try{ return JSON.parse(t.replace(/^for \(;;\);/,'')).data||null; }catch(e){ return null; } };
const go=async path=>{ history.pushState({},'',path); dispatchEvent(new PopStateEvent('popstate',{state:{}})); await wait(5000); };
const start=__G.length;
await go('/'+H+'/');
if(/Sorry, this page|Page introuvable|isn.t available|n.est pas disponible/i.test(document.body.innerText)) return {notFound:true};
if(/challenge|accounts\/login|suspended/.test(location.pathname)) return {blocked:location.pathname};
const posts=new Map();
const pick=m=>{const c=m.carousel_media?.[0]||m, vid=m.media_type===2;
 return {id:'ig-'+m.code,url:'https://www.instagram.com/'+(m.product_type==='clips'?'reel':'p')+'/'+m.code+'/',type:vid?'video':m.media_type===8?'carousel':'photo',slides:m.carousel_media_count||null,
  durationSec:vid?Math.round(m.video_duration||0)||null:null,postedAt:m.taken_at?new Date(m.taken_at*1000).toISOString():null,
  views:m.play_count??m.ig_play_count??m.view_count??null,likes:m.like_count??null,comments:m.comment_count??null,
  shares:m.reshare_count??null,saves:m.save_count??null,caption:(m.caption?.text||'').slice(0,2200),
  thumbUrl:c.image_versions2?.candidates?.[0]?.url||m.display_uri||null}};
const read=()=>{ for(const d of __G.slice(start).map(J)){ const tl=d&&d.xdt_api__v1__feed__user_timeline_graphql_connection; if(!tl) continue;
  for(const e of tl.edges||[]){ const m=e.node; if(m&&m.code&&(m.user?.username||H).toLowerCase()===H.toLowerCase()&&!posts.has(m.code)) posts.set(m.code,pick(m)); } } };
read();
for(let i=0;i<6&&posts.size<N;i++){ const n=posts.size; scrollTo(0,document.body.scrollHeight); await wait(2500); read(); if(posts.size===n&&i>0) break; }
const u=__G.slice(start).map(J).map(d=>d&&d.user).find(x=>x&&x.username&&x.username.toLowerCase()===H.toLowerCase()&&x.follower_count!=null);
const prof=u?{followers:u.follower_count,following:u.following_count,posts:u.media_count,private:!!u.is_private,professional:!!u.is_professional_account}:null;
if(!posts.size) return {prof, err: prof&&prof.private?'private':'no posts read (open https://www.instagram.com/ again, then rerun)'};
// Reel views: shown on the Reels tab grid ("98", "12,5 k", "1.2M")
const num=s=>{ s=String(s||'').replace(/[\s  ]/g,''); const m=s.match(/^([\d.,]+)(k|K|M|Mio|Md|B)?$/); if(!m) return null; let x=m[1];
 if(m[2]) x=parseFloat(x.replace(',','.')); else x=parseFloat(x.replace(/[.,]/g,'')); return Math.round(x*({k:1e3,K:1e3,M:1e6,Mio:1e6,Md:1e9,B:1e9}[m[2]]||1)); };
const reels=posts.size&&[...posts.values()].some(p=>p.type==='video');
if(reels){ await go('/'+H+'/reels/');
 for(let i=0;i<4;i++){ for(const a of document.querySelectorAll('a[href*="/reel/"]')){ const code=a.getAttribute('href').split('/reel/')[1]?.split('/')[0]; const p=posts.get(code); const v=num(a.innerText.trim().split('\n').pop()); if(p&&v!=null) p.views=v; }
  scrollTo(0,document.body.scrollHeight); await wait(2000); } }
const items=[...posts.values()].slice(0,N);
if(ME) return {prof,posts:items};
const med=a=>{a=a.filter(v=>v!=null).sort((x,y)=>x-y); return a.length?a[a.length>>1]:0;};
const vids=items.filter(i=>i.type==='video'&&i.views!=null), rest=items.filter(i=>!(i.type==='video'&&i.views!=null)&&i.likes!=null);
const mv=med(vids.map(i=>i.views))||1, ml=med(rest.map(i=>i.likes))||1;
const top=[...vids.map(i=>({...i,x:i.views/mv,metric:'views'})),...rest.map(i=>({...i,x:i.likes/ml,metric:'likes'}))].sort((a,b)=>b.x-a.x).slice(0,6).map(({thumbUrl,...t})=>t);
return {prof,n:items.length,median:mv,medianLikes:ml,top};
})()
```
- `needLogin:true`: they're not signed in to Instagram in this browser. Skip Instagram this run and set `meta/status.error` to "Instagram signed you out: open the kit folder in Claude and say 'refresh my studio' to sign back in." (When run by hand, ask them to sign in themselves in the browser panel, then run again.)
- `notFound`: the handle is wrong: note it in `meta/status.error`. `prof.private` on someone else's account: no posts; note it.
- `err` ("no posts read"): Instagram reused what it had in memory. Navigate to `https://www.instagram.com/` again (a real page load) and rerun once. If it still fails, take a screenshot, read the numbers you can see on the profile and on up to 6 recent posts by hand, and note "Instagram read partly" in `meta/status.error`.
- `blocked`, or a "confirm it's you", "suspicious activity" or captcha screen: stop all Instagram steps, never try to get around it, note it in `meta/status.error`.
- What comes back: likes, comments, shares (Reels) and Reel views. Saves and the views of photos and carousels stay `null` (Instagram shows them only in Insights). `prof.professional:false` means a personal account: Insights don't exist until they switch to a free Creator or Business account in the Instagram app; say so once in the report.

Upsert each item into `posts/<id>` (id = `ig-<shortcode>`): `{id,platform:"instagram",url,type:"video|carousel|photo",slides,durationSec,postedAt,cover,series,niche,views,likes,comments,shares,saves,caption,hashtags,updated:TODAY}` (`hashtags` = the `#words` in `caption`, without #). Same `cover/series/niche` rules as TikTok. **Never replace a number with `null`:** Instagram hides views on photos and carousels, and saves (often shares too). Leave those fields out when they're `null`, so numbers they added from Insights (`insightsAt`) stay.
Snapshot: merge `ig:{followers,following,posts}` into `snapshots/<TODAY>` (create it with `{date:TODAY}` if TikTok didn't run).

**Instagram covers:** write the new posts (no `thumb` yet) as a JSON list `[{id,thumbUrl,caption,durationSec,slides}]` to `studio/data/ig-covers.json`, then run `python3 -I studio/fetch_thumbs.py --ig studio/data/ig-covers.json`. The cover links expire after a few days, so do it in the same run. Then upload and set `thumb` exactly like TikTok (step 1A). The browser session is needed only for the numbers; the Python script downloads the covers on its own.

### Both
When a `planifie` idea matches a new post (same platform or idea `platform:"both"`, same day, same format, similar title), set the idea's `status:"publie"` and `postId:"<post id>"`.

## 2. Creators they watch → `creators`, `winners`
### 2A. TikTok creators
For each TikTok `creators` doc (no `platform`) with `active:true`: navigate to `https://www.tiktok.com/@<handle>` and run:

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

### 2B. Instagram creators
For each `creators` doc with `platform:"instagram"` and `active:true`: from the same Instagram tab (no need to reload between accounts), run the step 1B script with `H` = their handle and `ME=false`, and wait ~3 s between accounts (human pace). It returns `{prof, n, median, medianLikes, top}`. If it returns `err`, reload `https://www.instagram.com/` once and retry that account.
- `notFound` → `note:"Account not found on Instagram"`, `active:false`. `prof.private` → `note:"Private account"`, `active:false`.
- Update `creators/ig-<handle>`: `followers` (as text, e.g. "45K", from `prof.followers`), `median`, `lastScanned:TODAY`.
- Winners: items of `top` with `x ≥ 5` (3 if no Instagram creator reaches 5), last 60 days only. Upsert `winners/<id>` (id = `ig-<shortcode>`): `{platform:"instagram",handle,url,views,likes,x,metric,format:<type>,durationSec,postedAt,caption,hook,lesson,foundAt:TODAY}`. `metric` is `"views"` for Reels (x = views vs their usual Reel views) and `"likes"` for carousels and photos (x = likes vs their usual likes), because Instagram hides those views. Leave `null` fields out.
- **On MONDAY only, discovery:** one web search for Instagram creators in their niche and language, check up to 4 candidates with the script (`ME=false`), and add at most 2 (5K–500K followers, posting in the last 30 days) as `creators/ig-<handle>` = `{handle, platform:"instagram", active:false, suggested:true, note:"<why, one line>"}`.

## 3. Ideas → `ideas` (5 per run)
Write **5 new ideas**, status `new`, id `YYYYMMDD-n`. Mostly from this run's fresh winners (highest `x` first), at most 1 from `trends`, and 1 that tries a format they haven't posted yet (look at `posts.type` / durations). Never two ideas from the same winner.

```json
{"title":"…","hook":"…","altHooks":["…","…"],"platform":"tiktok|instagram|both","format":"carousel|video","slides":7,"durationSec":35,
 "videoFormat":"Talking to camera | Screen recording + voiceover | Desk POV + voiceover | Text on screen + b-roll | Try with me",
 "script":["0-3 s: …","…"],"onScreen":"…","cta":"…?","hashtags":["#…"],
 "series":"<a series name from meta/config, or —>","why":"…",
 "inspiredBy":{"winnerId":"…","handle":"…","platform":"tiktok|instagram","url":"https://…","x":18},
 "status":"new","createdAt":"<ISO now>"}
```
(For carousels, `script` lines are "Slide 1: …"; drop `durationSec`/`videoFormat`.)

**Platform of each idea** (only matters when `platforms` has both; otherwise use their one platform):
- A short video works as a TikTok and as a Reel: `platform:"both"`, unless it leans on something that only exists on one app (a TikTok sound trend, a Reels template).
- If they post on both: at least 1 of the 5 ideas comes from an Instagram winner, and at least 1 from a TikTok winner, when there are fresh winners on each.
- Instagram carousels: portrait (1080×1350), up to 20 slides, the cover must make people swipe. Instagram allows at most 5 hashtags: give 3 to 5. A Reel's caption question works like a TikTok one.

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
One web search (extended if available) per platform they use, for TikTok trends and/or Instagram Reels trends this month in their country and niche (mention the platform in `name` when they use both). Write 4–6 `trends/<slug>`: `{name, what, myVersion, verdict:"fits|adapt|skip", source, updated:TODAY}`. `myVersion` = how *they* could do it, one line. Delete trends older than 30 days.

## 5. Report (EVERY run) → `meta/report`
Rewrite it completely each run so the stats page never shows old results: `{updated:TODAY, week, working:[…], notWorking:[…], keep:[…], improve:[…], test:[…]}`: 2–4 short English bullets each, **each citing a current number** (never reuse an old bullet without re-checking it), computed from `posts` and `snapshots` (followers gained, total views vs the next goal) and `posts` (views, save rate = saves/views, comments, shares; which posting times and formats did best at 48 h). If they post on both platforms, compare TikTok and Instagram in at least one bullet (e.g. "Your Reels get 2× fewer views than the same video on TikTok, but 3× more comments"), and never compare a number Instagram hides (skip posts where it's missing). With fewer than 3 posts, say so kindly and give starter advice instead.

## 6. Status
Write `meta/status` = `{lastRun:<ISO>, ideasAdded:n, winnersAdded:n, creatorsScanned:n, error:null | "short English message"}` (one message can mention both platforms, e.g. "Instagram signed you out"). If `meta/report.updated` is not TODAY, say so in `error`.
Also save a raw copy of what you read and wrote to `studio/data/run-<TODAY>.json`.

When run by hand (not by the schedule), end with one line: how many ideas, the best one's hook, and the page link.
