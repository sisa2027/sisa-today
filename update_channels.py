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

KOREAN_SURNAMES = set(
    "김이박최정강조윤장임한오서신권황안송전홍류유고문양손배백허남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반라왕금옥육인맹제모탁국어은편용예경봉사부가복태목형계피두감음빈동온호범좌팽승간상시갈단견당화창"
)

STOPWORDS = {
    "더불어", "민주당", "더불어민주당", "국민의", "국민의힘", "국민", "조국혁신당", "혁신당", "개혁신당", "진보당", "정의당",
    "기본소득당", "사회민주당", "새로운미래", "여당", "야당", "범여권", "보수", "진보", "중도", "정치", "경제", "사회", "문화",
    "외교", "안보", "국방", "법조", "언론", "시사", "뉴스", "특집", "라이브", "풀영상", "풀버전", "전체", "생방송", "본방",
    "오늘", "내일", "어제", "이번", "지난", "최근", "현재", "당시", "이후", "이전", "오프닝", "클로징", "엔딩", "브리핑",
    "인터뷰", "토론", "대담", "초대석", "전화연결", "전화", "현장", "단독", "속보", "긴급", "집중", "분석", "전망", "평가",
    "논란", "파장", "의혹", "공방", "충돌", "갈등", "반발", "확산", "개최", "발표", "출범", "예고", "검찰", "경찰", "법원",
    "헌재", "대법원", "국회", "정부", "대통령", "대통령실", "청와대", "용산", "행정부", "사법부", "입법부", "선관위", "감사원",
    "한국은행", "한은", "고려대", "연세대", "서울대", "경남대", "영남대", "대학가", "대학생", "학생총회", "시국선언", "청년",
    "우리", "모두", "한국", "미국", "중국", "일본", "북한", "러시아", "유럽", "트럼프", "바이든", "푸틴", "시진핑",
    "최고", "원내", "당대표", "수석", "상임", "공동", "법률", "대변인", "비서관", "보좌관", "비대위", "총학", "노조", "구성",
    "중앙일보", "조선일보", "동아일보", "한겨레", "경향신문", "한국일보", "오마이뉴스", "프레시안", "미디어오늘", "시사IN",
    "시사인", "뉴스타파", "노컷뉴스", "연합뉴스", "뉴시스", "뉴스1", "MBC", "KBS", "SBS", "CBS", "YTN", "BBS", "CPBC",
    "표준FM", "러브FM", "라디오", "유튜브", "방송", "채널", "프로그램", "코너", "진행", "진행자", "출연", "출연진", "패널",
    "게스트", "뉴스쇼", "시선집중", "정치쇼", "뉴스명당", "전격시사", "아침저널", "매불쇼", "바사삭", "한판승부", "하이킥",
    "정면승부", "헬마장", "정치인싸", "시사본부", "시사천국", "뉴스공장", "겸손", "민티", "질문하는", "기자", "의원", "교수",
    "변호사", "평론가", "소장", "위원장", "위원", "대표", "원장", "박사", "작가", "앵커", "특파원", "사무총장", "장관", "차관",
    "논설위원", "편집장", "국장", "부장", "팀장", "연구원", "연구위원", "유튜버", "방송인", "아나운서", "감독", "강사", "의사",
    "부위원장", "전", "현", "신임", "전직", "현직", "전임", "후임", "소속", "출신", "관계자", "전문가", "시민", "유권자",
    "여론조사", "뉴스연구소", "해장토론", "법률위원회", "데이터천국", "여의도외전", "한판브리핑", "뉴스브리핑", "여야어때",
    "사회어때", "언론어때", "스포츠공장", "트렌드", "백세위원회", "퍼니포", "겸손NSC", "사이다", "헤드라인", "시네마",
    "인사말", "문자", "참여", "유료", "무료", "단문", "장문", "구독", "좋아요", "알림", "후원", "광고", "제보", "직격인터뷰",
    "월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일", "속내", "압박", "핵심", "쟁점", "이슈", "요약",
}

