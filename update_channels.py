import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("YT_API_KEY", "").strip()
CHANNELS_PATH = "channels.json"
KST = timezone(timedelta(hours=9))

EXCLUDE_TITLE_RE = re.compile(r"(#shorts|쇼츠|숏츠|하이라이트)", re.IGNORECASE)
FULL_TITLE_RE = re.compile(r"(FULL|풀영상|풀버전|생방송|LIVE|전체)", re.IGNORECASE)


def api_get(url):
    with urllib.request.urlopen(url, timeout=20) as res:
        return json.loads(res.read().decode("utf-8"))


def parse_iso_duration_sec(iso):
    if not iso or iso in ("P0D", "PT0S"):
        return 0
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mi * 60 + s


def format_duration(sec, is_live=False):
    if is_live or sec <= 0:
        return "LIVE"
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def is_live_video(v):
    state = (v.get("snippet") or {}).get("liveBroadcastContent")
    details = v.get("liveStreamingDetails") or {}
    return state == "live" or (bool(details.get("actualStartTime")) and not details.get("actualEndTime"))


def get_video_ts(v):
    iso = (v.get("liveStreamingDetails") or {}).get("actualStartTime") or (v.get("snippet") or {}).get("publishedAt") or ""
    if not iso:
        return 0
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def get_video_kst_date(v):
    iso = (v.get("liveStreamingDetails") or {}).get("actualStartTime") or (v.get("snippet") or {}).get("publishedAt") or ""
    if not iso:
        return datetime.now(KST).strftime("%Y-%m-%d")
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST)
    return dt.strftime("%Y-%m-%d")


def fetch_playlist_videos(playlist_id, max_results, cache):
    if not playlist_id:
        return []
    if playlist_id in cache:
        return cache[playlist_id]

    q = urllib.parse.urlencode({
        "part": "snippet,contentDetails",
        "maxResults": max_results,
        "playlistId": playlist_id,
        "key": API_KEY,
    })
    try:
        pl_data = api_get(f"https://www.googleapis.com/youtube/v3/playlistItems?{q}")
    except Exception:
        cache[playlist_id] = []
        return []

    vids = []
    for it in pl_data.get("items") or []:
        vid = (it.get("contentDetails") or {}).get("videoId") or ((it.get("snippet") or {}).get("resourceId") or {}).get("videoId")
        if vid and vid not in vids:
            vids.append(vid)

    if not vids:
        cache[playlist_id] = []
        return []

    vq = urllib.parse.urlencode({
        "part": "snippet,contentDetails,liveStreamingDetails",
        "id": ",".join(vids),
        "key": API_KEY,
    })
    try:
        v_data = api_get(f"https://www.googleapis.com/youtube/v3/videos?{vq}")
    except Exception:
        cache[playlist_id] = []
        return []

    items = sorted(v_data.get("items") or [], key=get_video_ts, reverse=True)
    cache[playlist_id] = items
    return items


def find_match(videos, ch, tier):
    match_kws = ch.get("matchKeywords") or [ch.get("name", "").split()[-1]]
    exclude_kws = ch.get("excludeKeywords") or []
    skip_kw = (tier == "playlist") or (ch.get("strictKeywordMatch") is False)

    for v in videos:
        title = (v.get("snippet") or {}).get("title") or ""
        if EXCLUDE_TITLE_RE.search(title):
            continue
        if any(ek and ek in title for ek in exclude_kws):
            continue
        if not skip_kw and not any(mk and mk in title for mk in match_kws):
            continue

        live = is_live_video(v)
        sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
        just_finished = bool((v.get("liveStreamingDetails") or {}).get("actualStartTime")) and sec == 0

        if live or just_finished or sec >= 1800:
            return v
        if tier in ("playlist", "streams") and sec >= 1200:
            return v
        if FULL_TITLE_RE.search(title) and sec >= 1200:
            return v
    return None


def main():
    if not API_KEY:
        raise RuntimeError("YT_API_KEY 환경변수가 설정되지 않았습니다.")

    with open(CHANNELS_PATH, "r", encoding="utf-8") as f:
        channels = json.load(f)

    missing = [c for c in channels if not str(c.get("channelId") or "").startswith("UC") and c.get("videoId")]
    if missing:
        ids = list(dict.fromkeys(c["videoId"] for c in missing))[:50]
        q = urllib.parse.urlencode({"part": "snippet", "id": ",".join(ids), "key": API_KEY})
        try:
            data = api_get(f"https://www.googleapis.com/youtube/v3/videos?{q}")
            vmap = {v["id"]: (v.get("snippet") or {}).get("channelId") for v in data.get("items") or []}
            for c in missing:
                cid = vmap.get(c["videoId"])
                if cid and cid.startswith("UC"):
                    c["channelId"] = cid
        except Exception:
            pass

    cache = {}
    today_kst = datetime.now(KST).strftime("%Y-%m-%d")
