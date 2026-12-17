"""Fetch cover thumbnails + captions + hashtags for your TikTok or Instagram posts.

Usage (from the kit folder):
  TikTok:    python3 -I studio/fetch_thumbs.py <handle> <post id> [<post id> ...]
  Instagram: python3 -I studio/fetch_thumbs.py --ig studio/data/ig-covers.json
             (a JSON list of {id, thumbUrl, caption, durationSec, slides} written by the
              studio-refresh skill; id looks like "ig-<shortcode>")
Writes studio/thumbs/<id>.jpg (max 360px) and merges into studio/thumbs/meta.json:
  {id: {caption, hashtags, durationSec, slides}}
Then upload the new jpgs with upload_asset and store each url in posts/<id>.thumb.
"""
import json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "thumbs")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(url, referer="https://www.tiktok.com/"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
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


def to_jpg(data, pid):
    raw = os.path.join(OUT, pid + ".raw")
    jpg = os.path.join(OUT, pid + ".jpg")
    open(raw, "wb").write(data)
    subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "-Z", "360", raw, "--out", jpg],
                   check=True, capture_output=True)
    os.remove(raw)
    return jpg


IG_ID = re.compile(r"ig-[A-Za-z0-9_-]{5,40}")
IG_HOST = re.compile(r"https://[a-z0-9.-]+\.(cdninstagram\.com|fbcdn\.net)/")


def main_ig(path):
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "meta.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    for it in json.load(open(path)):
        pid, url = str(it.get("id", "")), str(it.get("thumbUrl", ""))
        if not IG_ID.fullmatch(pid) or not IG_HOST.match(url):
            print(pid or "?", "SKIPPED (bad id or cover url)")
            continue
        try:
            jpg = to_jpg(get(url, "https://www.instagram.com/"), pid)
        except Exception as e:
            print(pid, "FAILED", type(e).__name__)
            continue
        cap = it.get("caption") or ""
        meta[pid] = {
            "caption": cap,
            "hashtags": re.findall(r"#(\w+)", cap),
            "durationSec": it.get("durationSec") or None,
            "slides": it.get("slides") or None,
        }
        print(pid, "ok", os.path.getsize(jpg))
        time.sleep(0.5)
    json.dump(meta, open(mp, "w"), ensure_ascii=False, indent=1)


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
        jpg = to_jpg(get(cover), pid)
        meta[pid] = {
            "caption": it.get("desc") or "",
            "hashtags": [t["hashtagName"] for t in it.get("textExtra") or [] if t.get("hashtagName")],
            "durationSec": (it.get("video") or {}).get("duration") or None,
            "slides": len(ip["images"]) if ip else None,
        }
        print(pid, "ok", os.path.getsize(jpg))
    json.dump(meta, open(mp, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--ig":
        main_ig(sys.argv[2])
        sys.exit(0)
    if len(sys.argv) < 3:
        sys.exit("usage: fetch_thumbs.py <handle> <post id> [<post id> ...]")
    handle = sys.argv[1].lstrip("@").lower()
    if not re.fullmatch(r"[a-z0-9._]{2,24}", handle):
        sys.exit("bad handle")
    main(handle, [i for i in sys.argv[2:] if i.isdigit()])