BAD_TWO_CHAR = {
    "우리", "정도", "임시", "장관", "차관", "시장", "지사", "대표", "위원", "소장", "원장", "박사", "작가",
    "교수", "의원", "기자", "강사", "감독", "의사", "판사", "검사", "총리", "대사", "전임", "후임", "신임",
    "현직", "전직", "국회", "정부", "민주", "국민", "정치", "경제", "사회", "문화", "외교", "안보", "법조",
    "언론", "시사", "뉴스", "한국", "미국", "중국", "일본", "북한", "고대", "연대", "서울", "부산", "대구",
    "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남",
    "제주", "오늘", "내일", "어제", "이번", "지난", "최근", "현재", "당시", "이후", "이전", "오전", "오후",
    "아침", "점심", "저녁", "주말", "평일", "본방", "특집", "단독", "속보", "긴급", "집중", "분석", "전망",
    "평가", "논란", "파장", "의혹", "공방", "충돌", "갈등", "반발", "확산", "개최", "발표", "출범", "예고",
    "조기", "지지", "탄핵", "회담", "정상", "성공", "실패", "위기", "기회", "변화", "개혁", "통합", "분열",
    "보수", "진보", "중도", "여당", "야당", "정권", "민심", "청년", "학생", "시민", "노조", "파업", "지방",
    "수도", "호남", "영남", "충청", "강남", "강북", "여의", "용산", "서초", "광장", "거리", "행진", "집회",
    "시위", "결의", "가결", "부결", "기각", "인용", "선고", "심판", "심리", "변론", "소추", "대리", "변호",
    "수사", "기소", "구속", "석방", "사면", "복권", "임명", "해임", "사퇴", "사의", "출마", "당선", "낙선",
    "공천", "경선", "투표", "개표", "선거", "총선", "대선", "지선", "보궐", "재심", "징계", "제명", "탈당",
    "입당", "복당", "창당", "합당", "연대", "공조", "협치", "강행", "저지", "거부", "수용", "사과", "유감",
    "비판", "규탄", "환영", "우려", "기대", "관심", "주목", "화제", "이슈", "쟁점", "핵심", "요약", "정리",
    "점검", "진단", "해설", "비교", "토론", "대담", "면전", "호통", "폭발", "폭로", "반전", "충격", "파문",
    "배경", "원인", "이유", "목적", "속내", "의도", "향후", "미래", "과제", "해법", "대안", "대책", "전략",
    "전술", "승부", "대결", "격돌", "정면", "단판", "협상", "타결", "결렬", "압박", "요구", "제안", "촉구",
    "경고", "엄포", "공격", "방어", "반격", "역공", "수습", "돌파", "탈출", "반등", "급락", "하락", "상승",
    "최저", "최고", "기록", "경신", "진입", "마감", "개장", "증시", "코스", "환율", "금리", "물가", "경기",
    "성장", "침체", "불황", "호황", "투자", "소비", "수출", "수입", "무역", "관세", "적자", "흑자", "방산",
    "조선", "원전", "핵잠", "미군", "철수", "전작", "계엄", "내란", "특검", "청문", "국감", "국조", "예산",
    "추경", "세금", "감세", "증세", "복지", "연금", "배당", "의료", "교육", "노동", "환경", "기후", "인공",
    "코딩", "복고", "치매", "건강", "영화", "리뷰", "추천", "인물", "역사", "세계", "국제", "구성", "진행",
    "출연", "참여", "연결", "코너", "방영", "편성", "시간", "오프", "클로", "엔딩"
}

NON_NAME_SUFFIXES = (
    "당", "대", "부", "청", "원", "위", "국", "실", "회", "단", "팀", "처", "소", "관",
    "일보", "신문", "방송", "뉴스", "통신", "저널", "타임즈", "매거진", "포스트", "리포트",
    "시사", "정치", "경제", "사회", "문화", "외교", "안보", "토론", "브리핑", "연구소", "위원회", "총회", "선언", "공장"
)

KNOWN_NICKNAMES = {"거의없다", "라이너", "헬마우스", "MC장원", "기추자", "슈카"}

