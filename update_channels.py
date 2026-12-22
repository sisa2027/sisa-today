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

NOISE_LINE_RE = re.compile(
    r"(구독|좋아요|알림|댓글|후원|멤버십|광고|문의|제보|홈페이지|다운로드|재생목록|인스타그램|페이스북|트위터|카카오|톡채널|저작권|무단|재배포|copyright|http://|https://|www\.|mailto:|@)",
    re.IGNORECASE,
)
PART_HEADER_RE = re.compile(r"^(?:[☑✅✔■▪▶▷●•\-\*]+\s*)?(?:(\d+\s*부)|(\d{1,2}:\d{2}(?::\d{2})?))", re.IGNORECASE)
PANEL_RE = re.compile(r"([가-힣]{2,4})\s*(?:전\s*)?(?:의원|교수|변호사|기자|평론가|소장|위원장|위원|대변인|대표|원장|박사|작가|앵커|피디|PD|특파원)")


def api_get(url):
    with urllib.request.urlopen(url, timeout=20) as res:
        return json.loads(res.read().decode("utf-8"))


def parse_iso_duration_sec(iso):
    if not iso or iso in ("P0D", "PT0S"):
        return 0
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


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


def parse_description(title, desc):
    raw_lines = [l.strip() for l in (desc or "").splitlines()]
    cleaned = []
    seen = set()

    for line in raw_lines:
        if not line:
            continue
        # 앞쪽 기호/체크박스 정리
        s = re.sub(r"^[☑✅✔■▪▶▷●•\-\*\s]+", "", line).strip()
        if not s or len(s) < 3:
            continue
        if s.startswith("#") or NOISE_LINE_RE.search(s):
            continue
        # 단순 날짜/프로그램명 반복 줄 제외
        if re.match(r"^\d{4}년?\s*\d{1,2}월\s*\d{1,2}일", s) and len(s) < 35:
            continue
        if re.match(r"^\d{1,2}월\s*\d{1,2}일\s*[월화수목금토일]요일", s) and len(s) < 35:
            continue
        # 타임스탬프 앞부분 깔끔하게 정리 (예: 07:00 - 내용 -> 내용)
        s = re.sub(r"^\d{1,2}:\d{2}(?::\d{2})?\s*[-–|/:]?\s*", "", s).strip()
        if not s:
            continue
        if s in seen:
            continue
        seen.add(s)
        cleaned.append(s)

    # 1부/2부/3부 헤더와 그 아래 출연진·주제 줄을 묶어 잘리지 않게 정리
    topics = []
    i = 0
    while i < len(cleaned):
        curr = cleaned[i]
        # 예: "1부(07:00-08:00)" 바로 다음 줄이 출연진이면 합쳐서 한 줄로 보기 좋게 표시
        if re.match(r"^\d+\s*부\s*(\([^)]*\))?$", curr) and i + 1 < len(cleaned):
            next_line = cleaned[i + 1]
            if not re.match(r"^\d+\s*부\s*(\([^)]*\))?$", next_line):
                topics.append(f"[{curr}] {next_line}")
                i += 2
                continue
        topics.append(curr)
        i += 1

    # 최대 12줄까지 보관 (기존 4줄 제한 해제)
    topics = [t[:140] for t in topics[:12]]
    if not topics and title:
        topics = [title[:140]]

    # 패널 이름 추출 (중복 제거, 최대 15명)
    panel_candidates = PANEL_RE.findall(f"{title}\n{desc}")
    panels = list(dict.fromkeys(p.strip() for p in panel_candidates if len(p.strip()) >= 2))[:15]

    return panels, topics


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
    now_iso = datetime.now(KST).isoformat()

    for ch in channels:
        mode = ch.get("syncMode") or "auto"
        tiers = []
        if mode in ("auto", "playlist") and ch.get("playlistId"):
            tiers.append(("playlist", ch["playlistId"], 25, "재생목록"))
        cid = ch.get("channelId") or ""
        if mode in ("auto", "streams") and cid.startswith("UC"):
            tiers.append(("streams", "UULV" + cid[2:], 25, "실시간 탭"))
        if mode in ("auto", "uploads") and cid.startswith("UC"):
            tiers.append(("uploads", "UU" + cid[2:], 30, "업로드"))

        matched = None
        source = ""
        for tier, pid, max_r, label in tiers:
            items = fetch_playlist_videos(pid, max_r, cache)
            found = find_match(items, ch, tier)
            if found:
                matched = found
                source = label
                break

        if not matched:
            continue

        snippet = matched.get("snippet") or {}
        title = snippet.get("title") or ch.get("title")
        desc = snippet.get("description") or ""
        panels, topics = parse_description(title, desc)

        live = is_live_video(matched)
        sec = parse_iso_duration_sec((matched.get("contentDetails") or {}).get("duration"))
        pub_at = (matched.get("liveStreamingDetails") or {}).get("actualStartTime") or snippet.get("publishedAt") or ""
        cand_date = get_video_kst_date(matched)
        curr_date = ch.get("broadcastDate") or "1970-01-01"

        if matched["id"] == ch.get("videoId"):
            ch["isLiveNow"] = live
            ch["lastSyncSource"] = source
            ch["duration"] = format_duration(sec, live)
            if pub_at:
                ch["videoPublishedAt"] = pub_at
            if live:
                ch["broadcastDate"] = today_kst
            if panels:
                ch["panels"] = panels
            if topics:
                ch["topics"] = topics
            ch["liveNote"] = ""
        elif cand_date >= curr_date:
            ch["previousBroadcast"] = {
                "broadcastDate": ch.get("broadcastDate"),
                "videoId": ch.get("videoId"),
                "duration": ch.get("duration"),
                "title": ch.get("title"),
                "panels": list(ch.get("panels") or []),
                "topics": list(ch.get("topics") or []),
            }
            ch["videoId"] = matched["id"]
            ch["broadcastDate"] = cand_date
            ch["duration"] = format_duration(sec, live)
            ch["isLiveNow"] = live
            ch["videoPublishedAt"] = pub_at
            ch["lastSyncSource"] = source
            ch["title"] = title
            if panels:
                ch["panels"] = panels
            if topics:
                ch["topics"] = topics
            ch["liveNote"] = ""
            ch["updatedAt"] = now_iso

    with open(CHANNELS_PATH, "w", encoding="utf-8") as f:
        json.dump(channels, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
