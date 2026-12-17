"""Fetch cover thumbnails + captions + hashtags for your TikTok posts.

Usage (from the kit folder): python3 -I studio/fetch_thumbs.py <handle> <post id> [<post id> ...]
Writes studio/thumbs/<id>.jpg (max 360px) and merges into studio/thumbs/meta.json:
  {id: {caption, hashtags, durationSec, slides}}
Then upload the new jpgs with upload_asset and store each url in posts/<id>.thumb.
"""
import json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "thumbs")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def item(handle, pid):
    for kind in ("video", "photo", "video"):
        try:
            html = get(f"https://www.tiktok.com/@{handle}/{kind}/{pid}").decode("utf-8", "replace")
            m = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
            it = json.loads(m.group(1))["__DEFAULT_SCOPE__"]["webapp.video-detail"]["itemInfo"]["itemStruct"]
            return it
        except Exception:
            time.sleep(2)
    return None


def main(handle, ids):
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "meta.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    for pid in ids:
        it = item(handle, pid)
        if not it:
            print(pid, "FAILED")
            continue
        ip = it.get("imagePost")
        cover = ip["images"][0]["imageURL"]["urlList"][0] if ip else (it["video"].get("originCover") or it["video"]["cover"])
        raw = os.path.join(OUT, pid + ".raw")
        jpg = os.path.join(OUT, pid + ".jpg")
        open(raw, "wb").write(get(cover))
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "-Z", "360", raw, "--out", jpg],
                       check=True, capture_output=True)
        os.remove(raw)
        meta[pid] = {
            "caption": it.get("desc") or "",
            "hashtags": [t["hashtagName"] for t in it.get("textExtra") or [] if t.get("hashtagName")],
            "durationSec": (it.get("video") or {}).get("duration") or None,
            "slides": len(ip["images"]) if ip else None,
        }
        print(pid, "ok", os.path.getsize(jpg))
    json.dump(meta, open(mp, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: fetch_thumbs.py <handle> <post id> [<post id> ...]")
    handle = sys.argv[1].lstrip("@").lower()
    if not re.fullmatch(r"[a-z0-9._]{2,24}", handle):
        sys.exit("bad handle")
    main(handle, [i for i in sys.argv[2:] if i.isdigit()])