ROLE_WORDS = (
    r"국회의원|의원|교수|변호사|기자|평론가|시사평론가|정치평론가|소장|부소장|위원장|부위원장|비대위원장|위원|대변인|수석대변인|"
    r"당대표|대표|원장|부원장|박사|작가|앵커|피디|PD|특파원|사무총장|장관|차관|지사|도지사|시장|구청장|군수|총장|논설위원|"
    r"논설실장|편집장|편집국장|보도국장|국장|부장|차장|팀장|연구원|선임연구원|연구위원|칼럼니스트|유튜버|방송인|아나운서|"
    r"감독|강사|의사|약사|회계사|세무사|노무사|판사|검사|총리|국무총리|대사|사령관|장군|대령|예비역|최고위원|원내대표|"
    r"정책위의장|수석|비서관|보좌관|역사학자|서양사학자|철학자|사회학자|경제학자|군사전문가|외교전문가|변리사|애널리스트"
)

NAME_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})(?:\s+(?:전|현|신임|前|現))?(?:\s+[가-힣A-Za-z0-9·]+){{0,3}}?\s+(?:{ROLE_WORDS})(?![가-힣])"
)
NAME_DIRECT_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})\s*(?:전\s*|현\s*)?(?:{ROLE_WORDS})(?![가-힣])"
)

GENERIC_HASHTAGS = {
    "구독", "좋아요", "알림설정", "풀영상", "풀버전", "라이브", "생방송", "다시보기", "하이라이트",
    "유튜브", "라디오", "시사", "뉴스", "정치", "오늘의뉴스", "실시간", "본방", "full", "live", "shorts", "쇼츠"
}

NOISE_LINE_RE = re.compile(
    r"(구독|좋아요|알림|댓글|후원|멤버십|광고|문의|제보|홈페이지|다운로드|재생목록|인스타그램|페이스북|트위터|카카오|톡채널|저작권|무단|재배포|copyright|http://|https://|www\.|mailto:|@|문자\s*참여|단문\s*\d+원|장문\s*\d+원|샵\s*\d+|#\d{4}|유튜브\s*검색|팟빵|애플\s*팟캐스트|스포티파이|공식\s*계정|협찬|제작\s*지원|시청해\s*주셔서|함께해\s*주셔서|오프닝\s*멘트|클로징\s*멘트|엔딩\s*곡|BGM|타임라인\s*안내)",
    re.IGNORECASE,
)

LEADING_DECOR_RE = re.compile(r"^[\ufe0e\ufe0f\u200b\ufeff☑✅✔■▪▫▶▷●•◦◆◇★☆🔴🔵🟢🟡🟠🟣⚪⚫📌📍📢🎙️📻📺\-\*\s]+")
PART_HEADER_RE = re.compile(r"^(?:[\[\(【<]?\s*(\d+\s*부(?:\s*\([^)]*\))?)\s*[\]\)】>]?)\s*[:：\-–|]?\s*(.*)$")
TIME_PREFIX_RE = re.compile(r"^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–|/:]?\s*(.*)$")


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


def is_valid_person_name(token, host_names=None, allow_two_char=True):
    t = token.strip()
    if not t:
        return False
    if host_names and t in host_names:
        return False
    if t in KNOWN_NICKNAMES:
        return True
    if not re.fullmatch(r"[가-힣]{2,4}", t):
        return False
    if len(t) == 2 and not allow_two_char:
        return False
    if t in STOPWORDS:
        return False
    if any(t.endswith(suf) for suf in NON_NAME_SUFFIXES) and len(t) >= 3:
        return False
    if t[0] not in KOREAN_SURNAMES:
        return False
    if len(t) == 2 and t in BAD_TWO_CHAR:
        return False
    return True


def extract_names_from_chunk(chunk, host_names=None):
    found = []
    parts = re.split(r"[·•ㆍ,&/+]|(?<=[가-힣A-Za-z0-9])\s*[Xx×]\s*(?=[가-힣A-Za-z0-9])", chunk)
    for part in parts:
        p = LEADING_DECOR_RE.sub("", part).strip()
        p = re.sub(r"^[:：\-–|]+\s*", "", p).strip()
        if not p:
            continue
        m_plain = re.fullmatch(r"([가-힣]{2,4}|[A-Za-z]{2}[가-힣]{2})(?:\s*\([^)]{1,15}\))?", p)
        if m_plain:
            cand = m_plain.group(1)
            if is_valid_person_name(cand, host_names):
                found.append(cand)
                continue
        m_role = NAME_ROLE_RE.search(p)
        if m_role and is_valid_person_name(m_role.group(1), host_names, allow_two_char=False):
            found.append(m_role.group(1))
            continue
        m_drole = NAME_DIRECT_ROLE_RE.search(p)
        if m_drole and is_valid_person_name(m_drole.group(1), host_names, allow_two_char=True):
            found.append(m_drole.group(1))
            continue
    return found


def extract_panels(title, desc, host="", channel_name=""):
    host_names = set()
    if host:
        clean_host = re.sub(r"\([^)]*\)", "", host).strip()
        if clean_host:
            host_names.add(clean_host)
    m_ch = re.match(r"^([가-힣]{2,4})의\s+", channel_name or "")
    if m_ch:
        host_names.add(m_ch.group(1))

    full_text = f"{title or ''}\n{desc or ''}"
    panels = []
    seen = set()

    def add_name(n, allow_two_char=True):
        if n and n not in seen and is_valid_person_name(n, host_names, allow_two_char=allow_two_char):
            seen.add(n)
            panels.append(n)

    for grp in re.findall(r"[\(\[]([^()\[\]]{2,80})[\)\]]", full_text):
        if re.search(r"\d{1,2}:\d{2}", grp) or len(grp) <= 2:
            continue
        for n in extract_names_from_chunk(grp, host_names):
            add_name(n)

    for m in NAME_ROLE_RE.finditer(full_text):
        add_name(m.group(1), allow_two_char=False)
    for m in NAME_DIRECT_ROLE_RE.finditer(full_text):
        add_name(m.group(1), allow_two_char=True)

    for line in full_text.splitlines():
        l = LEADING_DECOR_RE.sub("", line).strip()
        if not l or l.startswith("#") or NOISE_LINE_RE.search(l):
            continue
        l = TIME_PREFIX_RE.sub(r"\2", l).strip()
        if re.search(r"(출연진?|패널|게스트|인터뷰|초대석|대담)\s*[:：\-]", l):
            after = re.split(r"(?:출연진?|패널|게스트|인터뷰|초대석|대담)\s*[:：\-]", l, maxsplit=1)[1]
            for n in extract_names_from_chunk(after, host_names):
                add_name(n)
        elif re.search(r"[·X×&]", l) and len(l) <= 100:
            for n in extract_names_from_chunk(l, host_names):
                add_name(n)

    return panels[:15]


def extract_hashtags(title, desc, api_tags=None, channel_name=""):
    tags = []
    seen = set()
    ch_compact = re.sub(r"\s+", "", channel_name or "").lower()

    def add_tag(raw):
        t = re.sub(r"^#+", "", (raw or "").strip())
        t = re.sub(r"[^\w가-힣A-Za-z0-9_]", "", t)
        if not t or len(t) < 2 or len(t) > 20:
            return
        tl = t.lower()
        if tl in GENERIC_HASHTAGS or tl == ch_compact:
            return
        if re.fullmatch(r"\d+", t):
            return
        if tl not in seen:
            seen.add(tl)
            tags.append(t)

    # 1순위: 유튜브 설명글·제목의 #해시태그
    for m in re.findall(r"#([가-힣A-Za-z0-9_]{2,20})", f"{desc or ''}\n{title or ''}"):
        add_tag(m)

    # 2순위: 설명글 해시태그가 부족할 때 유튜브 영상 태그(snippet.tags) 보조 활용
    if len(tags) < 3 and api_tags:
        for t in api_tags:
            clean = re.sub(r"\s+", "", str(t))
            if len(clean) <= 14:
                add_tag(clean)
            if len(tags) >= 8:
                break

    return tags[:8]


def parse_description(title, desc, host="", channel_name="", api_tags=None):
    hashtags = extract_hashtags(title, desc, api_tags=api_tags, channel_name=channel_name)
    panels = extract_panels(title, desc, host=host, channel_name=channel_name)

    raw_lines = [l.strip() for l in (desc or "").splitlines()]
    cleaned = []
    seen = set()

    for line in raw_lines:
        if not line:
            continue
        line_no_hash = re.sub(r"#[가-힣A-Za-z0-9_]+", "", line).strip()
        if not line_no_hash or NOISE_LINE_RE.search(line_no_hash):
            continue

        s = LEADING_DECOR_RE.sub("", line_no_hash).strip()
        if not s or len(s) < 3:
            continue

        if re.match(r"^(?:\d{4}년?\s*)?\d{1,2}월\s*\d{1,2}일(?:\s*[월화수목금토일]요일)?", s) and len(s) < 45:
            continue
        if re.match(r"^\d{1,2}/\d{1,2}\s*\([월화수목금토일]\)", s) and len(s) < 35:
            continue
        if channel_name and re.sub(r"\s+", "", s) == re.sub(r"\s+", "", channel_name):
            continue
        if re.match(r"^(?:출연진?|패널|게스트|진행자?)\s*[:：]", s):
            continue

        tm = TIME_PREFIX_RE.match(s)
        if tm:
            s = tm.group(2).strip()
        if not s or len(s) < 3:
            continue
        if re.fullmatch(r"(오프닝|클로징|엔딩|인사|광고|노래|음악|오프닝\s*토크|마무리|예고)", s):
            continue

        s = re.sub(r"^[:：\-–|]\s*", "", s).strip()
        if not s or s in seen:
            continue
        seen.add(s)
        cleaned.append(s)

    topics = []
    i = 0
    while i < len(cleaned):
        curr = cleaned[i]
        pm = PART_HEADER_RE.match(curr)
        if pm:
            part_label = re.sub(r"\s*\([^)]*\)", "", pm.group(1)).strip()
            rest = pm.group(2).strip()
            chunks = [rest] if rest else []
            j = i + 1
            while j < len(cleaned) and len(chunks) < 2:
                nxt = cleaned[j]
                if PART_HEADER_RE.match(nxt):
                    break
                chunks.append(nxt)
                j += 1
            if chunks:
                topics.append(f"[{part_label}] " + " — ".join(chunks))
            else:
                topics.append(f"[{part_label}]")
            i = j
            continue
        topics.append(curr)
        i += 1

    topics = [t[:160] for t in topics[:12]]
    if not topics and title:
        title_clean = re.sub(r"^\[[^\]]+\]\s*", "", title).strip()
        parts = [p.strip() for p in re.split(r"\s*[/|ㅣ]\s*", title_clean) if len(p.strip()) >= 4]
        topics = parts[:6] if len(parts) >= 2 else [title[:140]]

    return panels, topics, hashtags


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
        api_tags = snippet.get("tags") or []
        panels, topics, hashtags = parse_description(
            title,
            desc,
            host=ch.get("host") or "",
            channel_name=ch.get("name") or "",
            api_tags=api_tags,
        )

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
            if len(desc.strip()) >= 15:
                if panels:
                    ch["panels"] = panels
                if topics:
                    ch["topics"] = topics
            if hashtags:
                ch["hashtags"] = hashtags
            ch["liveNote"] = ""
        elif cand_date >= curr_date:
            ch["previousBroadcast"] = {
                "broadcastDate": ch.get("broadcastDate"),
                "videoId": ch.get("videoId"),
                "duration": ch.get("duration"),
                "title": ch.get("title"),
                "panels": list(ch.get("panels") or []),
                "topics": list(ch.get("topics") or []),
                "hashtags": list(ch.get("hashtags") or []),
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
            ch["hashtags"] = hashtags
            ch["liveNote"] = ""
            ch["updatedAt"] = now_iso

    with open(CHANNELS_PATH, "w", encoding="utf-8") as f:
        json.dump(channels, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
