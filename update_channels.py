import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("YT_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
CHANNELS_PATH = "channels.json"
ANALYTICS_PATH = "analytics.json"
KST = timezone(timedelta(hours=9))
PARSER_VERSION = 10
BRIEFING_VERSION = 3

EXCLUDE_TITLE_RE = re.compile(r"(#shorts|쇼츠|숏츠|하이라이트|실시간\s*스트리밍|24시간\s*(?:실시간|라이브|스트리밍)|24/7)", re.IGNORECASE)
SHORTS_ONLY_RE = re.compile(r"(#shorts|\bshorts\b|쇼츠|숏츠)", re.IGNORECASE)
MIN_CLIP_DURATION_SEC = 181  # 유튜브 쇼츠 최대 길이(3분=180초) 초과 일반 클립만 수집
FULL_TITLE_RE = re.compile(r"(FULL|풀영상|풀버전|생방송|LIVE|전체)", re.IGNORECASE)
CLIP_ONLY_EXCLUDE_WORDS = {"하이라이트", "클립"}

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
    "연장방송", "다시보기", "다시듣기", "보이는라디오", "실시간", "생중계", "제작진", "연출", "구성작가", "방송안내",
}

COMPOUND_SURNAMES = ("남궁", "제갈", "선우", "사공", "황보", "독고", "서문", "동방", "어금")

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
    "출연", "참여", "연결", "코너", "방영", "편성", "시간", "오프", "클로", "엔딩", "연장", "방송", "유료",
    "명예", "주임", "석좌", "겸임", "객원", "초빙", "특임", "수석", "선임", "책임", "상임", "공동", "총괄",
    "부교", "조교", "막내", "학과", "학부", "대학", "센터", "협회", "연맹", "재단", "포럼", "학회", "법원",
    "검찰", "경찰", "구청", "시청", "도청", "겸손", "시선", "명당", "전격", "한판", "천국", "민티", "브리",
    "파병", "쿠바", "드론", "여론", "시점", "국방", "통일", "법무", "행안", "기재", "과기", "국토", "복지",
}

NON_NAME_WORDS = STOPWORDS | {
    "명예", "명예교수", "석좌", "석좌교수", "겸임", "겸임교수", "객원", "객원교수", "초빙", "초빙교수",
    "특임", "특임교수", "전임", "전임교수", "부교수", "조교수", "주임", "주임교수", "주임연구원",
    "사회학과", "정치학과", "경제학과", "법학과", "행정학과", "사학과", "철학과", "의학과", "심리학과",
    "국문학과", "영문학과", "경영학과", "통계학과", "물리학과", "화학과", "국제학부", "언론정보", "신문방송",
    "공공정책", "국제정치", "정치외교", "대학원", "막내작가", "더막내작가", "브리퍼", "오피니언즈",
    "청년위원회", "영화공장", "겸손브리핑", "명당데이터랩", "전지적국회시점", "이슈인터뷰", "잠깐만인터뷰",
    "세계일보", "서울신문", "국민일보", "문화일보", "매일경제", "한국경제", "시사저널", "주간조선", "주간경향",
    "홍익대", "한국외대", "한양대", "성균관대", "서강대", "중앙대", "경희대", "건국대", "동국대", "이화여대",
    "숙명여대", "부산대", "경북대", "전남대", "충남대", "카이스트", "포스텍", "법무부", "국방부", "외교부",
    "통일부", "행안부", "기재부", "과기부", "국토부", "복지부", "환경부", "교육부", "고용부", "문체부",
    "산업부", "해수부", "여가부", "보훈부", "검찰청", "경찰청", "국세청", "관세청", "병무청", "방사청",
    "대통령실", "국무조정실", "국정원", "금감원", "공정위", "방통위", "인권위", "선관위", "변호단", "대리인단",
    "성남시", "수원시", "용인시", "고양시", "창원시", "청주시", "천안시", "전주시", "포항시", "음악", "게임",
}

NON_NAME_SUFFIXES = (
    "학과", "학부", "대학", "교수", "박사", "의원", "기자", "대표", "위원", "소장", "원장", "장관", "차관",
    "시장", "지사", "작가", "앵커", "주임", "명예", "석좌", "겸임", "객원", "초빙", "특임", "수석", "선임",
    "책임", "상임", "강사", "감독", "국장", "부장", "팀장", "차장", "실장", "처장", "센터", "협회", "연맹",
    "재단", "포럼", "학회", "브리퍼", "평론", "칼럼", "피디", "진행", "법인", "정당", "민당", "신당", "보당", "의당",
    "일보", "신문", "방송", "뉴스", "통신", "저널", "타임즈", "매거진", "포스트", "리포트",
    "시사", "정치", "경제", "사회", "문화", "외교", "안보", "토론", "브리핑", "연구소", "위원회", "총회", "선언", "공장", "시점", "인터뷰"
)

KNOWN_NICKNAMES = {"거의없다", "라이너", "헬마우스", "MC장원", "기추자", "슈카", "재재", "침착맨", "궤도", "알파고", "호사카유지", "호사카", "타일러", "알베르토", "다니엘", "줄리안", "럭키", "사유리", "곽튜브", "빠니보틀"}
DISAMBIGUATED_ALIASES = {"유승민(작가)"}
POLITICIAN_YOO_ROLE_RE = re.compile(r"(?:전\s*의원|국회의원|전\s*대표|국민의힘|새누리|바른정당|바른미래|정치인|대선\s*후보)")


def is_mbc_focus_context(channel_name="", ch_id=""):
    return (ch_id == "mbc-focus") or ("시선집중" in str(channel_name or ""))


def canonicalize_person_for_channel(name, role_txt="", channel_name="", ch_id=""):
    nm = str(name or "").strip()
    rl = str(role_txt or "").strip()
    if nm in ("유승민", "유승민(작가)"):
        if nm == "유승민(작가)" or "작가" in rl:
            return "유승민(작가)", (rl if ("작가" in rl and len(rl) >= 4) else "MBC 시선집중 고정 작가")
        if is_mbc_focus_context(channel_name, ch_id) and not POLITICIAN_YOO_ROLE_RE.search(rl):
            return "유승민(작가)", "MBC 시선집중 고정 작가"
    return nm, rl


def is_yoo_writer_panel(name, ch_id="", channel_name=""):
    raw = str(name or "").strip()
    if raw == "유승민(작가)" or ("유승민" in raw and "작가" in raw):
        return True
    if raw == "유승민" and is_mbc_focus_context(channel_name, ch_id):
        return True
    return False


def is_yoo_writer_content(text, ch_id="", channel_name=""):
    s = str(text or "")
    if not s:
        return False
    if "유승민(작가)" in s or re.search(r"유승민\s*작가", s):
        return True
    if is_mbc_focus_context(channel_name, ch_id) and "유승민" in s:
        if re.search(r"유승민\s*(?:전\s*)?(?:의원|대표|후보)", s) and "작가" not in s:
            return False
        return True
    return False


def strip_yoo_writer_from_title(title, ch_id="", channel_name=""):
    t = str(title or "").strip()
    if not t or not is_yoo_writer_content(t, ch_id=ch_id, channel_name=channel_name):
        return t
    segs = re.split(r"\s*([/|ㅣ])\s*", t)
    if len(segs) >= 3:
        kept = []
        i = 0
        while i < len(segs):
            part = segs[i]
            if not is_yoo_writer_content(part, ch_id=ch_id, channel_name=channel_name):
                if kept and i > 0:
                    kept.append(f" {segs[i-1]} ")
                kept.append(part)
            i += 2
        cleaned = "".join(kept).strip(" /|ㅣ")
        if cleaned:
            return cleaned
    return re.sub(r"\([^)]*유승민[^)]*\)", "", t).strip()

ROLE_PREFIX_MODS = r"(?:(?:명예|석좌|겸임|객원|초빙|특임|전임|주임|책임|선임|수석|상임|비상임|상근|비상근|부|조|정|수습|인턴|막내|전|현|신임|前|現|영화|시사|정치|경제|사회|문화|문학|음악|스포츠|대중문화|브라질|미국|국제|법률|성평등|기후|환경|노조|역사|서양사|동양사|MZ)\s*){0,3}"

ROLE_WORDS = (
    r"국회의원|성남시의원|서울시의원|시의원|도의원|구의원|군의원|의원|"
    r"명예교수|석좌교수|겸임교수|객원교수|초빙교수|특임교수|부교수|조교수|주임교수|교수|"
    r"대표변호사|변호사|변호인|(?:[가-힣]{0,4})기자|MZ브리퍼|브리퍼|진행자|(?:[가-힣]{0,4})평론가|(?:[가-힣]{0,4})전문가|(?:[가-힣]{0,4})학자|"
    r"소장|부소장|(?:[가-힣]{0,5})위원장|부위원장|위원|상근부대변인|수석대변인|부대변인|대변인|당대표|원내대표|대표이사|대표|"
    r"연구원장|부원장|원장|이사장|상무이사|전무이사|이사|본부장|센터장|정책실장|비서실장|실장|처장|관장|회장|부회장|단장|부단장|의장|부의장|고문|지회장|"
    r"교장|교감|교사|선생님|박사|막내작가|작가|앵커|피디|PD|"
    r"특파원|사무총장|사무국장|사무처장|장관|차관|지사|도지사|시장|구청장|군수|총장|논설위원|논설실장|편집위원|편집장|편집국장|보도국장|국장|부장|"
    r"차장|팀장|선임연구원|책임연구원|주임연구원|객원연구원|연구원|연구위원|전문위원|칼럼니스트|유튜버|크리에이터|방송인|아나운서|"
    r"영화감독|감독|강사|의사|약사|회계사|세무사|노무사|판사|검사|총리|국무총리|대사|사령관|장군|대령|예비역|"
    r"최고위원|정책위의장|수석|비서관|보좌관|변리사|애널리스트|활동가|목사|신부|스님|개그맨|배우|가수|패널|리포터|캐스터"
)

NAME_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})(?:\s+(?:전|현|신임|前|現))?(?:\s+[가-힣A-Za-z0-9·()]+){{0,4}}?\s+{ROLE_PREFIX_MODS}(?:{ROLE_WORDS})(?![가-힣])"
)
NAME_DIRECT_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})\s*(?:/\s*)?{ROLE_PREFIX_MODS}(?:{ROLE_WORDS})(?![가-힣])"
)

GENERIC_HASHTAGS = {
    "구독", "좋아요", "알림설정", "풀영상", "풀버전", "라이브", "생방송", "다시보기", "하이라이트",
    "유튜브", "라디오", "시사", "뉴스", "정치", "사회", "경제", "문화", "이슈", "오늘의뉴스", "실시간", "본방", "full", "live", "shorts", "쇼츠",
    "mbc", "kbs", "sbs", "cbs", "ytn", "bbs", "cpbc", "표준fm", "러브fm", "보이는라디오", "시사라디오", "라디오시사",
    "am", "fm", "radio", "mbcradio", "kbsradio", "kbs1radio", "cbsradio", "sbsradio", "ytnradio", "마봉춘", "1라디오",
    "959", "95.9", "97.3", "98.1", "103.5", "94.5", "91.9", "89.1",
    "민주당", "더불어민주당", "국민의힘", "국힘", "조국혁신당", "개혁신당", "진보당", "정의당", "더민주",
    "여당", "야당", "여야", "정치뉴스", "시사뉴스", "시사토크", "정치토크", "뉴스분석", "시사평론", "정치평론", "정치인", "국회의사당",
    "국회", "정부", "청와대", "용산", "대한민국", "한국", "오늘", "속보", "단독", "인터뷰", "토론", "브리핑",
    "뉴스공장", "겸손", "겸손은힘들다", "겸손방송국", "겸손브리핑", "겸손nsc", "nsc", "명랑사회", "pick", "생각", "퍼니포", "백세위원회", "트렌드를읽어주마",
    "뉴스쇼", "박성태의뉴스쇼", "박성태앵커", "댓꿀쇼", "시선집중", "김종배의시선집중",
    "정치쇼", "김태현의정치쇼", "뉴스명당", "장성철의뉴스명당", "전격시사", "kbs전격시사", "민티07", "민주당tv",
    "아침저널", "정혜승의아침저널", "매불쇼", "최욱의매불쇼", "뉴스바사삭", "바사삭", "오뉴완", "바삭한인터뷰", "점심시사", "점심뉴스", "mbc라디오시사", "질문하는기자",
    "시사천국", "김준일의시사천국", "뉴스하이킥", "이정민의뉴스하이킥", "한판승부", "박재홍의한판승부",
    "뉴스정면승부", "정면승부", "헬마장", "웰컴투헬마장", "정치인싸", "시사본부", "정관용의시사본부", "장르만여의도", "정영진",
    "오늘아침1라디오", "성공예감이대호입니다", "성공예감", "신성원의오늘세계", "오늘세계", "세상의모든정보", "라디오전국일주",
    "홍사훈쑈", "더뷰티플", "여의도숙려캠프", "뉴스연구소", "해장토론", "법률위원회", "데이터천국", "여의도외전", "한판브리핑", "뉴스브리핑", "천국의서재",
    "mbc라디오", "kbs라디오", "cbs라디오", "sbs라디오", "ytn라디오", "bbs라디오", "cpbc라디오", "mbc표준fm", "cbs표준fm", "kbs1라디오",
    "김어준", "박성태", "김종배", "김태현", "장성철", "정창준", "박영식", "정혜승", "최욱", "성지영", "이정주", "김준일", "이정민", "박재홍", "이동형", "임경빈", "이선영", "정관용",
}

NOISE_LINE_RE = re.compile(
    r"(구독|좋아요|알림\s*설정|댓글|후원|멤버십|광고\s*문의|제보\s*[:：]|홈페이지|다운로드|재생목록|인스타그램|페이스북|트위터|카카오톡?|톡채널|"
    r"저작권|무단\s*전재|재배포|copyright|http://|https://|www\.|mailto:|@|"
    r"출처를\s*명시|잘\s*보이는\s*크기|자막으로|영상\s*사용\s*시|2차\s*가공|본\s*영상의\s*출처|인용\s*시\s*출처|"
    r"문자\s*(?:참여|번호|상담|사연|접수)|단문\s*\d+원|장문\s*\d+원|짧은\s*글\s*\d+원|긴\s*글\s*\d+원|유료\s*문자|정보\s*이용료|샵\s*\d+|#\d{4}|"
    r"유튜브\s*검색|팟빵|애플\s*팟캐스트|스포티파이|공식\s*계정|협찬|제작\s*지원|시청해\s*주셔서|함께해\s*주셔서|많은\s*(?:시청|청취|관심|참여)|"
    r"오프닝\s*멘트|클로징\s*멘트|엔딩\s*곡|BGM|타임라인\s*안내|[♬♪♫🎵🎶]|"
    r"표준\s*FM\s*\d|러브\s*FM\s*\d|FM\s*\d{2,3}\.\d|\d{2,3}\.\d\s*MHz|미니\s*앱|레인보우\s*앱|고릴라\s*앱|콩\s*앱|보이는\s*라디오\s*안내|"
    r"다시\s*듣기|다시\s*보기\s*[:：]|매주\s*(?:월|평일|토)|평일\s*(?:오전|오후|아침|낮|저녁|밤)\s*\d{1,2}시|유튜브\s*라이브로|함께\s*하세요|"
    r"^\s*※|본\s*방송의\s*(?:내용|입장|견해)|본\s*영상은.*(?:협찬|광고)|유료\s*(?:협찬\s*)?광고|협찬\s*광고를?\s*포함|^[^가-힣A-Za-z0-9\n]{0,8}(?:방송|일시|시간|장소|제작진?|연출|조연출|PD|AD|FD|CP|EP|TD|CG|프로듀서|작가|구성|기술|음향|촬영|편집|디자인|디자이너|카메라|오퍼레이터|오퍼|엔지니어|자막|기획|스태프|스탭|진행|진행자|MC)\s*[:：]|핫딜|특가|할인|공구|공동구매|원육|함박스테이크|구매\s*링크|앱\s*구매|\d{1,3},\d{3}\s*원|뉴퍼마켓|광고요정|쿠폰|배송비)",
    re.IGNORECASE,
)

LEADING_DECOR_RE = re.compile(r"^(?:[\ufffd\ufe0e\ufe0f\u200b\ufeff☑✅✔■□▪▫▶▷►●○◎◉◈•◦◆◇★☆🔴🔵🟢🟡🟠🟣⚪⚫📌📍📢🎙️📻📺❤️🔥👉\-\*\s]+|[oO]\s+)+")
PART_HEADER_RE = re.compile(
    r"^(?:[\[\(【<〈]?\s*(?:제\s*)?(\d+(?:\s*[-~·]\s*\d+)?\s*부)(?:\s*\([^)]*\))?\s*[\]\)】>〉]?)\s*[:：\-–|]?\s*(.*)$"
)
TIME_PREFIX_RE = re.compile(r"^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–|/:]?\s*(.*)$")
FILLER_CHAPTER_RE = re.compile(
    r"^(?:오프닝|클로징|엔딩|인사|인사말|광고|노래|음악|오프닝\s*토크|사전\s*토크|마무리|예고|대기|대기\s*시간|대기화면|방송\s*시작|방송\s*종료|인트로|아웃트로|쉬는\s*시간|중간\s*광고|\d+부\s*끝|하이라이트|생방송|다시보기|출연)$",
    re.IGNORECASE,
)
BARE_CORNER_LINE_RE = re.compile(
    r"^(?:[\[\(【<]?\s*(?:뉴스\s*연구소|뉴스\s*브리핑|시사\s*브리핑|한판\s*브리핑|한판\s*직감|배추\s*한판|맥\s*짚기|거침없이\s*브리핑|뉴스왔당|겸손\s*pick(?:\s*하이라이트)?|김어준\s*생각|민티\s*Q|민티\s*GO!?|여의도\s*외전|여의도\s*숙려캠프|해장\s*토론|법률\s*위원회|데이터\s*천국|천국의\s*서재|여야\s*어때|사회\s*어때|언론\s*어때|사법\s*어때|스포츠\s*공장|겸손\s*NSC|퍼니포|백세\s*위원회|트렌드를\s*읽어주마|사이다\s*헤드라인|뉴스\s*원샷|직격\s*인터뷰|전격\s*인터뷰|집중\s*인터뷰|정치\s*토론|여야\s*맞수|뉴스\s*하이킥|하이킥\s*초대석|뉴스\s*본부|정치\s*인사이드|정치\s*인싸|팩트\s*천국|악마의\s*대변인들|상암동\s*한약방|정치\s*배치기|TK\s*향우회|머라카노!?)\s*[\]\)】>]?)$",
    re.IGNORECASE,
)
STATION_INTRO_LINE_RE = re.compile(
    r"^(?:(?:MBC|KBS|SBS|CBS|YTN|BBS|CPBC)\s*(?:표준\s*FM|러브\s*FM|1?\s*라디오)?\s*[〈<\[「]?(?:[가-힣A-Za-z0-9#\s·]{2,25})[〉>\]」]?\s*(?:생방송|라이브|LIVE|풀영상|\d{4}년?\s*\d{1,2}월\s*\d{1,2}일.*방송)?)$",
    re.IGNORECASE,
)
WEEKDAY_SCHEDULE_LINE_RE = re.compile(
    r"^[■□▪▫▶▷►●○◎◈•◦📌📍🔊\-\*\s]*(?:"
    r"[\(\[【<〈]\s*[월화수목금토일](?:\s*[,·ㆍ~/-]\s*[월화수목금토일])*\s*(?:요일)?\s*[\)\]】>〉]"
    r"|[월화수목금토일](?:\s*[,·ㆍ~/-]\s*[월화수목금토일])*\s*요일\s*[:：\-–]"
    r"|[월화수목금토일]\s*[\):：]"
    r"|요일별\s*(?:고정\s*)?(?:출연진?|패널|코너|라인업|안내)"
    r")",
    re.IGNORECASE,
)

STAFF_SECTION_HEADER_RE = re.compile(
    r"^[\[\(【<〈■□▪▫▶▷►●○◎◈•◦◆◇★☆🎥🎬📹📝🗒️🗒🎙️🎧💻⚙️🔧\-\*\s]*"
    r"(?:제작진?|제작\s*참여|스태프|스탭|크레딧|STAFF|CREDITS?)"
    r"[\]\)】>〉\s:：\-–]*$",
    re.IGNORECASE,
)
NON_STAFF_SECTION_HEADER_RE = re.compile(
    r"^[\[\(【<〈■□▪▫▶▷►●○◎◈•◦\-\*\s]*"
    r"(?:출연진?|패널|게스트|타임라인|목차|코너|주제|오늘의|1부|2부|3부|4부|진행\s*순서|인터뷰|토론)",
    re.IGNORECASE,
)
STAFF_ROLE_LABEL_RE = re.compile(
    r"^[^가-힣A-Za-z0-9\n]{0,10}"
    r"(?:(?:메인|서브|막내|구성|보조|책임|총괄|영상|촬영|편집|기술|음향|조명|미술|그래픽|자막|디지털|유튜브|라디오|현장|생방|라이브|방송|연출)?\s*"
    r"(?:PD|AD|FD|CP|EP|TD|CG|MD|프로듀서|연출|조연출|작가|구성|기술|음향|촬영|편집|디자인|디자이너|카메라|오퍼레이터|오퍼|엔지니어|자막|기획|제작진?|스태프|스탭|진행자?))"
    r"(?:\s*\([^)]{1,12}\))?\s*(?:[:：|]|(?=\s+[가-힣]{2,4}(?:\s*[,·•ㆍ]|\s*$)))",
    re.IGNORECASE,
)
STAFF_COLON_KEY_RE = re.compile(
    r"(?:\b(?:PD|AD|FD|CP|EP|TD|CG|MD)\b|프로듀서|연출|조연출|작가|구성|기술|음향|촬영|편집|디자인|디자이너|카메라|오퍼레이터|오퍼|엔지니어|자막|기획|제작진?|스태프|스탭|진행자?)",
    re.IGNORECASE,
)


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
    if is_live:
        return "LIVE"
    if sec is None or sec <= 0:
        return "집계중"
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def parse_duration_str_sec(dur_str):
    s = str(dur_str or "").strip()
    if not s or s.upper() == "LIVE" or ":" not in s:
        return 0
    parts = s.split(":")
    try:
        nums = [int(p) for p in parts]
    except Exception:
        return 0
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return 0


def is_shorts_text(title="", desc="", api_tags=None):
    if SHORTS_ONLY_RE.search(title or ""):
        return True
    if desc and SHORTS_ONLY_RE.search(desc):
        return True
    if api_tags:
        for t in api_tags:
            if SHORTS_ONLY_RE.search(str(t or "")):
                return True
    return False


def is_shorts_archive_rec(rec):
    if not isinstance(rec, dict) or rec.get("videoType") != "clip":
        return False
    if is_shorts_text(
        rec.get("title") or "",
        "",
        list(rec.get("hashtags") or []) + list(rec.get("ytTags") or []),
    ):
        return True
    sec = int(rec.get("durationSec") or 0) or parse_duration_str_sec(rec.get("duration"))
    if 0 < sec < MIN_CLIP_DURATION_SEC:
        return True
    return False


def is_live_video(v, now_dt=None):
    snippet = v.get("snippet") or {}
    state = snippet.get("liveBroadcastContent") or "none"
    details = v.get("liveStreamingDetails") or {}
    if details.get("actualEndTime"):
        return False
    if state == "upcoming":
        return False

    sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
    try:
        cv = int(details.get("concurrentViewers") or 0)
    except Exception:
        cv = 0

    now = now_dt or datetime.now(KST)
    start_iso = details.get("actualStartTime") or ""
    elapsed_sec = None
    if start_iso:
        try:
            start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
            elapsed_sec = (now - start_dt).total_seconds()
        except Exception:
            elapsed_sec = None

    # 1) 확정 재생시간(sec > 0)이 이미 부여됐다면 일반 라이브는 종료된 상태
    #    (단, 실제 유튜브 최초공개 프리미어가 재생 중일 때만 LIVE 인정)
    if sec > 0:
        if state == "live" and cv > 0 and elapsed_sec is not None and 0 <= elapsed_sec < sec + 60:
            return True
        return False

    # 2) duration == 0 이고 state == "live": 진짜 방송 중 (12시간 초과 좀비 스트림 제외)
    if state == "live":
        if elapsed_sec is not None and elapsed_sec > 12 * 3600 and cv <= 0:
            return False
        return True

    # 3) state == "none" 이고 duration == 0:
    #    방송 종료 직후 VOD 인코딩 중에는 actualEndTime이 잠시 비어 있을 수 있으므로,
    #    실제 동접자(cv > 0)가 있고 시작 10시간 이내일 때만 LIVE로 인정!
    if cv > 0 and (elapsed_sec is None or elapsed_sec <= 10 * 3600):
        return True

    return False


def get_video_ts(v):
    iso = (v.get("liveStreamingDetails") or {}).get("actualStartTime") or (v.get("snippet") or {}).get("publishedAt") or ""
    if not iso:
        return 0
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def get_video_kst_date(v):
    snippet = v.get("snippet") or {}
    details = v.get("liveStreamingDetails") or {}
    iso = details.get("actualStartTime") or snippet.get("publishedAt") or ""
    if not iso:
        return datetime.now(KST).strftime("%Y-%m-%d")
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST)
    # 실시간 스트림이 아닌 일반 업로드 VOD가 자정 직후(00~04시)에 올라온 경우 제목의 (12.21) / 12/21 날짜 우선 반영
    if not is_live_video(v) and not details.get("actualStartTime"):
        title = snippet.get("title") or ""
        m = re.search(r"(?:^|[^0-9])(1[0-2]|0?[1-9])[./월]\s*(3[01]|[12]\d|0?[1-9])(?:\s*일|\s*\(|[^0-9]|$)", title)
        if m:
            try:
                tm, td = int(m.group(1)), int(m.group(2))
                cand = dt.replace(month=tm, day=td)
                # 업로드 시각과 3일 이내 차이일 때만 제목 날짜 채택 (오탐 방지)
                if abs((dt - cand).days) <= 3:
                    return cand.strftime("%Y-%m-%d")
            except ValueError:
                pass
    return dt.strftime("%Y-%m-%d")


ROLE_END_RE = re.compile(rf"{ROLE_PREFIX_MODS}(?:{ROLE_WORDS})\s*$")
ROLE_ANY_RE = re.compile(rf"(?:{ROLE_WORDS})")
CAST_START_SYMBOL_RE = re.compile(r"^[▷▶►]")
CAST_LABEL_LINE_RE = re.compile(r"^(?:출연진?|고정\s*패널|패널|게스트|초대석|전화\s*연결|화상\s*연결|스튜디오\s*출연?|대담)\s*[:：]\s*(.+)$")
NICK_ALT_PY = r"거의없다|라이너|헬마우스|MC장원|기추자|슈카|재재|침착맨|궤도|알파고|호사카유지|호사카|타일러|알베르토|다니엘|줄리안|럭키|사유리|곽튜브|빠니보틀"
CAST_ITEM_ROLE_RE = re.compile(
    rf"^([가-힣]{{2,4}}|[A-Za-z]{{2}}[가-힣]{{2}}|{NICK_ALT_PY})"
    rf"(?:\s*\([^)]{{1,20}}\))?"
    rf"(?:\s*,\s*|\s+)"
    rf"((?:(?:전|현|신임|前|現)\s+)?(?:[가-힣A-Za-z0-9][가-힣A-Za-z0-9·ㆍ&()\/\-]*\s+){{0,5}}[가-힣A-Za-z0-9]{{0,12}}{ROLE_PREFIX_MODS}(?:{ROLE_WORDS}))\s*$"
)
CAST_COMMA_ROLE_RE = re.compile(
    rf"^([가-힣]{{2,4}}|[A-Za-z]{{2}}[가-힣]{{2}}|{NICK_ALT_PY})\s*,\s*"
    rf"((?:(?:전|현|신임|前|現)\s+)?(?:[가-힣A-Za-z0-9][가-힣A-Za-z0-9·ㆍ&()\/\-]*\s+){{0,5}}[가-힣A-Za-z0-9]{{0,12}}{ROLE_PREFIX_MODS}(?:{ROLE_WORDS}))\s*$"
)
CAST_DIRECT_ROLE_RE = re.compile(
    rf"^([가-힣]{{2,4}}|[A-Za-z]{{2}}[가-힣]{{2}}|{NICK_ALT_PY})\s*({ROLE_PREFIX_MODS}(?:{ROLE_WORDS}))\s*$"
)
INLINE_TRAILING_CAST_RE = re.compile(
    rf"\s+[-–—]\s+([가-힣]{{2,4}})\s+((?:(?:전|현|신임|前|現)\s+)?(?:[가-힣A-Za-z0-9·]+\s+){{0,4}}[가-힣A-Za-z0-9]{{0,10}}{ROLE_PREFIX_MODS}(?:{ROLE_WORDS}))\s*$"
)
SENTENCE_PUNCT_RE = re.compile(r'[?!"“”‘’…⋯]')

TOPIC_CONTENT_SIGNAL_RE = re.compile(
    r"([?!\"“”‘’…⋯]|외$|外$|통과|우려|지지율|탄핵|논란|의혹|공방|갈등|반발|확산|전망|분석|평가|파장|개혁|협상|회담|파병|시나리오|"
    r"과제|발언|폭로|가결|기각|선고|심판|출범|예고|위협|여론|정책|예산|관세|증시|코스피|집회|행진|총회|징계|재심|가처분|특검|"
    r"계엄|내란|사과|비판|규탄|충돌|압박|요구|추모|참사|갑질|방산|핵잠|철수|이전|파업|입당|탈당|공천|선거|투표|붕괴|균형발전|"
    r"경제|부동산|물가|환율|금리|투입|요금|올려야|대전환|흥행|스크린|참여작|풍경|구금|사태|반란|정권교체|공습|알고리즘|위험성|반응은|"
    r"폭격|기습|재시동|기조|선포설|도보행진|창당|기억식|사고|횡단보도|비상|포기|권리|추진|습관|인간|수능|결혼식|식당)"
)

BARE_BRACKET_ONLY_RE = re.compile(r"^(?:\[[^\]]{1,42}\]|\([^)]{1,42}\)|【[^】]{1,42}】|<[^>]{1,42}>|〈[^〉]{1,42}〉)$")
SHORT_CORNER_NAME_RE = re.compile(
    r"^(?:(?:[가-힣A-Za-z0-9:·\s]{1,20})(?:브리핑|인터뷰\d*|토론\d*|데이터랩|국회시점|시점|타임즈|TIMES|리포트|연구소|위원회|공장|뉴스왔당|이너:뷰|생각|외전|서재|어때|원샷|헤드라인|하이라이트|스페셜|픽|pick|뉴스|토크|클립|코너|집중|썰전|상담소|세계사|초대석|맞수|직감|본부|인사이드|인싸|Q|GO!?)|"
    r"JB\s*TIMES|MZ\s*브리핑|뉴스\s*인사이드|정치\s*인사이드|시사\s*인사이드|유튜브\s*연장방송.*|세계로\s*뻗을레오|거침없는\s*세계사|배추\s*한판|맥\s*짚기)$",
    re.IGNORECASE,
)
LEADING_BRACKET_TAG_RE = re.compile(r"^[\[\(【<〈]([^\]\)】>〉]{1,28})[\]\)】>〉]\s*[:：\-–|]?\s*(.+)$")


def clean_role_text(role_raw):
    r = str(role_raw or "").strip()
    if not r:
        return ""
    r = re.sub(r"\s*\((?:전화|화상|스튜디오|서면|음성)\s*연결?\)\s*$", "", r).strip()
    r = re.sub(r"^[/,:：\-–|·•\s]+|[/,:：\-–|·•\s]+$", "", r).strip()
    r = re.sub(r"\s+", " ", r)
    if len(r) > 34:
        r = r[:33].rstrip() + "…"
    return r


def merge_role(role_map, name, role_text):
    r = clean_role_text(role_text)
    if not name or not r:
        return
    prev = role_map.get(name) or ""
    if not prev or (len(r) > len(prev) and len(r) <= 34):
        role_map[name] = r


def normalize_person_name(token):
    raw = str(token or "").strip()
    if not raw:
        return ""
    if raw in DISAMBIGUATED_ALIASES or re.fullmatch(r"유승민\s*\(\s*[^)]*작가[^)]*\)", raw):
        return "유승민(작가)"
    t = re.sub(r"\([^)]*\)", "", raw).strip()
    t = re.sub(r"^[:：\-–|·•\s]+|[:：\-–|·•\s]+$", "", t).strip()
    if not t:
        return ""
    if t in KNOWN_NICKNAMES:
        return t
    if len(t) == 4 and re.fullmatch(r"[가-힣]{4}", t) and t[-1] in ("의", "씨", "님"):
        if not any(t.startswith(cs) for cs in COMPOUND_SURNAMES):
            t = t[:3]
    return t


def is_valid_person_name(token, host_names=None, allow_two_char=True):
    t = normalize_person_name(token)
    if not t:
        return False
    if host_names and t in host_names:
        return False
    if t in KNOWN_NICKNAMES or t in DISAMBIGUATED_ALIASES:
        return True
    if not re.fullmatch(r"[가-힣]{2,4}", t):
        return False
    if len(t) == 2 and not allow_two_char:
        return False
    if len(t) == 4 and not any(t.startswith(cs) for cs in COMPOUND_SURNAMES):
        return False
    if t in NON_NAME_WORDS:
        return False
    if any(t.endswith(suf) for suf in NON_NAME_SUFFIXES):
        return False
    if t[0] not in KOREAN_SURNAMES:
        return False
    if len(t) == 2 and t in BAD_TWO_CHAR:
        return False
    return True


def match_single_cast_item(seg, host_names=None):
    s = LEADING_DECOR_RE.sub("", seg or "").strip()
    s = re.sub(r"^[:：\-–|]+\s*", "", s).strip()
    s = re.sub(r"^(?:with|w/)\s+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"\s*\([^)]{1,22}\)\s*$", "", s).strip()
    if not s:
        return False, None, ""
    if re.fullmatch(r"(?:더\s*)?막내\s*작가", s):
        return True, None, ""
    for pat in (CAST_COMMA_ROLE_RE, CAST_ITEM_ROLE_RE, CAST_DIRECT_ROLE_RE):
        m = pat.match(s)
        if m:
            cand = normalize_person_name(m.group(1))
            role_txt = clean_role_text(m.group(2)) if m.lastindex and m.lastindex >= 2 else ""
            if is_valid_person_name(cand, host_names, allow_two_char=True):
                return True, cand, role_txt
            if host_names and cand in host_names:
                return True, None, ""
    return False, None, ""


def parse_plain_name_list(chunk, host_names=None):
    cleaned_chunk = re.sub(r"\s*[Xx×,·•ㆍ&+]\s*$", "", (chunk or "").strip())
    has_x_sep = bool(re.search(r"(?<=[가-힣A-Za-z0-9])\s*[Xx×]\s*(?=[가-힣A-Za-z0-9])", cleaned_chunk))
    parts = [p.strip() for p in re.split(r"[,·•ㆍ&+]|(?<=[가-힣A-Za-z0-9])\s*[Xx×]\s*(?=[가-힣A-Za-z0-9])", cleaned_chunk) if p.strip()]
    if not parts:
        return [], False, {}
    names = []
    roles = {}
    all_valid = True
    unmatched_short = 0
    has_long_unmatched = False
    for part in parts:
        p = LEADING_DECOR_RE.sub("", part).strip()
        p = re.sub(r"^[:：\-–|]+\s*", "", p).strip()
        if not p:
            continue
        m_plain = re.fullmatch(rf"([가-힣]{{2,4}}|[A-Za-z]{{2}}[가-힣]{{2}}|{NICK_ALT_PY})(?:\s*\(([^)]{{1,18}})\))?", p)
        if m_plain:
            cand = normalize_person_name(m_plain.group(1))
            paren_role = clean_role_text(m_plain.group(2) or "")
            if is_valid_person_name(cand, host_names, allow_two_char=True):
                names.append(cand)
                if paren_role and not re.search(r"\d{1,2}:\d{2}", paren_role):
                    merge_role(roles, cand, paren_role)
                continue
            elif host_names and cand in host_names:
                continue
        ok_m, cand_m, role_m = match_single_cast_item(p, host_names)
        if ok_m:
            if cand_m:
                names.append(cand_m)
                merge_role(roles, cand_m, role_m)
            continue
        all_valid = False
        if len(p) <= 8 and not SENTENCE_PUNCT_RE.search(p):
            unmatched_short += 1
        else:
            has_long_unmatched = True
    # X 체인이나 다수 나열에서 모르는 활동명·외국인 이름 1~2개 때문에 전체 출연진이 통째로 탈락하는 현상 방지
    mostly_valid = (
        len(names) >= 2
        and not has_long_unmatched
        and (has_x_sep or len(parts) >= 3)
        and len(names) >= (len(parts) - unmatched_short)
        and (len(names) / len(parts)) >= 0.5
    )
    return names, ((all_valid or mostly_valid) and len(names) > 0), roles


def parse_cast_line(raw_line, host_names=None, depth=0):
    raw = str(raw_line or "").strip()
    if not raw or depth > 2:
        return False, [], {}
    started_with_arrow = bool(CAST_START_SYMBOL_RE.match(raw))
    s = LEADING_DECOR_RE.sub("", raw).strip()
    s = TIME_PREFIX_RE.sub(r"\2", s).strip()
    s = re.sub(r"^[:：\-–|]+\s*", "", s).strip()
    s = re.sub(r"^(?:with|w/|출연)\s+", "", s, flags=re.IGNORECASE).strip()
    if not s:
        return False, [], {}

    if re.fullmatch(r"(?:더\s*)?막내\s*작가", s):
        return True, [], {}

    pm = PART_HEADER_RE.match(s)
    if pm and pm.group(2).strip():
        is_c_p, names_p, roles_p = parse_cast_line(pm.group(2).strip(), host_names, depth + 1)
        if is_c_p:
            return True, names_p, roles_p

    m_bt = LEADING_BRACKET_TAG_RE.match(s)
    if m_bt:
        rest_bt = m_bt.group(2).strip()
        if rest_bt:
            is_c, names_bt, roles_bt = parse_cast_line(rest_bt, host_names, depth + 1)
            if is_c:
                return True, names_bt, roles_bt

    m_lbl = CAST_LABEL_LINE_RE.match(s)
    if m_lbl:
        after = m_lbl.group(1).strip()
        _, names, roles = parse_cast_line(after, host_names, depth + 1)
        if not names:
            names, roles = extract_names_from_bracket_or_label(after, host_names)
        return True, names, roles

    m_colon = re.match(r"^([^:：]{2,26})\s*[:：]\s*(.+)$", s)
    if m_colon:
        left_c = m_colon.group(1).strip()
        right_c = m_colon.group(2).strip()
        if re.search(r"(광고|협찬|핫딜)", left_c) or STAFF_COLON_KEY_RE.search(left_c):
            return True, [], {}
        if right_c and len(left_c) <= 22 and not SENTENCE_PUNCT_RE.search(left_c):
            is_rc, names_rc, roles_rc = parse_cast_line(right_c, host_names, depth + 1)
            if is_rc:
                return True, names_rc, roles_rc
            rn_list, rn_valid, rn_roles = parse_plain_name_list(right_c, host_names)
            if rn_valid:
                return True, rn_list, rn_roles
            if not SENTENCE_PUNCT_RE.search(right_c) and re.fullmatch(r"[가-힣A-Za-z0-9]{2,8}", right_c):
                return True, [], {}

    if "/" in s:
        left, right = s.split("/", 1)
        left_s = left.strip()
        right_s = right.strip()
        if left_s and right_s and not re.search(r"[?!…⋯]$", right_s):
            left_names, left_all_valid, left_roles = parse_plain_name_list(left_s, host_names)
            if left_all_valid and (started_with_arrow or ROLE_ANY_RE.search(right_s)):
                if len(left_names) == 1:
                    merge_role(left_roles, left_names[0], right_s)
                return True, left_names, left_roles
            if started_with_arrow and host_names and normalize_person_name(left_s) in host_names:
                return True, [], {}

    if SENTENCE_PUNCT_RE.search(s) and not started_with_arrow:
        return False, [], {}

    if re.search(r"\s+(?:vs\.?|VS\.?|Vs\.?)\s+", s):
        vs_parts = [vp.strip() for vp in re.split(r"\s+(?:vs\.?|VS\.?|Vs\.?)\s+", s) if vp.strip()]
        vs_names = []
        vs_roles = {}
        vs_ok = 0
        for vp in vs_parts:
            ok_v, name_v, role_v = match_single_cast_item(vp, host_names)
            if ok_v:
                if name_v:
                    vs_names.append(name_v)
                    merge_role(vs_roles, name_v, role_v)
                vs_ok += 1
        if vs_ok == len(vs_parts) and vs_ok >= 2:
            return True, vs_names, vs_roles

    if "·" in s:
        dot_parts = [dp.strip() for dp in s.split("·") if dp.strip()]
        if len(dot_parts) >= 2:
            dot_names = []
            dot_roles = {}
            dot_ok = 0
            for dp in dot_parts:
                ok_d, name_d, role_d = match_single_cast_item(dp, host_names)
                if ok_d:
                    if name_d:
                        dot_names.append(name_d)
                        merge_role(dot_roles, name_d, role_d)
                    dot_ok += 1
                else:
                    pn_list, pn_ok, pn_roles = parse_plain_name_list(dp, host_names)
                    if pn_ok:
                        dot_names.extend(pn_list)
                        for k, v in pn_roles.items():
                            merge_role(dot_roles, k, v)
                        dot_ok += 1
            if dot_ok == len(dot_parts):
                return True, dot_names, dot_roles

    ok_single, name_single, role_single = match_single_cast_item(s, host_names)
    if ok_single:
        roles_out = {}
        if name_single:
            merge_role(roles_out, name_single, role_single)
        return True, ([name_single] if name_single else []), roles_out

    if re.search(r"[Xx×]", s):
        xn_list, xn_ok, xn_roles = parse_plain_name_list(s, host_names)
        if xn_ok and len(xn_list) >= 2:
            return True, xn_list, xn_roles

    segs = [x.strip() for x in re.split(r"[,&+]|\s+및\s+", s) if x.strip()]
    if segs:
        extracted = []
        ext_roles = {}
        matched_segs = 0
        for seg in segs:
            ok_s, name_s, role_s = match_single_cast_item(seg, host_names)
            if ok_s:
                if name_s:
                    extracted.append(name_s)
                    merge_role(ext_roles, name_s, role_s)
                matched_segs += 1
                continue
            sub_names, sub_all_valid, sub_roles = parse_plain_name_list(seg, host_names)
            if sub_all_valid and (started_with_arrow or len(sub_names) >= 2 or len(segs) >= 2):
                extracted.extend(sub_names)
                for k, v in sub_roles.items():
                    merge_role(ext_roles, k, v)
                matched_segs += 1
                continue
        if matched_segs == len(segs) and matched_segs > 0:
            return True, extracted, ext_roles
        if raw.startswith(("-", "•", "▪", "▷", "▶")) and len(segs) >= 3 and matched_segs >= len(segs) - 1:
            fallback_names = list(extracted)
            fallback_roles = dict(ext_roles)
            all_soft_ok = True
            for seg in segs:
                ok_s, _, _ = match_single_cast_item(seg, host_names)
                if ok_s:
                    continue
                sc = re.sub(r"\s*\([^)]{1,22}\)\s*$", "", LEADING_DECOR_RE.sub("", seg).strip()).strip()
                toks = sc.split()
                if 2 <= len(toks) <= 5 and len(sc) <= 30 and is_valid_person_name(toks[0], host_names, allow_two_char=True):
                    nm = normalize_person_name(toks[0])
                    fallback_names.append(nm)
                    merge_role(fallback_roles, nm, " ".join(toks[1:]))
                else:
                    all_soft_ok = False
                    break
            if all_soft_ok and fallback_names:
                return True, fallback_names, fallback_roles

    if started_with_arrow:
        toks = s.split()
        first_tok = toks[0] if toks else ""
        cand = normalize_person_name(first_tok)
        if is_valid_person_name(cand, host_names, allow_two_char=True):
            roles_f = {}
            if len(toks) >= 2:
                merge_role(roles_f, cand, " ".join(toks[1:]))
            return True, [cand], roles_f

    return False, [], {}


def extract_names_from_bracket_or_label(chunk, host_names=None):
    found = []
    roles = {}
    parts = re.split(r"[,·•ㆍ&+]|(?<=[가-힣A-Za-z0-9])\s*[Xx×]\s*(?=[가-힣A-Za-z0-9])", chunk or "")
    for part in parts:
        p = LEADING_DECOR_RE.sub("", part).strip()
        p = re.sub(r"^[:：\-–|]+\s*", "", p).strip()
        if not p:
            continue
        m_plain = re.fullmatch(rf"([가-힣]{{2,4}}|[A-Za-z]{{2}}[가-힣]{{2}}|{NICK_ALT_PY})(?:\s*\(([^)]{{1,18}})\))?", p)
        if m_plain:
            cand = normalize_person_name(m_plain.group(1))
            paren_r = clean_role_text(m_plain.group(2) or "")
            if is_valid_person_name(cand, host_names, allow_two_char=True):
                found.append(cand)
                if paren_r and not re.search(r"\d{1,2}:\d{2}", paren_r):
                    merge_role(roles, cand, paren_r)
            continue
        ok_m, cand, role_m = match_single_cast_item(p, host_names)
        if ok_m and cand:
            found.append(cand)
            merge_role(roles, cand, role_m)
            continue
    return found, roles


def extract_inline_slash_cast(raw_line, host_names=None):
    s = str(raw_line or "").strip()
    if " / " not in s:
        return s, [], {}
    left, right = s.rsplit(" / ", 1)
    if not left.strip() or not right.strip():
        return s, [], {}
    is_c, names, roles = parse_cast_line(right.strip(), host_names)
    if is_c and names:
        return left.strip(), names, roles
    return s, [], {}


def extract_panels_and_roles(title, desc, host="", channel_name="", past_hosts=None):
    host_names = set()
    if host:
        clean_host = re.sub(r"\([^)]*\)", "", host).strip()
        if clean_host:
            host_names.add(clean_host)
    for ph in (past_hosts or []):
        clean_ph = re.sub(r"\([^)]*\)", "", str(ph or "")).strip()
        if clean_ph:
            host_names.add(clean_ph)
    m_ch = re.match(r"^([가-힣]{2,4})의\s+", channel_name or "")
    if m_ch:
        host_names.add(m_ch.group(1))

    panels = []
    panel_roles = {}
    seen = set()

    def add_name(n, role_txt=""):
        cn = normalize_person_name(n)
        cn, role_adj = canonicalize_person_for_channel(cn, role_txt, channel_name=channel_name)
        if cn and is_valid_person_name(cn, host_names, allow_two_char=True):
            if cn not in seen:
                seen.add(cn)
                panels.append(cn)
            if role_adj:
                merge_role(panel_roles, cn, role_adj)

    in_staff_section = False
    staff_lines_seen = 0
    for raw_line in (desc or "").splitlines():
        st = raw_line.strip()
        if not st:
            if in_staff_section and staff_lines_seen > 0:
                in_staff_section = False
                staff_lines_seen = 0
            continue
        if STAFF_SECTION_HEADER_RE.match(st):
            in_staff_section = True
            staff_lines_seen = 0
            continue
        if in_staff_section:
            if NON_STAFF_SECTION_HEADER_RE.match(st) or st.startswith("#"):
                in_staff_section = False
                staff_lines_seen = 0
            else:
                staff_lines_seen += 1
                continue
        if st.startswith("#") or STAFF_ROLE_LABEL_RE.match(st) or NOISE_LINE_RE.search(st) or WEEKDAY_SCHEDULE_LINE_RE.match(st):
            continue
        is_cast, names, roles = parse_cast_line(raw_line, host_names)
        if is_cast:
            for n in names:
                add_name(n, roles.get(n, ""))
            continue
        _, slash_names, slash_roles = extract_inline_slash_cast(raw_line.strip(), host_names)
        if slash_names:
            for n in slash_names:
                add_name(n, slash_roles.get(n, ""))
        m_tail = INLINE_TRAILING_CAST_RE.search(raw_line.strip())
        if m_tail:
            add_name(m_tail.group(1), m_tail.group(2))
        for grp in re.findall(r"\(([^()]{2,60})\)", raw_line):
            if re.search(r"\d{1,2}:\d{2}", grp):
                continue
            b_names, b_roles = extract_names_from_bracket_or_label(grp, host_names)
            for n in b_names:
                add_name(n, b_roles.get(n, ""))

    title_str = title or ""
    for grp in re.findall(r"[\(\[]([^()\[\]]{2,90})[\)\]]", title_str):
        if re.search(r"\d{1,2}:\d{2}", grp) or len(grp) <= 2:
            continue
        b_names, b_roles = extract_names_from_bracket_or_label(grp, host_names)
        for n in b_names:
            add_name(n, b_roles.get(n, ""))

    for xchain in re.findall(rf"(?:[가-힣]{{2,4}}|{NICK_ALT_PY})(?:\s*[Xx×]\s*(?:[가-힣]{{2,4}}|{NICK_ALT_PY}))+", title_str):
        b_names, b_roles = extract_names_from_bracket_or_label(xchain, host_names)
        for n in b_names:
            add_name(n, b_roles.get(n, ""))

    for m_iv in re.finditer(r"(?<![가-힣])([가-힣]{2,4})\s+인터뷰(?![가-힣])", title_str):
        add_name(m_iv.group(1))

    # 제목의 파이프(| / ㅣ) 구간 및 'with ...' 구문에서 출연진·소속 추출 (예: 정관용의 시사본부, 김경일의 물음표)
    for t_seg in re.split(r"\s*[|ㅣ]\s*", title_str):
        t_clean = t_seg.strip()
        if not t_clean:
            continue
        is_c_t, names_t, roles_t = parse_cast_line(t_clean, host_names)
        if is_c_t and names_t:
            for n in names_t:
                add_name(n, roles_t.get(n, ""))
        m_with = re.search(r"\bwith\s+([^|ㅣ\[\]()]{2,45})$", t_clean, flags=re.IGNORECASE)
        if m_with:
            is_c_w, names_w, roles_w = parse_cast_line(m_with.group(1).strip(), host_names)
            if is_c_w and names_w:
                for n in names_w:
                    add_name(n, roles_w.get(n, ""))

    final_panels = panels[:25]
    final_roles = {n: panel_roles[n] for n in final_panels if n in panel_roles}
    return final_panels, final_roles


def extract_panels(title, desc, host="", channel_name=""):
    panels, _ = extract_panels_and_roles(title, desc, host=host, channel_name=channel_name)
    return panels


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

    for m in re.findall(r"#([가-힣A-Za-z0-9_]{2,20})", f"{desc or ''}\n{title or ''}"):
        add_tag(m)

    if len(tags) < 3 and api_tags:
        for t in api_tags:
            clean = re.sub(r"\s+", "", str(t))
            if len(clean) <= 14:
                add_tag(clean)
            if len(tags) >= 8:
                break

    return tags[:8]


def is_bare_corner_or_meta_line(s, raw_line="", host_names=None):
    if not s or len(s) < 3:
        return True
    if BARE_BRACKET_ONLY_RE.fullmatch(s):
        return True
    if STATION_INTRO_LINE_RE.fullmatch(s):
        return True
    if BARE_CORNER_LINE_RE.fullmatch(s):
        return True
    if FILLER_CHAPTER_RE.fullmatch(s):
        return True
    if SHORT_CORNER_NAME_RE.fullmatch(s) and not TOPIC_CONTENT_SIGNAL_RE.search(s):
        return True
    raw_had_circle = bool(re.match(r"^[◎○◈◉●•▪▫▶▷►]", (raw_line or "").strip()))
    if raw_had_circle and len(s) <= 22 and not TOPIC_CONTENT_SIGNAL_RE.search(s):
        return True
    is_cast, _, _ = parse_cast_line(raw_line or s, host_names)
    if is_cast:
        return True
    return False


def parse_description_full(title, desc, host="", channel_name="", api_tags=None, past_hosts=None):
    hashtags = extract_hashtags(title, desc, api_tags=api_tags, channel_name=channel_name)
    panels, panel_roles = extract_panels_and_roles(title, desc, host=host, channel_name=channel_name, past_hosts=past_hosts)

    host_names = set()
    if host:
        clean_host = re.sub(r"\([^)]*\)", "", host).strip()
        if clean_host:
            host_names.add(clean_host)
    m_ch = re.match(r"^([가-힣]{2,4})의\s+", channel_name or "")
    if m_ch:
        host_names.add(m_ch.group(1))

    raw_lines = [l.strip() for l in (desc or "").splitlines()]
    topics = []
    seen = set()

    in_staff_section = False
    staff_lines_seen = 0
    for line in raw_lines:
        if not line:
            if in_staff_section and staff_lines_seen > 0:
                in_staff_section = False
                staff_lines_seen = 0
            continue
        if STAFF_SECTION_HEADER_RE.match(line):
            in_staff_section = True
            staff_lines_seen = 0
            continue
        if in_staff_section:
            if NON_STAFF_SECTION_HEADER_RE.match(line) or line.startswith("#"):
                in_staff_section = False
                staff_lines_seen = 0
            else:
                staff_lines_seen += 1
                continue
        if STAFF_ROLE_LABEL_RE.match(line):
            continue
        if re.fullmatch(r"[\-=*_~·•━─═\s]{3,}", line):
            continue
        if WEEKDAY_SCHEDULE_LINE_RE.match(line):
            continue
        if re.fullmatch(r"(?:\s*#[가-힣A-Za-z0-9_]+)+\s*", line):
            continue
        line_no_hash = re.sub(r"(?:\s+#[가-힣A-Za-z0-9_]+)+\s*$", "", line).strip()
        if not line_no_hash or NOISE_LINE_RE.search(line_no_hash):
            continue

        is_cast, _, _ = parse_cast_line(line_no_hash, host_names)
        if is_cast:
            continue

        s = LEADING_DECOR_RE.sub("", line_no_hash).strip()
        if not s or len(s) < 3:
            continue

        tm = TIME_PREFIX_RE.match(s)
        if tm:
            s = tm.group(2).strip()
        if not s or len(s) < 3:
            continue

        pm = PART_HEADER_RE.match(s)
        if pm:
            s = pm.group(2).strip()
            s = LEADING_DECOR_RE.sub("", s).strip()
            if not s or len(s) < 4:
                continue

        if re.match(r"^(?:\d{4}년?\s*)?\d{1,2}월\s*\d{1,2}일(?:\s*(?:\([월화수목금토일]\)|[월화수목금토일]요일))?", s) and len(s) < 52:
            continue
        if re.match(r"^\d{1,2}/\d{1,2}\s*\([월화수목금토일]\)", s) and len(s) < 40:
            continue
        if channel_name and re.sub(r"\s+", "", s) == re.sub(r"\s+", "", channel_name):
            continue
        if title and re.sub(r"\s+", "", s) == re.sub(r"\s+", "", title):
            continue
        if re.match(r"^(?:출연진?|고정\s*패널|패널|게스트|진행자?|대담)\s*[:：]", s):
            continue

        s = re.sub(r"^[:：\-–|]\s*", "", s).strip()

        m_lt = LEADING_BRACKET_TAG_RE.match(s)
        if m_lt:
            rest_after_tag = m_lt.group(2).strip()
            if rest_after_tag and not is_bare_corner_or_meta_line(rest_after_tag, raw_line=rest_after_tag, host_names=host_names):
                s = rest_after_tag
            else:
                continue

        if is_bare_corner_or_meta_line(s, raw_line=line_no_hash, host_names=host_names):
            continue

        s, _, _ = extract_inline_slash_cast(s, host_names)
        s = INLINE_TRAILING_CAST_RE.sub("", s).strip()
        s = re.sub(r"^\d{1,2}(?:-\d{1,2})?\.\s*", "", s).strip()
        if not s or len(s) < 5:
            continue

        dedup_key = re.sub(r"\s+", "", s)[:45]
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        topics.append(s[:220])
        if len(topics) >= 24:
            break

    if not topics and title:
        title_clean = re.sub(r"^\s*(?:🔴|🔵|🟢|LIVE|\[[^\]]{1,22}\])\s*", "", title, flags=re.IGNORECASE).strip()
        parts = [p.strip() for p in re.split(r"\s+[/|ㅣ]\s+|\s*[|ㅣ]\s*", title_clean) if len(p.strip()) >= 5]
        topics = parts[:6] if len(parts) >= 2 else [title_clean[:200]]

    return panels, topics, hashtags, panel_roles


def parse_description(title, desc, host="", channel_name="", api_tags=None):
    panels, topics, hashtags, _ = parse_description_full(title, desc, host=host, channel_name=channel_name, api_tags=api_tags)
    return panels, topics, hashtags


def fetch_channel_avatars(channel_ids):
    cids = [cid for cid in dict.fromkeys(channel_ids) if cid and str(cid).startswith("UC")]
    out = {}
    for start in range(0, len(cids), 50):
        batch = cids[start:start + 50]
        cq = urllib.parse.urlencode({
            "part": "snippet",
            "id": ",".join(batch),
            "key": API_KEY,
        })
        try:
            data = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
            for item in data.get("items") or []:
                thumbs = (item.get("snippet") or {}).get("thumbnails") or {}
                url = (thumbs.get("default") or thumbs.get("medium") or thumbs.get("high") or {}).get("url") or ""
                if url:
                    out[item["id"]] = url
        except Exception:
            pass
    return out


def fetch_videos_by_ids(video_ids, cache_by_id):
    need = [vid for vid in dict.fromkeys(video_ids) if vid and vid not in cache_by_id]
    for start in range(0, len(need), 50):
        batch = need[start:start + 50]
        vq = urllib.parse.urlencode({
            "part": "snippet,contentDetails,liveStreamingDetails,statistics",
            "id": ",".join(batch),
            "key": API_KEY,
        })
        try:
            v_data = api_get(f"https://www.googleapis.com/youtube/v3/videos?{vq}")
            for item in v_data.get("items") or []:
                cache_by_id[item["id"]] = item
        except Exception:
            pass
    return {vid: cache_by_id[vid] for vid in video_ids if vid in cache_by_id}



def fetch_top_comments(video_id, cache_comments, max_comments=3):
    if not video_id:
        return []
    if video_id in cache_comments:
        return cache_comments[video_id]
    q = urllib.parse.urlencode({
        "part": "snippet",
        "videoId": video_id,
        "order": "relevance",
        "maxResults": 12,
        "textFormat": "plainText",
        "key": API_KEY,
    })
    try:
        data = api_get(f"https://www.googleapis.com/youtube/v3/commentThreads?{q}")
    except Exception:
        cache_comments[video_id] = []
        return []

    results = []
    seen = set()
    for item in data.get("items") or []:
        top = ((item.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
        raw_text = (top.get("textDisplay") or "").strip()
        if not raw_text:
            continue
        # 링크/스팸/너무 짧은 댓글 제외
        if re.search(r"(https?://|www\.|카톡|오픈채팅|리딩방|무료\s*상담)", raw_text, re.IGNORECASE):
            continue
        clean = re.sub(r"\s+", " ", raw_text).strip()
        if len(clean) < 10:
            continue
        key = clean[:30]
        if key in seen:
            continue
        seen.add(key)
        author = (top.get("authorDisplayName") or "시청자").lstrip("@").strip()
        likes = int(top.get("likeCount") or 0)
        results.append({
            "author": author[:18],
            "text": clean[:110] + ("…" if len(clean) > 110 else ""),
            "likes": likes,
        })
        if len(results) >= max_comments:
            break

    cache_comments[video_id] = results
    return results


def fetch_playlist_videos(playlist_id, max_results, pl_cache, vid_cache, max_pages=1, stop_before_date=""):
    if not playlist_id:
        return []
    cache_key = (playlist_id, max_pages, stop_before_date or "")
    if cache_key in pl_cache:
        return pl_cache[cache_key]

    vids = []
    page_token = ""
    per_page = min(max(int(max_results or 50), 1), 50)
    for _ in range(max_pages):
        params = {
            "part": "snippet,contentDetails",
            "maxResults": per_page,
            "playlistId": playlist_id,
            "key": API_KEY,
        }
        if page_token:
            params["pageToken"] = page_token
        q = urllib.parse.urlencode(params)
        try:
            pl_data = api_get(f"https://www.googleapis.com/youtube/v3/playlistItems?{q}")
        except Exception:
            break
        page_items = pl_data.get("items") or []
        oldest_pub_date = ""
        for it in page_items:
            vid = (it.get("contentDetails") or {}).get("videoId") or ((it.get("snippet") or {}).get("resourceId") or {}).get("videoId")
            if vid and vid not in vids:
                vids.append(vid)
            pub_iso = (it.get("contentDetails") or {}).get("videoPublishedAt") or (it.get("snippet") or {}).get("publishedAt") or ""
            if pub_iso:
                pdate = pub_iso[:10]
                if not oldest_pub_date or pdate < oldest_pub_date:
                    oldest_pub_date = pdate
        page_token = pl_data.get("nextPageToken") or ""
        if not page_token:
            break
        if stop_before_date and oldest_pub_date and oldest_pub_date < stop_before_date:
            break

    if not vids:
        pl_cache[cache_key] = []
        return []

    vmap = fetch_videos_by_ids(vids, vid_cache)
    items = sorted(vmap.values(), key=get_video_ts, reverse=True)
    pl_cache[cache_key] = items
    return items


def playlist_item_maybe_matches_any(title, desc, ch_list, tier="uploads"):
    """videos.list 호출 전에 playlistItems 제목/설명글만으로 쇼츠·타 프로그램 사전 필터링 (API 할당량 대폭 절약)"""
    if tier == "playlist":
        return True
    if not ch_list:
        return False
    # UULV(실시간 탭)은 쇼츠가 없고 항목 수도 적으므로 모두 통과, UU(전체 업로드)는 쇼츠 즉시 제외
    if tier == "uploads" and is_shorts_text(title, desc):
        return False
    title_norm = norm_match_text(title)
    desc_norm = norm_match_text((desc or "")[:400])
    if re.search(r"실시간\s*스트리밍|24시간\s*(?:실시간|라이브|스트리밍)|24/7", title or "", re.IGNORECASE):
        return False

    for ch in ch_list:
        ch_id = ch.get("id") or ""
        if ch_id in DEDICATED_CHANNEL_IDS or ch.get("strictKeywordMatch") is False:
            return True
        hard_excludes = HARD_EXCLUDE_BY_CHANNEL.get(ch_id) or ()
        if any(norm_match_text(he) in title_norm for he in hard_excludes):
            continue
        match_kws = list(ch.get("matchKeywords") or [ch.get("name", "").split()[-1]])
        if ch_id == "cbs-asklive":
            match_kws.extend(["질문하는기자", "질문하는 기자", "이정주"])
        elif ch_id == "ytn-jeongmyeon":
            match_kws.extend(["정면승부", "이동형", "🟢"])
        elif ch_id == "ytn-myungdang":
            match_kws.extend(["뉴스명당", "장성철", "🔵"])
        elif ch_id == "humble-factory":
            match_kws.extend(["겸손", "김어준"])
        if any(norm_match_text(mk) and norm_match_text(mk) in title_norm for mk in match_kws):
            return True
        desc_kws = DESC_MATCH_BY_CHANNEL.get(ch_id) or ()
        if any(norm_match_text(dk) in desc_norm for dk in desc_kws):
            return True
    return False


def fetch_playlist_videos_deep(
    playlist_id,
    ch_list,
    vid_cache,
    max_pages=160,
    stop_before_date="",
    existing_old_vids=None,
    d_rich_keep="",
    tier="uploads",
):
    """6개월(180일) 과거 데이터 1회 깊은 백필 전용: 사전 필터링 + 기수집 영상 스킵으로 API 유닛 최소화"""
    if not playlist_id:
        return [], True, 0

    existing_old = existing_old_vids or set()
    candidate_vids = []
    seen_vids = set()
    page_token = ""
    pages_used = 0
    reached_end_or_cutoff = False

    for _ in range(max_pages):
        params = {
            "part": "snippet,contentDetails",
            "maxResults": 50,
            "playlistId": playlist_id,
            "key": API_KEY,
        }
        if page_token:
            params["pageToken"] = page_token
        q = urllib.parse.urlencode(params)
        try:
            pl_data = api_get(f"https://www.googleapis.com/youtube/v3/playlistItems?{q}")
        except Exception:
            break
        pages_used += 1
        page_items = pl_data.get("items") or []
        if not page_items:
            reached_end_or_cutoff = True
            break

        oldest_pub_date = ""
        for it in page_items:
            cd = it.get("contentDetails") or {}
            sn = it.get("snippet") or {}
            vid = cd.get("videoId") or (sn.get("resourceId") or {}).get("videoId")
            pub_iso = cd.get("videoPublishedAt") or sn.get("publishedAt") or ""
            pdate = pub_iso[:10] if pub_iso else ""
            if pdate and (not oldest_pub_date or pdate < oldest_pub_date):
                oldest_pub_date = pdate
            if not vid or vid in seen_vids:
                continue
            seen_vids.add(vid)
            if stop_before_date and pdate and pdate < stop_before_date:
                continue
            # 35일 이전 기록 중 이미 아카이브에 정상 저장된 영상은 videos.list 재조회 생략
            if vid in existing_old and d_rich_keep and pdate and pdate < d_rich_keep:
                continue
            if not playlist_item_maybe_matches_any(sn.get("title") or "", sn.get("description") or "", ch_list, tier=tier):
                continue
            candidate_vids.append(vid)

        page_token = pl_data.get("nextPageToken") or ""
        if not page_token:
            reached_end_or_cutoff = True
            break
        if stop_before_date and oldest_pub_date and oldest_pub_date < stop_before_date:
            reached_end_or_cutoff = True
            break
    else:
        # max_pages 상한(예: 160페이지=8,000개)까지 정상 탐색 완료
        reached_end_or_cutoff = True

    if not candidate_vids:
        return [], reached_end_or_cutoff, pages_used

    vmap = fetch_videos_by_ids(candidate_vids, vid_cache)
    items = sorted(vmap.values(), key=get_video_ts, reverse=True)
    return items, reached_end_or_cutoff, pages_used


DEDICATED_CHANNEL_IDS = {"maebulshow", "bbs-morning", "cbs-hanpan"}

# 같은 유튜브 채널에 평일/주말·아침/저녁 프로그램이 공존할 때 상호 침범을 원천 차단하는 절대 제외 키워드
HARD_EXCLUDE_BY_CHANNEL = {
    "cbs-newsshow": ("주말뉴스쇼", "주말 뉴스쇼", "손수호의주말뉴스쇼"),
    "cbs-weekend-newsshow": ("박성태", "김현정", "댓꿀쇼", "박성태의뉴스쇼"),
    "mbc-highkick": ("김치형", "주말김치형", "주말뉴스하이킥", "김치형의뉴스하이킥"),
    "mbc-weekend-highkick": ("이정민", "이정민의뉴스하이킥", "시선집중", "바사삭", "헬마장", "정치인싸", "물음표"),
    "mbc-questionmark": ("시선집중", "하이킥", "바사삭", "헬마장", "정치인싸"),
    "ytn-jeongmyeon": ("뉴스명당", "장성철", "🔵", "슬기로운", "이슈&피플", "김준우"),
    "ytn-myungdang": ("정면승부", "이동형", "🟢"),
}

# 제목에 프로그램명이 생략돼도 설명글 앞부분(400자)에 공식 프로그램명이 명시되는 경우 보조 매칭
DESC_MATCH_BY_CHANNEL = {
    "ytn-jeongmyeon": ("이동형의뉴스정면승부", "뉴스정면승부"),
    "ytn-myungdang": ("장성철의뉴스명당", "뉴스명당"),
    "cbs-asklive": ("이정주의질문하는기자", "질문하는기자"),
    "cbs-weekend-newsshow": ("손수호의주말뉴스쇼", "주말뉴스쇼"),
    "kbs-sisabonbu": ("정관용의시사본부",),
    "mbc-weekend-highkick": ("김치형의뉴스하이킥",),
    "mbc-questionmark": ("김경일의물음표",),
}

# 토/일 전용 주말 방송(평일 (월)~(금) 방송 절대 차단) vs 평일 전용 공유채널 방송(주말 (토)/(일) 차단)
PURE_WEEKEND_SHOW_IDS = {"cbs-weekend-newsshow", "kbs-sisabonbu", "mbc-weekend-highkick", "mbc-inssa"}
PURE_WEEKDAY_SHARED_IDS = {"cbs-newsshow", "mbc-highkick", "ytn-myungdang", "ytn-jeongmyeon"}
WEEKDAY_TITLE_MARK_RE = re.compile(r"(?:\(\s*[월화수목금]\s*\)|[월화수목금]요일)")
WEEKEND_TITLE_MARK_RE = re.compile(r"(?:\(\s*[토일]\s*\)|[토일]요일)")

# 같은 유튜브 스트림을 앞 프로그램이 끝내고 뒤 프로그램이 이어받는(Relay) 규칙
# MBC 라디오(UCTTmtS2ljy1vyl_s-d_LEHQ): 평일 17:00~18:00 웰컴투 헬마장 -> 18:05~20:00 이정민의 뉴스하이킥
MBC_RADIO_CHANNEL_ID = "UCTTmtS2ljy1vyl_s-d_LEHQ"


def is_mbc_highkick_live_window(now_dt=None):
    dt = now_dt or datetime.now(KST)
    if dt.weekday() >= 5:  # 토/일 제외
        return False
    mins = dt.hour * 60 + dt.minute
    return (18 * 60 + 4) <= mins <= (20 * 60 + 20)


def is_mbc_helma_live_window(now_dt=None):
    dt = now_dt or datetime.now(KST)
    if dt.weekday() >= 5:
        return False
    mins = dt.hour * 60 + dt.minute
    return (16 * 60 + 50) <= mins <= (18 * 60 + 3)


def norm_match_text(s):
    return re.sub(r"[\s\u00a0\u200b]+", "", str(s or "")).lower()


BROADCASTER_FAMILY_TOKENS = {
    "cbs-asklive": ("cbs", "노컷", "nocut", "질문하는"),
    "cbs-newsshow": ("cbs", "뉴스쇼"),
    "cbs-weekend-newsshow": ("cbs", "뉴스쇼", "주말뉴스쇼"),
    "cbs-hanpan": ("cbs", "한판승부"),
    "mbc-": ("mbc", "마봉춘", "시선집중", "하이킥", "바사삭", "헬마장", "정치인싸"),
    "kbs-": ("kbs", "전격시사", "시사본부"),
    "sbs-": ("sbs", "정치쇼"),
    "ytn-": ("ytn", "뉴스명당", "정면승부"),
    "cpbc-": ("cpbc", "평화", "시사천국"),
    "bbs-": ("bbs", "불교", "아침저널"),
    "maebulshow": ("매불쇼", "팟빵", "최욱"),
    "humble-factory": ("겸손", "김어준", "뉴스공장"),
    "minjoo-tv": ("더불어민주당", "민주당", "델리민주", "민티"),
}


def channel_title_matches_family(ch, channel_title):
    ct = norm_match_text(channel_title)
    if not ct:
        return False
    cid_key = ch.get("id") or ""
    for prefix, toks in BROADCASTER_FAMILY_TOKENS.items():
        if cid_key == prefix or (prefix.endswith("-") and cid_key.startswith(prefix)):
            return any(norm_match_text(t) in ct for t in toks)
    bc = norm_match_text(ch.get("broadcaster") or "").replace("라디오", "").replace("유튜브", "").replace("표준fm", "").replace("러브fm", "")
    nm = norm_match_text(ch.get("name") or "")
    return (bc and len(bc) >= 2 and bc in ct) or (nm and len(nm) >= 3 and nm in ct)


def video_matches_channel(v, ch, tier, for_clip=False, now_dt=None):
    snippet = v.get("snippet") or {}
    if snippet.get("liveBroadcastContent") == "upcoming":
        return False
    title = snippet.get("title") or ""
    desc_head = (snippet.get("description") or "")[:400]
    title_norm = norm_match_text(title)
    desc_norm = norm_match_text(desc_head)
    live = is_live_video(v, now_dt=now_dt)

    if for_clip:
        if is_shorts_text(title, snippet.get("description") or "", snippet.get("tags") or []) or re.search(r"실시간\s*스트리밍|24시간", title):
            return False
    else:
        if EXCLUDE_TITLE_RE.search(title):
            return False

    ch_id = ch.get("id") or ""
    yt_cid = ch.get("channelId") or ""
    match_kws = list(ch.get("matchKeywords") or [ch.get("name", "").split()[-1]])
    if ch_id == "cbs-asklive":
        for extra in ("질문하는기자", "질문하는 기자"):
            if extra not in match_kws:
                match_kws.append(extra)
    elif ch_id == "ytn-jeongmyeon":
        for extra in ("정면승부", "이동형", "🟢"):
            if extra not in match_kws:
                match_kws.append(extra)
    elif ch_id == "ytn-myungdang":
        for extra in ("뉴스명당", "장성철", "🔵"):
            if extra not in match_kws:
                match_kws.append(extra)
    if for_clip and ch_id == "humble-factory":
        for extra in ("겸손", "김어준"):
            if extra not in match_kws:
                match_kws.append(extra)

    exclude_kws = list(ch.get("excludeKeywords") or [])
    if for_clip:
        exclude_kws = [ek for ek in exclude_kws if ek not in CLIP_ONLY_EXCLUDE_WORDS]

    # 평일/주말 자매 프로그램 절대 제외 (제목 + 설명글 앞부분 모두 검사)
    hard_excludes = HARD_EXCLUDE_BY_CHANNEL.get(ch_id) or ()
    if any(norm_match_text(he) in title_norm for he in hard_excludes):
        return False
    if any(len(norm_match_text(he)) >= 5 and norm_match_text(he) in desc_norm for he in hard_excludes):
        return False

    # 주말 전용 방송이 평일 (월)~(금) 영상을, 평일 공유채널 방송이 주말 (토)/(일) 영상을 가져오는 사고 원천 차단
    if ch_id in PURE_WEEKEND_SHOW_IDS and WEEKDAY_TITLE_MARK_RE.search(title):
        return False
    if ch_id in PURE_WEEKDAY_SHARED_IDS and WEEKEND_TITLE_MARK_RE.search(title):
        return False

    # MBC 라디오 저녁 스트림 이어받기(웰컴투 헬마장 -> 이정민의 뉴스하이킥) 규칙
    if live and yt_cid == MBC_RADIO_CHANNEL_ID:
        if ch_id == "mbc-helma" and is_mbc_highkick_live_window(now_dt):
            return False
        if ch_id == "mbc-highkick" and is_mbc_highkick_live_window(now_dt):
            if any(ek in title_norm for ek in ("시선집중", "바사삭", "정치인싸")):
                return False
            if any(kw in title_norm for kw in ("하이킥", "헬마장", "mbc", "라디오")):
                return True
        if ch_id == "mbc-highkick" and is_mbc_helma_live_window(now_dt):
            if "헬마장" in title_norm and "하이킥" not in title_norm:
                return False

    if ch_id == "mbc-highkick" and (now_dt or datetime.now(KST)).weekday() >= 5 and live and "이정민" not in title_norm:
        return False
    if ch_id == "mbc-weekend-highkick" and (now_dt or datetime.now(KST)).weekday() < 5 and live and "김치형" not in title_norm:
        return False

    # 공백·유니코드 특수공백 무시 매칭 ('질문하는 기자' == '질문하는기자')
    has_match = any(norm_match_text(mk) and norm_match_text(mk) in title_norm for mk in match_kws)
    # 제목에 프로그램명이 생략된 경우(예: YTN 이동형의 뉴스정면승부) 설명글 앞부분으로 보조 매칭
    if not has_match:
        desc_kws = DESC_MATCH_BY_CHANNEL.get(ch_id) or ()
        if any(norm_match_text(dk) in desc_norm for dk in desc_kws):
            has_match = True
    # cbs-asklive 보조: 제목에 '이정주' 포함 + (LIVE 또는 25분 이상 장편)이면 질문하는 기자로 인정
    if not has_match and ch_id == "cbs-asklive" and not for_clip and "이정주" in title_norm:
        sec_chk = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
        if live or sec_chk >= 1500:
            has_match = True

    has_exclude = any(norm_match_text(ek) and norm_match_text(ek) in title_norm for ek in exclude_kws)
    if has_exclude and not has_match:
        return False

    is_dedicated = ch_id in DEDICATED_CHANNEL_IDS
    skip_kw = (tier == "playlist") or (ch.get("strictKeywordMatch") is False) or is_dedicated
    if for_clip and ch_id == "humble-factory":
        skip_kw = False
    if not skip_kw and not has_match:
        return False
    return True


def is_stored_channel_video_valid(ch, current_vmap, now_dt=None):
    """현재 channels.json에 저장된 영상이 이 채널의 정상 영상인지 검증 (24시간 스트림·평일/주말 뒤바뀜 자동 복구용)"""
    vid = ch.get("videoId") or ""
    if not vid:
        return False
    title_saved = ch.get("title") or ""
    if EXCLUDE_TITLE_RE.search(title_saved):
        return False
    v = current_vmap.get(vid)
    if v:
        if not video_matches_channel(v, ch, tier="uploads", for_clip=False, now_dt=now_dt):
            return False
        ch_id = ch.get("id") or ""
        if ch_id in PURE_WEEKEND_SHOW_IDS and WEEKDAY_TITLE_MARK_RE.search((v.get("snippet") or {}).get("title") or ""):
            return False
    return True


def find_live_match(videos, ch, tier="streams", now_dt=None):
    for v in (videos or []):
        if not is_live_video(v, now_dt=now_dt):
            continue
        if video_matches_channel(v, ch, tier, for_clip=False, now_dt=now_dt):
            return v
    return None


def score_full_candidate(v, now_dt=None, ch=None):
    """같은 날짜 여러 후보 중 진짜 풀영상(라이브 > 50분+ > 스트림 다시보기/35분+ > FULL 20분+ > 지정 minDurationSec) 우선 랭킹"""
    title = (v.get("snippet") or {}).get("title") or ""
    sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
    has_stream = bool((v.get("liveStreamingDetails") or {}).get("actualStartTime"))
    live = is_live_video(v, now_dt=now_dt)
    just_finished = has_stream and sec == 0
    bdate = get_video_kst_date(v)
    ts = get_video_ts(v)
    min_sec = int((ch or {}).get("minDurationSec") or 0)

    if live:
        quality = 4
    elif just_finished or sec >= 3000:
        quality = 3
    elif (FULL_TITLE_RE.search(title) and sec >= 1800) or (has_stream and sec >= 1200) or sec >= 2100:
        quality = 2
    elif (FULL_TITLE_RE.search(title) and sec >= 1200) or (min_sec > 0 and sec >= min_sec):
        quality = 1
    else:
        return None
    return (1 if live else 0, bdate, quality, sec, ts)


def find_match(videos, ch, tier, allow_short_fallback=False, now_dt=None):
    candidates = [v for v in (videos or []) if video_matches_channel(v, ch, tier, for_clip=False, now_dt=now_dt)]

    scored = []
    for v in candidates:
        sc = score_full_candidate(v, now_dt=now_dt, ch=ch)
        if sc is not None:
            scored.append((sc, v))
    if scored:
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]

    if allow_short_fallback:
        for v in candidates:
            sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
            if sec >= 180:
                return v
        if candidates:
            return candidates[0]
    return None


def is_scheduled_today_and_started(ch, now_dt):
    sched = str(ch.get("schedule") or "")
    wd = now_dt.weekday()  # 0=Mon .. 6=Sun
    is_day = True
    if "월~목" in sched:
        is_day = wd in (0, 1, 2, 3)
    elif "월~금" in sched or "평일" in sched:
        is_day = wd in (0, 1, 2, 3, 4)
    elif "토·일" in sched or "주말" in sched:
        is_day = wd in (5, 6)
    elif re.match(r"^\s*토(?:요일)?\b", sched):
        is_day = wd == 5
    elif re.match(r"^\s*일(?:요일)?\b", sched):
        is_day = wd == 6
    if not is_day:
        return False
    m = re.search(r"([01]?\d|2[0-3]):([0-5]\d)", sched)
    if not m:
        return False
    start_min = int(m.group(1)) * 60 + int(m.group(2))
    now_min = now_dt.hour * 60 + now_dt.minute
    return (start_min + 15) <= now_min <= (23 * 60 + 30)


def try_search_fallback(ch, today_kst, vid_cache, now_dt):
    """UULV/PL/UU 모두에서 오늘 방송을 놓쳤을 때만 제한적 search.list 보완 (공식 채널군 검증 필수)"""
    q_text = str(ch.get("name") or "").strip()
    if ch.get("id") == "cbs-asklive":
        q_text = "이정주의 질문하는 기자"
    elif ch.get("id") == "maebulshow":
        q_text = "최욱의 매불쇼"
    if not q_text:
        return None
    start_of_day = datetime.strptime(today_kst, "%Y-%m-%d").replace(tzinfo=KST).astimezone(timezone.utc)
    published_after = start_of_day.strftime("%Y-%m-%dT%H:%M:%SZ")
    sq = urllib.parse.urlencode({
        "part": "snippet",
        "type": "video",
        "q": q_text,
        "order": "date",
        "publishedAfter": published_after,
        "maxResults": 10,
        "key": API_KEY,
    })
    try:
        sdata = api_get(f"https://www.googleapis.com/youtube/v3/search?{sq}")
    except Exception:
        return None
    vids = [
        ((it.get("id") or {}).get("videoId"))
        for it in (sdata.get("items") or [])
        if ((it.get("id") or {}).get("videoId"))
    ]
    if not vids:
        return None
    vmap = fetch_videos_by_ids(vids, vid_cache)
    valid = []
    for v in vmap.values():
        sn = v.get("snippet") or {}
        if not channel_title_matches_family(ch, sn.get("channelTitle") or ""):
            continue
        if not video_matches_channel(v, ch, tier="uploads", for_clip=False, now_dt=now_dt):
            continue
        sc = score_full_candidate(v, now_dt=now_dt, ch=ch)
        if sc is not None:
            valid.append((sc, v))
    if not valid:
        return None
    valid.sort(key=lambda x: x[0], reverse=True)
    return valid[0][1]


def is_cut_clip_video(v, ch, tier="uploads", now_dt=None):
    """따로 잘라서 동영상으로 올린 클립 판별 (라이브 스트림/라이브 다시보기/풀영상/쇼츠 제외)"""
    if is_live_video(v, now_dt=now_dt):
        return False
    sn = v.get("snippet") or {}
    if (sn.get("liveBroadcastContent") or "none") != "none":
        return False
    # 실시간 스트림(생방송 및 종료된 라이브 다시보기)은 제외 -> 따로 편집/업로드한 동영상 클립만 채택
    ld = v.get("liveStreamingDetails") or {}
    if ld.get("actualStartTime") or ld.get("scheduledStartTime"):
        return False
    title = sn.get("title") or ""
    desc = sn.get("description") or ""
    api_tags = sn.get("tags") or []
    if FULL_TITLE_RE.search(title):
        return False
    if is_shorts_text(title, desc, api_tags):
        return False
    sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
    # 유튜브 쇼츠(<=3분=180초) 및 45분 이상 풀영상 완전 제외 -> 3분 초과 ~ 45분 미만 일반 클립만 수집
    if sec < MIN_CLIP_DURATION_SEC or sec >= 2700:
        return False
    return video_matches_channel(v, ch, tier, for_clip=True, now_dt=now_dt)


def apply_video_details_to_channel(ch, v, source, today_kst, now_iso, is_new_episode=False, comments_cache=None, now_dt=None):
    snippet = v.get("snippet") or {}
    title = snippet.get("title") or ch.get("title") or ""
    desc = snippet.get("description") or ""
    api_tags = snippet.get("tags") or []
    panels, topics, hashtags, panel_roles = parse_description_full(
        title,
        desc,
        host=ch.get("host") or "",
        channel_name=ch.get("name") or "",
        api_tags=api_tags,
        past_hosts=ch.get("pastHosts"),
    )

    live = is_live_video(v, now_dt=now_dt)
    sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
    pub_at = (v.get("liveStreamingDetails") or {}).get("actualStartTime") or snippet.get("publishedAt") or ""
    cand_date = get_video_kst_date(v)

    if is_new_episode:
        ch["previousBroadcast"] = {
            "broadcastDate": ch.get("broadcastDate"),
            "videoId": ch.get("videoId"),
            "duration": ch.get("duration"),
            "title": ch.get("title"),
            "panels": list(ch.get("panels") or []),
            "topics": list(ch.get("topics") or []),
            "hashtags": list(ch.get("hashtags") or []),
        }
        ch["videoId"] = v["id"]
        ch["broadcastDate"] = cand_date
        ch["updatedAt"] = now_iso

    # 같은 영상이어도 제목·라이브 종료 상태·재생시간·설명글은 항상 최신화
    was_live = bool(ch.get("isLiveNow"))
    ch["title"] = title
    ch["isLiveNow"] = live
    ch["duration"] = format_duration(sec, live)
    if source:
        ch["lastSyncSource"] = source
    if pub_at:
        ch["videoPublishedAt"] = pub_at
    if live:
        ch["broadcastDate"] = today_kst
    if len(desc.strip()) >= 10:
        ch["rawDescription"] = desc.strip()[:5000]
        ch["panels"] = panels
        ch["panelRoles"] = panel_roles
        if topics:
            ch["topics"] = topics
    elif is_new_episode:
        ch["rawDescription"] = desc.strip()[:5000]
        ch["panels"] = panels
        ch["panelRoles"] = panel_roles
        if topics:
            ch["topics"] = topics
    if hashtags:
        ch["hashtags"] = hashtags
    yt_tags = extract_yt_tags(api_tags, channel_name=ch.get("name") or "")
    if yt_tags:
        ch["ytTags"] = yt_tags
    yama_kws = extract_yama_keywords(title, topics, hashtags, yt_tags, panel_names=panels, channel_name=ch.get("name") or "")
    if yama_kws:
        ch["yamaKeywords"] = yama_kws
    stats = v.get("statistics") or {}
    if stats.get("viewCount") is not None:
        try:
            ch["viewCount"] = int(stats["viewCount"])
        except Exception:
            pass
    live_details = v.get("liveStreamingDetails") or {}
    if live:
        try:
            ch["concurrentViewers"] = int(live_details.get("concurrentViewers") or 0)
        except Exception:
            ch["concurrentViewers"] = 0
    else:
        ch["concurrentViewers"] = 0
    ch["metricsSyncedAt"] = now_iso

    # 라이브 중에는 전날 댓글이 남지 않도록 비우고 수집 건너뜀 -> 라이브 종료 직후 새로 수집
    if is_new_episode:
        ch["topComments"] = []
        ch["commentsVideoId"] = ""
        ch["commentsUpdatedAt"] = ""

    if live:
        ch["topComments"] = []
        ch["commentsVideoId"] = ""
        ch["commentsUpdatedAt"] = ""
    elif comments_cache is not None and v.get("id"):
        stale_vid = bool(ch.get("commentsVideoId")) and ch.get("commentsVideoId") != v["id"]
        if stale_vid:
            ch["topComments"] = []
        need_comments = is_new_episode or was_live or stale_vid or not ch.get("topComments")
        if not need_comments:
            last_c_iso = ch.get("commentsUpdatedAt") or ""
            try:
                last_c_dt = datetime.fromisoformat(last_c_iso.replace("Z", "+00:00"))
                if (datetime.now(KST) - last_c_dt).total_seconds() >= 7200:
                    need_comments = True
            except Exception:
                need_comments = True
        if need_comments:
            top_c = fetch_top_comments(v["id"], comments_cache, max_comments=3)
            ch["topComments"] = top_c if top_c else []
            ch["commentsVideoId"] = v["id"]
            ch["commentsUpdatedAt"] = now_iso
    ch["liveNote"] = ""



YAMA_STOPWORDS = GENERIC_HASHTAGS | {
    "더불어", "민주당", "더불어민주당", "국민의", "국민의힘", "국민", "국힘", "조국혁신당", "혁신당", "개혁신당", "진보당", "정의당",
    "기본소득당", "사회민주당", "새로운미래", "더민주", "시사라디오", "여당", "야당", "범여권", "보수", "진보", "중도",
    "정치", "경제", "사회", "문화", "외교", "안보", "국방", "법조", "언론", "시사", "뉴스", "특집", "라이브", "풀영상", "풀버전",
    "전체", "생방송", "본방", "오늘", "내일", "어제", "이번", "지난", "최근", "현재", "당시", "이후", "이전", "오프닝", "클로징",
    "엔딩", "브리핑", "인터뷰", "토론", "대담", "초대석", "전화연결", "전화", "현장", "단독", "속보", "긴급", "집중", "분석",
    "전망", "평가", "논란", "파장", "의혹", "공방", "충돌", "갈등", "반발", "확산", "개최", "발표", "출범", "예고",
    "우리", "모두", "한국", "대한민국", "국회", "정부", "행정부", "입법부", "표준FM", "러브FM", "라디오", "유튜브", "방송",
    "채널", "프로그램", "코너", "진행", "진행자", "출연", "출연진", "패널", "게스트", "구독", "좋아요", "알림", "후원", "광고", "제보",
    "연장방송", "다시보기", "다시듣기", "보이는라디오", "실시간", "생중계", "제작진", "연출", "구성작가", "방송안내", "문자", "참여",
    "대통령", "미국", "중국", "일본", "북한", "러시아", "관련", "대한", "위해", "통해", "따른", "있는", "없는", "하는", "되는", "했다", "한다",
    "주말", "평일", "오전", "오후", "아침", "저녁", "영상", "클립", "부분", "내용", "이야기", "뒷이야기", "총정리", "포인트", "진단", "점검",
    "배경", "원인", "이유", "속내", "과제", "성과", "핵심", "쟁점", "이슈", "요약", "정리", "직격", "전격", "연결",
    "의원", "교수", "기자", "변호사", "평론가", "위원장", "대변인", "장관", "대표", "소장", "원장", "박사", "작가", "앵커", "논설위원",
    "최고위원", "원내대표", "사무총장", "비대위원장", "전직", "현직", "여권", "야권", "민심", "여론", "정국", "정권", "사태", "문제", "상황",
    "입장", "발언", "기자회견", "여론조사", "뉴스연구소", "해장토론", "법률위원회", "데이터천국", "여의도외전", "한판브리핑", "뉴스브리핑",
    "여야어때", "사회어때", "언론어때", "스포츠공장", "겸손nsc", "퍼니포", "사이다", "헤드라인", "시네마", "역사장", "머라카노", "향우회",
    "불교방송", "평화방송", "노컷뉴스", "오마이뉴스", "한겨레", "경향신문", "조선일보", "중앙일보", "동아일보",
    "1부", "2부", "3부", "4부", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일",
}

PARTICLE_RE = re.compile(r"(으로|에서|에게|한테|까지|부터|보다|처럼|마저|조차|이나|이라|에는|에도|과는|와는|은|는|이|가|을|를|의|에|로|과|와|도|만)$")


CORNER_OR_STATION_RE = re.compile(
    r"(라디오|radio|표준fm|러브fm|방송국|입니다$|브리핑$|위원회$|연구소$|토론$|앵커$|클립$|풀영상$|풀버전$|뉴스쇼$|시선집중$|정치쇼$|뉴스명당$|아침저널$|한판승부$|하이킥$|정면승부$|매불쇼$|뉴스공장$|겸손)",
    re.IGNORECASE,
)


def is_noise_tag_or_corner(raw):
    compact = re.sub(r"\s+", "", str(raw or "")).lower()
    if not compact or len(compact) < 2:
        return True
    if re.fullmatch(r"[\d.]+(?:mhz|khz|fm|am)?", compact):
        return True
    if compact in GENERIC_HASHTAGS or compact in YAMA_STOPWORDS:
        return True
    if CORNER_OR_STATION_RE.search(compact):
        return True
    return False


def extract_yt_tags(api_tags, channel_name=""):
    out = []
    seen = set()
    ch_compact = re.sub(r"\s+", "", channel_name or "").lower()
    for raw in (api_tags or []):
        t = re.sub(r"^#+", "", str(raw or "").strip())
        t = re.sub(r"\s+", " ", t).strip()
        if not t or len(t) < 2 or len(t) > 24:
            continue
        compact = re.sub(r"\s+", "", t).lower()
        if compact == ch_compact or is_noise_tag_or_corner(t):
            continue
        if compact not in seen:
            seen.add(compact)
            out.append(t)
        if len(out) >= 15:
            break
    return out


def extract_yama_keywords(title, topics, hashtags, yt_tags, panel_names=None, channel_name=""):
    exclude_set = set(panel_names or [])
    ch_compact = re.sub(r"\s+", "", channel_name or "").lower()
    found = []
    seen = set()

    def add_kw(raw):
        w = re.sub(r"^#+", "", str(raw or "").strip())
        w = re.sub(r"[^가-힣A-Za-z0-9]", "", w)
        if len(w) < 2 or len(w) > 14:
            return
        if re.fullmatch(r"\d+[부일월년시분초명개건%]?", w):
            return
        if len(w) >= 3 and re.fullmatch(r"[가-힣]+", w):
            w_stripped = PARTICLE_RE.sub("", w)
            if len(w_stripped) >= 2:
                w = w_stripped
        wl = w.lower()
        if wl in exclude_set or w in exclude_set or wl == ch_compact or is_noise_tag_or_corner(w):
            return
        if ch_compact and len(wl) >= 3 and wl in ch_compact:
            return
        if wl not in seen:
            seen.add(wl)
            found.append(w)

    # 1순위: 방송 제목 핵심 야마 (괄호·대괄호 코너명/패널명 제거)
    clean_title = re.sub(r"\([^)]{1,45}\)", " ", title or "")
    clean_title = re.sub(r"\[[^\]]{1,35}\]", " ", clean_title)
    for tok in re.findall(r"[가-힣]{2,10}|[A-Za-z]{2,8}\d*", clean_title):
        add_kw(tok)

    # 2순위: 설명글 #해시태그
    for t in (hashtags or []):
        add_kw(t)

    # 3순위: 상위 3개 주제
    clean_topics = " ".join((topics or [])[:3])
    clean_topics = re.sub(r"\([^)]{1,45}\)", " ", clean_topics)
    clean_topics = re.sub(r"\[[^\]]{1,35}\]", " ", clean_topics)
    for tok in re.findall(r"[가-힣]{2,10}|[A-Za-z]{2,8}\d*", clean_topics):
        add_kw(tok)

    # 4순위: 유튜브 영상 태그
    for t in (yt_tags or []):
        if len(re.sub(r"\s+", "", str(t))) <= 12:
            add_kw(t)

    return found[:14]


def is_full_archive_video(v, ch, tier, now_dt=None):
    snippet = v.get("snippet") or {}
    if snippet.get("liveBroadcastContent") == "upcoming":
        return False
    title = snippet.get("title") or ""
    if EXCLUDE_TITLE_RE.search(title):
        return False
    title_norm = norm_match_text(title)
    match_kws = list(ch.get("matchKeywords") or [ch.get("name", "").split()[-1]])
    if ch.get("id") == "cbs-asklive":
        for extra in ("질문하는기자", "질문하는 기자"):
            if extra not in match_kws:
                match_kws.append(extra)
    hard_excludes = HARD_EXCLUDE_BY_CHANNEL.get(ch.get("id") or "") or ()
    if any(norm_match_text(he) in title_norm for he in hard_excludes):
        return False
    exclude_kws = ch.get("excludeKeywords") or []
    has_match = any(norm_match_text(mk) and norm_match_text(mk) in title_norm for mk in match_kws)
    if any(norm_match_text(ek) and norm_match_text(ek) in title_norm for ek in exclude_kws) and not has_match:
        return False
    is_dedicated = ch.get("id") in DEDICATED_CHANNEL_IDS
    skip_kw = (tier == "playlist") or (ch.get("strictKeywordMatch") is False) or is_dedicated
    if not skip_kw and not has_match:
        return False
    sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
    min_sec = int(ch.get("minDurationSec") or 0)
    if is_live_video(v, now_dt=now_dt) or sec >= 2100:
        return True
    if FULL_TITLE_RE.search(title) and sec >= 1200:
        return True
    if min_sec > 0 and sec >= min_sec:
        return True
    return False


def clean_desc_for_briefing(raw_desc, channel_name=""):
    out = []
    seen = set()
    for line in (raw_desc or "").splitlines():
        if WEEKDAY_SCHEDULE_LINE_RE.match(line) or re.fullmatch(r"(?:\s*#[가-힣A-Za-z0-9_]+)+\s*", line):
            continue
        s = re.sub(r"(?:\s+#[가-힣A-Za-z0-9_]+)+\s*$", "", line).strip()
        if not s or NOISE_LINE_RE.search(s):
            continue
        s = LEADING_DECOR_RE.sub("", s).strip()
        s = TIME_PREFIX_RE.sub(r"\2", s).strip()
        if not s or len(s) < 4:
            continue
        if PART_HEADER_RE.fullmatch(s) and not PART_HEADER_RE.match(s).group(2).strip():
            continue
        if STATION_INTRO_LINE_RE.fullmatch(s) or BARE_CORNER_LINE_RE.fullmatch(s) or FILLER_CHAPTER_RE.fullmatch(s):
            continue
        if s not in seen:
            seen.add(s)
            out.append(s)
    return "\n".join(out)[:750]


def format_views_kor(vc):
    n = int(vc or 0)
    if n <= 0:
        return ""
    if n >= 10000:
        man = n / 10000.0
        s = f"{int(round(man))}만" if man >= 100 else f"{man:.1f}".rstrip("0").rstrip(".") + "만"
        return f"조회 {s}회"
    return f"조회 {n:,}회"


def build_briefing_digest(channels, archive_map=None):
    """컷 클립 제목(패널 야마·조회수)을 1순위 근거로 하고, 클립이 부족한 채널만 풀영상 제목·설명글로 보완하는 하이브리드 브리핑 데이터 생성"""
    digest = []
    global_clips = []
    total_clip_count = 0

    for c in (channels or [])[:22]:
        ch_id = c.get("id") or ""
        ch_name = c.get("name") or ""
        b_date = c.get("broadcastDate") or ""

        roles_map = c.get("panelRoles") or {}
        clean_panels = []
        for p in (c.get("panels") or []):
            if is_yoo_writer_panel(p, ch_id=ch_id, channel_name=ch_name):
                continue
            rl = roles_map.get(p) or ""
            clean_panels.append(f"{p}({rl})" if rl else p)
        clean_panels = clean_panels[:12]

        clip_by_vid = {}
        for cl in (c.get("dailyClips") or []):
            vid = cl.get("videoId") or ""
            ctitle = (cl.get("title") or "").strip()
            if not ctitle or is_yoo_writer_content(ctitle, ch_id=ch_id, channel_name=ch_name):
                continue
            c_panels = [p for p in (cl.get("panels") or []) if not is_yoo_writer_panel(p, ch_id=ch_id, channel_name=ch_name)]
            clip_by_vid[vid or ctitle] = {
                "title": ctitle[:150],
                "views": int(cl.get("viewCount") or 0),
                "viewsLabel": format_views_kor(cl.get("viewCount") or 0),
                "panels": c_panels[:5],
            }
        if isinstance(archive_map, dict) and b_date:
            for rec in archive_map.values():
                if rec.get("videoType") != "clip" or rec.get("channelKey") != ch_id:
                    continue
                if rec.get("broadcastDate") != b_date:
                    continue
                vid = rec.get("videoId") or ""
                ctitle = (rec.get("title") or "").strip()
                if not ctitle or is_yoo_writer_content(ctitle, ch_id=ch_id, channel_name=ch_name):
                    continue
                if (vid or ctitle) not in clip_by_vid:
                    c_panels = [p for p in (rec.get("panels") or []) if not is_yoo_writer_panel(p, ch_id=ch_id, channel_name=ch_name)]
                    clip_by_vid[vid or ctitle] = {
                        "title": ctitle[:150],
                        "views": int(rec.get("viewCount") or 0),
                        "viewsLabel": format_views_kor(rec.get("viewCount") or 0),
                        "panels": c_panels[:5],
                    }

        clips_sorted = sorted(clip_by_vid.values(), key=lambda x: x["views"], reverse=True)[:10]
        total_clip_count += len(clips_sorted)
        for cl in clips_sorted[:4]:
            global_clips.append({
                "program": ch_name,
                "title": cl["title"],
                "views": cl["views"],
                "viewsLabel": cl["viewsLabel"],
                "panels": cl["panels"],
            })

        viewer_highlights = []
        if not c.get("isLiveNow"):
            for cm in (c.get("topComments") or [])[:2]:
                txt = (cm.get("text") or "").strip()
                if txt and not is_yoo_writer_content(txt, ch_id=ch_id, channel_name=ch_name):
                    viewer_highlights.append(txt)

        clean_full_title = strip_yoo_writer_from_title(c.get("title") or "", ch_id=ch_id, channel_name=ch_name)
        topics_clean = [
            t for t in (c.get("topics") or [])
            if t and not NOISE_LINE_RE.search(t) and not BARE_CORNER_LINE_RE.fullmatch(t)
            and not is_yoo_writer_content(t, ch_id=ch_id, channel_name=ch_name)
        ]
        fallback_limit = 3 if len(clips_sorted) >= 3 else 8
        fallback_lines = topics_clean[:fallback_limit]
        desc_fallback = ""
        if len(clips_sorted) < 2:
            raw_clean_lines = [
                ln for ln in clean_desc_for_briefing(c.get("rawDescription") or "", ch_name).splitlines()
                if not is_yoo_writer_content(ln, ch_id=ch_id, channel_name=ch_name)
            ]
            desc_fallback = "\n".join(raw_clean_lines)[:480]

        entry = {
            "program": ch_name,
            "date": b_date,
            "status": "LIVE 방송중" if c.get("isLiveNow") else "방송 완료",
            "panels": clean_panels,
            "clips": [
                {"title": x["title"], "views": x["viewsLabel"], **({"panels": x["panels"]} if x["panels"] else {})}
                for x in clips_sorted
            ],
            "fullTitle": clean_full_title,
        }
        if viewer_highlights:
            entry["viewerReactions"] = viewer_highlights
        if fallback_lines:
            entry["plannedAgendaFallback"] = fallback_lines
        if desc_fallback:
            entry["descriptionFallback"] = desc_fallback
        digest.append(entry)

    global_clips.sort(key=lambda x: x["views"], reverse=True)
    top_viral_clips = [
        {"program": x["program"], "title": x["title"], "views": x["viewsLabel"], **({"panels": x["panels"]} if x["panels"] else {})}
        for x in global_clips[:15]
    ]
    return {
        "topViralClips": top_viral_clips,
        "programs": digest,
        "totalClips": total_clip_count,
    }


def generate_server_ai_briefing(channels, now_dt, archive_map=None):
    if not GEMINI_API_KEY:
        return None
    weekday_kr = ["월", "화", "수", "목", "금", "토", "일"][now_dt.weekday()]
    now_stamp = f"{now_dt.strftime('%Y.%m.%d')}({weekday_kr}) {now_dt.strftime('%H:%M')} KST 기준"

    bundle = build_briefing_digest(channels, archive_map=archive_map)
    prog_count = len(bundle["programs"])
    clip_count = bundle["totalClips"]
    clip_stat_str = f" · 주요 클립 {clip_count}건 분석" if clip_count > 0 else " 분석"

    sys_prompt = (
        f"당신은 한국 주요 시사 라디오·유튜브 방송을 매일 정리하는 베테랑 뉴스룸 데스크 편집장입니다. "
        f"방송 전 작성되는 예고 설명글보다 **방송 후 공개된 주요 클립 제목(`clips`, `topViralClips`)과 조회수**를 최우선 근거로 삼아, 간결하고 정제된 한국어 마크다운 브리핑을 작성하세요.\n\n"
        f"[작성 원칙]\n"
        f"1. 맨 첫 줄에만 기준 시각을 적으세요:\n> 🕒 {now_stamp} · {prog_count}개 프로그램{clip_stat_str}\n"
        f"2. **근거 우선순위:** 각 프로그램의 `clips`(주요 클립 제목·조회수) → `viewerReactions`(시청자 반응) → `fullTitle` → `plannedAgendaFallback`/`descriptionFallback`(클립이 아직 없는 프로그램만 보완용) 순으로 활용하세요. `clips`가 확보된 프로그램은 실제 클립에서 다룬 핵심 발언과 쟁점 중심으로 서술하세요.\n"
        f"3. **정제된 데스크 문체:** 뉴스룸 데스크 보고서 수준의 단정하고 객관적인 문체를 유지하세요. 방송가 은어(야마 등), 자극적·선정적 수식어, 과장된 구어체는 모두 순화해 핵심 논지 위주로 깔끔하게 정리하세요.\n"
        f"4. **동명이인·제외 인물 엄수:** MBC 〈김종배의 시선집중〉에 출연하는 '유승민'은 정치인(전 의원)이 아니라 프로그램 고정 출연 작가(유승민 작가)입니다. 절대 정치인 유승민과 혼동하지 말고, **유승민 작가의 발언·코너 내용은 브리핑 어디에도 포함하지 마세요.**\n"
        f"5. 출처 표기([출처: ...], URL, 저작권 안내문)와 단순 코너명·부수(◎ 1부, 뉴스왔당 등)는 절대 넣지 마세요.\n"
        f"6. 채널을 '진보/보수/중립/여권/야권' 같은 정치 성향 그룹으로 묶지 말고, 의제 흐름과 개별 프로그램 이름으로 자연스럽게 서술하세요.\n"
        f"7. 반드시 아래 3개 섹션으로 작성하세요:\n"
        f"## 1. 오늘의 핵심 의제 Top 3 및 논조 흐름\n"
        f"- 주요 클립이 집중되고 조회수 반응이 높은 핵심 이슈 3가지를 선정해, 쟁점 배경과 방송가 전반의 시각 차이를 2~3문장으로 명쾌하게 정리하세요.\n"
        f"## 2. 주목할 패널 · 핵심 발언\n"
        f"- `topViralClips`와 각 프로그램 `clips`를 토대로 주목할 만한 패널의 실제 발언과 주장을 5~7개 구체적으로 정리하세요. 조회수가 높거나 쟁점이 뚜렷한 발언을 우선하되, 자극적 제목은 정제된 표현으로 다듬어 적으세요. (형식: - **패널명 (프로그램명):** 핵심 발언·논지 요약)\n"
        f"## 3. 프로그램별 주요 내용 · 출연진 정리\n"
        f"- 주요 프로그램별로 **누가 출연해 어떤 핵심 논지를 밝혔는지** 주요 클립 내용 위주(클립이 없으면 풀영상 제목·예고 보완)로 1~2문장씩 간결하게 정리하세요."
    )

    payload_body = {
        "topViralClips": bundle["topViralClips"],
        "programs": bundle["programs"],
    }
    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [{"parts": [{"text": json.dumps(payload_body, ensure_ascii=False)}]}],
    }).encode("utf-8")

    for model in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-3-flash-preview"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(GEMINI_API_KEY)}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                data = json.loads(res.read().decode("utf-8"))
                txt = ((((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0]).get("text") or ""
                if txt.strip():
                    return {
                        "briefingVersion": BRIEFING_VERSION,
                        "text": txt.strip(),
                        "generatedAt": now_dt.isoformat(),
                        "model": model,
                        "channelCount": prog_count,
                        "clipCount": clip_count,
                    }
        except Exception:
            continue
    return None


def build_analytics(archive_map, channels, today_kst, now_iso, rising_channels=None, last_discovery_at="", last_backfill_date="", last_clip_scan_at="", last_90d_backfill_date="", ai_briefing=None, search_fallback_meta=None, deep_backfill_180d=None):
    now_dt = datetime.now(KST)
    d_today = today_kst
    d_week = (now_dt - timedelta(days=7)).strftime("%Y-%m-%d")
    d_month = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    d_rich_keep = (now_dt - timedelta(days=35)).strftime("%Y-%m-%d")
    d_keep = (now_dt - timedelta(days=195)).strftime("%Y-%m-%d")
    d_recent = (now_dt - timedelta(days=3)).strftime("%Y-%m-%d")
    active_channel_ids = {c.get("id") for c in (channels or []) if c.get("id")}

    kept = {}
    for vid, rec in archive_map.items():
        bdate = rec.get("broadcastDate") or ""
        if bdate < d_keep:
            continue
        if active_channel_ids and (rec.get("channelKey") or "") not in active_channel_ids:
            continue
        if is_shorts_archive_rec(rec):
            continue
        rec_sec = int(rec.get("durationSec") or 0) or parse_duration_str_sec(rec.get("duration"))
        if bdate >= d_rich_keep:
            if rec_sec and not rec.get("durationSec"):
                rec = dict(rec)
                rec["durationSec"] = rec_sec
            kept[vid] = rec
        else:
            # 35일 초과 105일 이내 기록은 3개월 채널 증감 분석용 경량 필드만 유지 (쇼츠 판별용 durationSec 보존)
            kept[vid] = {
                "videoId": rec.get("videoId") or vid,
                "channelKey": rec.get("channelKey") or "",
                "channelName": rec.get("channelName") or "",
                "broadcaster": rec.get("broadcaster") or "",
                "slot": rec.get("slot") or "morning",
                "videoType": rec.get("videoType") or "full",
                "broadcastDate": bdate,
                "duration": rec.get("duration") or "",
                "durationSec": rec_sec,
                "isLiveNow": False,
                "viewCount": int(rec.get("viewCount") or 0),
            }

    all_recs = list(kept.values())

    # 조회수 TOP 10은 라이브/풀영상 제외하고 '따로 잘라서 올린 동영상 클립(videoType == clip)'에서만 집계!
    clip_recs_all = [r for r in all_recs if r.get("videoType") == "clip" and not r.get("isLiveNow")]

    def make_top10(recs):
        sorted_r = sorted(
            recs,
            key=lambda x: int(x.get("viewCount") or 0),
            reverse=True,
        )
        return [{
            "videoId": r.get("videoId"),
            "channelId": r.get("channelKey"),
            "channelName": r.get("channelName"),
            "broadcaster": r.get("broadcaster"),
            "title": r.get("title"),
            "broadcastDate": r.get("broadcastDate"),
            "duration": r.get("duration"),
            "isLiveNow": False,
            "videoType": "clip",
            "viewCount": int(r.get("viewCount") or 0),
        } for r in sorted_r[:10]]

    daily_clips = [r for r in clip_recs_all if (r.get("broadcastDate") or "") >= d_today]
    daily_scope = "오늘"
    if len(daily_clips) < 3:
        d_yest = (now_dt - timedelta(days=1)).strftime("%Y-%m-%d")
        daily_clips = [r for r in clip_recs_all if (r.get("broadcastDate") or "") >= d_yest]
        daily_scope = "최근 24시간"
    weekly_clips = [r for r in clip_recs_all if (r.get("broadcastDate") or "") >= d_week]
    monthly_clips = [r for r in clip_recs_all if (r.get("broadcastDate") or "") >= d_month]

    dates_month = sorted([r.get("broadcastDate") for r in monthly_clips if r.get("broadcastDate")])
    archive_stats = {
        "dailyCount": len(daily_clips),
        "weeklyCount": len(weekly_clips),
        "monthlyCount": len(monthly_clips),
        "oldestDate": dates_month[0] if dates_month else "",
        "newestDate": dates_month[-1] if dates_month else "",
        "top10Mode": "clip_only",
    }

    # 트렌드는 풀영상 + 잘라 올린 클립 영상 모두 포함!
    weekly_all = [r for r in all_recs if (r.get("broadcastDate") or "") >= d_week]
    monthly_all = [r for r in all_recs if (r.get("broadcastDate") or "") >= d_month]

    panel_name_set = set()
    for ch in channels:
        if ch.get("host"):
            panel_name_set.add(re.sub(r"\([^)]*\)", "", ch["host"]).strip())
        for p in (ch.get("panels") or []):
            panel_name_set.add(re.sub(r"\([^)]*\)", "", p).strip())

    # (채널, 영상유형[full/clip])별 평소 평균 조회수 기준선 -> 풀영상과 클립이 함께 분석되어도 공정한 성과 비교
    type_views_pool = {"full": [], "clip": []}
    ch_type_pool = {}
    for r in monthly_all:
        vc = int(r.get("viewCount") or 0)
        if vc > 0 and not r.get("isLiveNow"):
            vtype = "clip" if r.get("videoType") == "clip" else "full"
            ck = r.get("channelKey") or r.get("channelName") or ""
            ch_type_pool.setdefault((ck, vtype), []).append(vc)
            type_views_pool[vtype].append(vc)

    overall_type_avg = {
        vt: (sum(vs) / len(vs)) if vs else 0
        for vt, vs in type_views_pool.items()
    }
    ch_type_baseline = {
        k: (sum(vs) / len(vs)) for k, vs in ch_type_pool.items() if len(vs) >= 2
    }

    def get_baseline(r):
        vtype = "clip" if r.get("videoType") == "clip" else "full"
        ck = r.get("channelKey") or r.get("channelName") or ""
        return ch_type_baseline.get((ck, vtype)) or overall_type_avg.get(vtype) or overall_type_avg.get("full") or 0

    def aggregate_field(recs, field_name, min_videos=1, filter_panels=True, exclude_live_for_views=False):
        buckets = {}
        for r in recs:
            vc = int(r.get("viewCount") or 0)
            is_live_rec = bool(r.get("isLiveNow"))
            ch_key = r.get("channelKey") or r.get("channelName") or ""
            vid_id = r.get("videoId") or ""
            seen_in_rec = set()
            for raw_item in (r.get(field_name) or []):
                item = str(raw_item or "").strip()
                il = re.sub(r"\s+", "", item).lower()
                if not item or len(il) < 2 or is_noise_tag_or_corner(item):
                    continue
                if filter_panels and item in panel_name_set:
                    continue
                if il in seen_in_rec:
                    continue
                seen_in_rec.add(il)
                if il not in buckets:
                    buckets[il] = {"label": item, "channels": set(), "videos": set(), "views": [], "ratios": []}
                buckets[il]["channels"].add(ch_key)
                buckets[il]["videos"].add(vid_id)
                if vc > 0 and not (exclude_live_for_views and is_live_rec):
                    buckets[il]["views"].append(vc)
                    base = get_baseline(r)
                    if base and base > 0:
                        buckets[il]["ratios"].append(vc / base)
        rows = []
        for b in buckets.values():
            vcnt = len(b["videos"])
            ccnt = len(b["channels"])
            if vcnt < min_videos:
                continue
            avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
            perf_pct = int(round(((sum(b["ratios"]) / len(b["ratios"])) - 1.0) * 100)) if b["ratios"] else 0
            rows.append({
                "label": b["label"],
                "channelCount": ccnt,
                "videoCount": vcnt,
                "avgViews": avg_v,
                "totalViews": sum(b["views"]),
                "perfPct": perf_pct,
            })
        return rows

    recent_recs = [r for r in all_recs if (r.get("broadcastDate") or "") >= d_recent]
    if len(recent_recs) < 5:
        recent_recs = weekly_all or all_recs
    hot_yamas = sorted(
        aggregate_field(recent_recs, "keywords", min_videos=2, filter_panels=True),
        key=lambda x: (x["channelCount"], x["avgViews"]),
        reverse=True,
    )[:12]

    # 영상(풀영상 + 클립 모두 포함) 하나당 대표 주제 1개만 선정 (다채널 공통 강세 이슈 우선)
    vod_month = [r for r in monthly_all if not r.get("isLiveNow") and int(r.get("viewCount") or 0) > 0]
    kw_ch_freq = {}
    for r in vod_month:
        ck = r.get("channelKey") or r.get("channelName") or ""
        seen_k = set()
        for raw_k in (r.get("keywords") or []):
            k = str(raw_k or "").strip()
            kl = re.sub(r"\s+", "", k).lower()
            if not k or is_noise_tag_or_corner(k) or k in panel_name_set or kl in seen_k:
                continue
            seen_k.add(kl)
            kw_ch_freq.setdefault(kl, set()).add(ck)

    def pick_primary_topic(r):
        clean_title = re.sub(r"\([^)]{1,45}\)", " ", r.get("title") or "")
        clean_title = re.sub(r"\[[^\]]{1,35}\]", " ", clean_title)
        cands = []
        seen_c = set()
        for idx_k, raw_k in enumerate(r.get("keywords") or []):
            k = str(raw_k or "").strip()
            kl = re.sub(r"\s+", "", k).lower()
            if not k or len(kl) < 2 or is_noise_tag_or_corner(k) or k in panel_name_set or kl in seen_c:
                continue
            seen_c.add(kl)
            in_title = 1 if k in clean_title else 0
            ch_cnt = len(kw_ch_freq.get(kl) or set())
            cands.append((in_title, 1 if ch_cnt >= 2 else 0, ch_cnt, -idx_k, k))
        if not cands:
            return ""
        cands.sort(reverse=True)
        return cands[0][4]

    primary_buckets = {}
    for r in vod_month:
        pt = pick_primary_topic(r)
        if not pt:
            continue
        pl = re.sub(r"\s+", "", pt).lower()
        ck = r.get("channelKey") or r.get("channelName") or ""
        vc = int(r.get("viewCount") or 0)
        base = get_baseline(r)
        ratio = (vc / base) if (base and base > 0) else 1.0
        vtype = "clip" if r.get("videoType") == "clip" else "full"
        b = primary_buckets.setdefault(pl, {"label": pt, "channels": set(), "videos": [], "views": [], "ratios": [], "clipCount": 0, "fullCount": 0})
        b["channels"].add(ck)
        b["videos"].append(r.get("videoId"))
        b["views"].append(vc)
        b["ratios"].append(ratio)
        if vtype == "clip":
            b["clipCount"] += 1
        else:
            b["fullCount"] += 1

    primary_rows = []
    for b in primary_buckets.values():
        avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
        perf_pct = int(round(((sum(b["ratios"]) / len(b["ratios"])) - 1.0) * 100)) if b["ratios"] else 0
        primary_rows.append({
            "label": b["label"],
            "channelCount": len(b["channels"]),
            "videoCount": len(b["videos"]),
            "clipCount": b["clipCount"],
            "fullCount": b["fullCount"],
            "avgViews": avg_v,
            "totalViews": sum(b["views"]),
            "perfPct": perf_pct,
            "_channels": b["channels"],
        })

    multi_ch_pos = [x for x in primary_rows if x["channelCount"] >= 2 and x["perfPct"] >= 0]
    multi_ch_high = multi_ch_pos if multi_ch_pos else [x for x in primary_rows if x["channelCount"] >= 2]
    multi_ch_high.sort(key=lambda x: (x["perfPct"], x["channelCount"], x["avgViews"]), reverse=True)
    high_view_keywords = []
    for x in multi_ch_high[:8]:
        high_view_keywords.append({k: v for k, v in x.items() if not k.startswith("_")})

    if len(high_view_keywords) < 8:
        used_labels = {x["label"] for x in high_view_keywords}
        used_single_ch = set()
        single_cands = sorted(
            [x for x in primary_rows if x["label"] not in used_labels and x["perfPct"] >= 0],
            key=lambda x: (x["perfPct"], x["avgViews"]),
            reverse=True,
        )
        for x in single_cands:
            if len(high_view_keywords) >= 8:
                break
            ch_id = next(iter(x["_channels"]), "")
            if ch_id and ch_id in used_single_ch:
                continue
            if ch_id:
                used_single_ch.add(ch_id)
            high_view_keywords.append({k: v for k, v in x.items() if not k.startswith("_")})

    top_hashtags = sorted(
        aggregate_field(weekly_all or all_recs, "hashtags", min_videos=1, filter_panels=False),
        key=lambda x: (x["channelCount"], x["videoCount"], x["avgViews"]),
        reverse=True,
    )[:12]

    top_yt_tags = sorted(
        aggregate_field(weekly_all or all_recs, "ytTags", min_videos=1, filter_panels=False),
        key=lambda x: (x["channelCount"], x["videoCount"], x["avgViews"]),
        reverse=True,
    )[:15]

    channel_tag_samples = []
    for ch in channels:
        yt_t = [t for t in (ch.get("ytTags") or []) if not is_noise_tag_or_corner(t)]
        if yt_t:
            channel_tag_samples.append({
                "channelName": ch.get("name"),
                "viewCount": int(ch.get("viewCount") or 0),
                "ytTags": yt_t[:8],
            })
    channel_tag_samples.sort(key=lambda x: x["viewCount"], reverse=True)

    # ---- 출연진 동향 확장 (일간/주간/월간 + 단골·급상승 + 소속·직함 디렉토리) ----
    role_directory = {}
    for ch in channels:
        for nm, rl in (ch.get("panelRoles") or {}).items():
            merge_role(role_directory, nm, rl)
        if ch.get("rawDescription"):
            _, extra_roles = extract_panels_and_roles(
                ch.get("title") or "", ch.get("rawDescription") or "",
                host=ch.get("host") or "", channel_name=ch.get("name") or ""
            )
            for nm, rl in extra_roles.items():
                merge_role(role_directory, nm, rl)
    for r in monthly_all:
        for nm, rl in (r.get("panelRoles") or {}).items():
            merge_role(role_directory, nm, rl)

    ch_meta_by_id = {c.get("id"): c for c in channels if c.get("id")}
    full_ep_by_vid = {}
    for r in monthly_all:
        if r.get("videoType") == "clip":
            continue
        vid = r.get("videoId")
        if not vid:
            continue
        full_ep_by_vid[vid] = {
            "videoId": vid,
            "channelKey": r.get("channelKey") or "",
            "channelName": r.get("channelName") or "",
            "slot": r.get("slot") or (ch_meta_by_id.get(r.get("channelKey")) or {}).get("slot") or "morning",
            "broadcastDate": r.get("broadcastDate") or "",
            "viewCount": int(r.get("viewCount") or 0),
            "panels": list(r.get("panels") or []),
            "panelRoles": dict(r.get("panelRoles") or {}),
        }
    for ch in channels:
        vid = ch.get("videoId")
        if not vid:
            continue
        c_panels = list(ch.get("panels") or [])
        c_roles = dict(ch.get("panelRoles") or {})
        if not c_panels and ch.get("rawDescription"):
            c_panels, c_roles = extract_panels_and_roles(
                ch.get("title") or "", ch.get("rawDescription") or "",
                host=ch.get("host") or "", channel_name=ch.get("name") or ""
            )
        prev_rec = full_ep_by_vid.get(vid)
        if not prev_rec or len(c_panels) >= len(prev_rec.get("panels") or []):
            full_ep_by_vid[vid] = {
                "videoId": vid,
                "channelKey": ch.get("id") or "",
                "channelName": ch.get("name") or "",
                "slot": ch.get("slot") or "morning",
                "broadcastDate": ch.get("broadcastDate") or today_kst,
                "viewCount": int(ch.get("viewCount") or 0),
                "panels": c_panels,
                "panelRoles": c_roles,
            }

    full_eps_30d = [ep for ep in full_ep_by_vid.values() if (ep.get("broadcastDate") or "") >= d_month]
    full_eps_7d = [ep for ep in full_eps_30d if (ep.get("broadcastDate") or "") >= d_week]
    full_eps_prev = [ep for ep in full_eps_30d if (ep.get("broadcastDate") or "") < d_week]

    prev_counts_by_name = {}
    for ep in full_eps_prev:
        for nm in dict.fromkeys(ep.get("panels") or []):
            if nm:
                prev_counts_by_name[nm] = prev_counts_by_name.get(nm, 0) + 1

    recent7_counts_by_name = {}
    for ep in full_eps_7d:
        for nm in dict.fromkeys(ep.get("panels") or []):
            if nm:
                recent7_counts_by_name[nm] = recent7_counts_by_name.get(nm, 0) + 1

    def aggregate_panelists(ep_list, is_monthly=False, limit=80):
        buckets = {}
        for ep in ep_list:
            ck = ep.get("channelKey") or ep.get("channelName") or ""
            cname = ep.get("channelName") or ck
            slot = ep.get("slot") or "morning"
            bdate = ep.get("broadcastDate") or ""
            vc = int(ep.get("viewCount") or 0)
            ep_roles = ep.get("panelRoles") or {}
            for raw_nm in dict.fromkeys(ep.get("panels") or []):
                nm = normalize_person_name(raw_nm)
                nm, forced_role = canonicalize_person_for_channel(nm, ep_roles.get(nm) or ep_roles.get(raw_nm) or "", channel_name=cname, ch_id=ck)
                if not nm or not is_valid_person_name(nm):
                    continue
                if forced_role and nm == "유승민(작가)":
                    merge_role(role_directory, nm, forced_role)
                b = buckets.get(nm)
                if not b:
                    b = {
                        "name": nm,
                        "role": role_directory.get(nm) or "",
                        "epCount": 0,
                        "shows": {},
                        "views": [],
                        "latestDate": "",
                    }
                    buckets[nm] = b
                if ep_roles.get(nm):
                    cand_r = clean_role_text(ep_roles[nm])
                    if not b["role"] or (len(cand_r) > len(b["role"]) and len(cand_r) <= 34):
                        b["role"] = cand_r
                b["epCount"] += 1
                if vc > 0:
                    b["views"].append(vc)
                if bdate > b["latestDate"]:
                    b["latestDate"] = bdate
                sh = b["shows"].get(ck)
                if not sh:
                    b["shows"][ck] = {"id": ck, "name": cname, "slot": slot, "count": 1, "latestDate": bdate}
                else:
                    sh["count"] += 1
                    if bdate > sh["latestDate"]:
                        sh["latestDate"] = bdate

        rows = []
        for b in buckets.values():
            nm = b["name"]
            shows_sorted = sorted(b["shows"].values(), key=lambda x: (x["count"], x["latestDate"]), reverse=True)
            show_cnt = len(shows_sorted)
            ep_cnt = b["epCount"]
            r7 = recent7_counts_by_name.get(nm, 0)
            p23 = prev_counts_by_name.get(nm, 0)
            prev_weekly_avg = p23 / 3.0 if p23 > 0 else 0.0
            is_rising = (r7 >= 2) and (p23 == 0 or r7 >= max(2, prev_weekly_avg * 1.4))
            is_regular = (ep_cnt >= 3 or show_cnt >= 3) if is_monthly else (ep_cnt >= 3 or show_cnt >= 2)
            avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
            rows.append({
                "name": nm,
                "role": b["role"] or role_directory.get(nm) or "",
                "showCount": show_cnt,
                "episodeCount": ep_cnt,
                "recent7dCount": r7,
                "prev23dCount": p23,
                "isRising": is_rising,
                "isRegular": is_regular,
                "avgViews": avg_v,
                "latestDate": b["latestDate"],
                "shows": shows_sorted[:8],
            })
        rows.sort(key=lambda x: (x["episodeCount"], x["showCount"], x["latestDate"], x["avgViews"]), reverse=True)
        return rows[:limit]

    panelists_weekly = aggregate_panelists(full_eps_7d, is_monthly=False, limit=60)
    panelists_monthly = aggregate_panelists(full_eps_30d, is_monthly=True, limit=80)
    panelists_payload = {
        "roleDirectory": role_directory,
        "weekly": panelists_weekly,
        "monthly": panelists_monthly,
        "stats": {
            "weeklyTotal": len(panelists_weekly),
            "monthlyTotal": len(panelists_monthly),
            "weeklyMulti": sum(1 for x in panelists_weekly if x["showCount"] >= 2 or x["episodeCount"] >= 2),
            "monthlyMulti": sum(1 for x in panelists_monthly if x["showCount"] >= 2 or x["episodeCount"] >= 2),
            "risingCount": sum(1 for x in panelists_weekly if x["isRising"]),
            "regularCount": sum(1 for x in panelists_monthly if x["isRegular"]),
            "episodes7d": len(full_eps_7d),
            "episodes30d": len(full_eps_30d),
        },
    }

    # ---- 채널별 조회수 성장·하락 분석 (라이브·풀영상 vs 클립 분리 / 2주·1개월·3개월 / 중앙값·평균·표본신뢰도 검증) ----
    def calc_median(vals):
        if not vals:
            return 0
        s = sorted(vals)
        n = len(s)
        mid = n // 2
        if n % 2 == 1:
            return int(s[mid])
        return int(round((s[mid - 1] + s[mid]) / 2.0))

    def classify_growth_reliability(pkey, slot, rcnt, pcnt):
        is_weekend = (slot == "weekend")
        if pkey == "1m":
            min_r, min_p = (2, 2) if is_weekend else (3, 3)
        elif pkey == "3m":
            min_r, min_p = (2, 3) if is_weekend else (4, 5)
        else:  # 6m (90d vs 90d)
            min_r, min_p = (3, 3) if is_weekend else (6, 6)

        if rcnt == 0 or pcnt == 0:
            return "collecting", ("이전 구간 데이터 없음" if pcnt == 0 else "최근 구간 데이터 없음")
        if rcnt < min_r or pcnt < min_p:
            if pcnt < min_p and rcnt < min_r:
                return "low", f"양쪽 표본 부족 (이전 {pcnt}편 · 최근 {rcnt}편)"
            if pcnt < min_p:
                return "low", f"이전 구간 {pcnt}편뿐 (최소 {min_p}편 필요)"
            return "low", f"최근 구간 {rcnt}편뿐 (최소 {min_r}편 필요)"
        # 극단적 편수 불균형 방어 (예: 이전 2편 vs 최근 16편)
        if not is_weekend and pcnt <= 2 and rcnt >= pcnt * 4:
            return "low", f"편수 불균형 (이전 {pcnt}편 vs 최근 {rcnt}편)"
        if rcnt >= min_r * 2 and pcnt >= min_p * 2:
            return "high", ""
        return "mid", ""

    def compute_channel_growth_mode(target_mode):
        mode_recs = []
        for r in all_recs:
            if r.get("isLiveNow"):
                continue
            vc = int(r.get("viewCount") or 0)
            if vc <= 0:
                continue
            is_clip = (r.get("videoType") == "clip")
            if (target_mode == "clip") != is_clip:
                continue
            bdate = r.get("broadcastDate") or ""
            if not bdate:
                continue
            mode_recs.append(r)

        completed_recs = [r for r in mode_recs if (r.get("broadcastDate") or "") < d_today]
        if len(completed_recs) < 5:
            completed_recs = mode_recs

        all_dates = sorted([r.get("broadcastDate") for r in completed_recs if r.get("broadcastDate")])
        oldest_d = all_dates[0] if all_dates else ""
        newest_d = all_dates[-1] if all_dates else ""
        span_days = 0
        if oldest_d and newest_d:
            try:
                span_days = (datetime.strptime(newest_d, "%Y-%m-%d") - datetime.strptime(oldest_d, "%Y-%m-%d")).days + 1
            except Exception:
                span_days = 0

        period_specs = [
            ("1m", 14, 30, "최근 2주 vs 이전 2주 (1개월)", "최근 14일", "이전 16일"),
            ("3m", 30, 90, "최근 1개월 vs 이전 2개월 (3개월)", "최근 30일", "이전 60일"),
            ("6m", 90, 180, "최근 3개월 vs 이전 3개월 (6개월)", "최근 90일", "이전 90일"),
        ]

        periods_out = {}
        for pkey, rec_days, total_days, plabel, rlabel, blabel in period_specs:
            d_rec_start = (now_dt - timedelta(days=rec_days)).strftime("%Y-%m-%d")
            d_prev_start = (now_dt - timedelta(days=total_days)).strftime("%Y-%m-%d")

            ch_buckets = {}
            for ch in channels:
                cid_k = ch.get("id") or ""
                if not cid_k:
                    continue
                ch_buckets[cid_k] = {
                    "id": cid_k,
                    "name": ch.get("name") or cid_k,
                    "broadcaster": ch.get("broadcaster") or "",
                    "slot": ch.get("slot") or "morning",
                    "channelAvatar": ch.get("channelAvatar") or "",
                    "recentViews": [],
                    "prevViews": [],
                }

            for r in completed_recs:
                bdate = r.get("broadcastDate") or ""
                if bdate < d_prev_start:
                    continue
                ck = r.get("channelKey") or ""
                if not ck:
                    continue
                b = ch_buckets.get(ck)
                if not b:
                    ch_meta = ch_meta_by_id.get(ck) or {}
                    b = {
                        "id": ck,
                        "name": ch_meta.get("name") or r.get("channelName") or ck,
                        "broadcaster": ch_meta.get("broadcaster") or r.get("broadcaster") or "",
                        "slot": ch_meta.get("slot") or r.get("slot") or "morning",
                        "channelAvatar": ch_meta.get("channelAvatar") or "",
                        "recentViews": [],
                        "prevViews": [],
                    }
                    ch_buckets[ck] = b
                vc = int(r.get("viewCount") or 0)
                if bdate >= d_rec_start:
                    b["recentViews"].append(vc)
                else:
                    b["prevViews"].append(vc)

            rows = []
            for b in ch_buckets.values():
                rv = b["recentViews"]
                pv = b["prevViews"]
                rcnt = len(rv)
                pcnt = len(pv)
                if rcnt == 0 and pcnt == 0:
                    continue
                r_tot = sum(rv)
                p_tot = sum(pv)
                r_avg = int(round(r_tot / rcnt)) if rcnt > 0 else 0
                p_avg = int(round(p_tot / pcnt)) if pcnt > 0 else 0
                r_med = calc_median(rv)
                p_med = calc_median(pv)

                rel, rel_reason = classify_growth_reliability(pkey, b["slot"], rcnt, pcnt)

                avg_pct = round(((r_avg - p_avg) / p_avg) * 100.0, 1) if (rcnt >= 1 and pcnt >= 1 and p_avg > 0) else None
                med_pct = round(((r_med - p_med) / p_med) * 100.0, 1) if (rcnt >= 1 and pcnt >= 1 and p_med > 0) else None

                if rel == "collecting" or med_pct is None:
                    status = "collecting"
                elif rel == "low":
                    status = "low_sample"
                else:
                    status = "up" if med_pct >= 5.0 else ("down" if med_pct <= -5.0 else "flat")

                vol_ratio = round(r_avg / r_med, 2) if (r_med > 0 and rcnt >= 3) else 1.0
                vol_type = "hit" if vol_ratio >= 1.35 else ("steady" if vol_ratio <= 1.12 else "balanced")

                rows.append({
                    "id": b["id"],
                    "name": b["name"],
                    "broadcaster": b["broadcaster"],
                    "slot": b["slot"],
                    "channelAvatar": b["channelAvatar"],
                    "recentAvg": r_avg,
                    "prevAvg": p_avg,
                    "recentMedian": r_med,
                    "prevMedian": p_med,
                    "recentCount": rcnt,
                    "prevCount": pcnt,
                    "recentTotal": r_tot,
                    "prevTotal": p_tot,
                    "changePct": avg_pct,
                    "medianChangePct": med_pct,
                    "reliability": rel,
                    "reliabilityNote": rel_reason,
                    "volatilityRatio": vol_ratio,
                    "volatilityType": vol_type,
                    "status": status,
                })

            reliable_rows = [x for x in rows if x["reliability"] in ("high", "mid") and x["medianChangePct"] is not None]
            low_rows = [x for x in rows if x["reliability"] == "low"]
            collecting_rows = [x for x in rows if x["reliability"] == "collecting"]

            reliable_rows.sort(key=lambda x: (x["medianChangePct"], x["recentMedian"]), reverse=True)
            low_rows.sort(key=lambda x: (x["recentMedian"], x["recentAvg"]), reverse=True)
            collecting_rows.sort(key=lambda x: (x["recentMedian"], x["prevMedian"]), reverse=True)
            ordered_rows = reliable_rows + low_rows + collecting_rows

            up_cnt = sum(1 for x in reliable_rows if x["status"] == "up")
            flat_cnt = sum(1 for x in reliable_rows if x["status"] == "flat")
            down_cnt = sum(1 for x in reliable_rows if x["status"] == "down")
            avg_med_pct = round(sum(x["medianChangePct"] for x in reliable_rows) / len(reliable_rows), 1) if reliable_rows else None
            avg_mean_pct = round(sum(x["changePct"] for x in reliable_rows if x["changePct"] is not None) / len(reliable_rows), 1) if reliable_rows else None
            top_riser = reliable_rows[0] if (reliable_rows and reliable_rows[0]["medianChangePct"] > 0) else None
            top_faller = reliable_rows[-1] if (reliable_rows and reliable_rows[-1]["medianChangePct"] < 0) else None

            periods_out[pkey] = {
                "meta": {
                    "periodLabel": plabel,
                    "recentLabel": rlabel,
                    "prevLabel": blabel,
                    "oldestDate": oldest_d,
                    "newestDate": newest_d,
                    "spanDays": span_days,
                    "totalVideos": len(completed_recs),
                    "reliableCount": len(reliable_rows),
                    "lowSampleCount": len(low_rows),
                    "upCount": up_cnt,
                    "flatCount": flat_cnt,
                    "downCount": down_cnt,
                    "collectingCount": len(collecting_rows),
                    "avgChangePct": avg_mean_pct,
                    "avgMedianChangePct": avg_med_pct,
                    "topRiser": ({"id": top_riser["id"], "name": top_riser["name"], "changePct": top_riser["changePct"], "medianChangePct": top_riser["medianChangePct"], "recentMedian": top_riser["recentMedian"], "prevMedian": top_riser["prevMedian"], "recentAvg": top_riser["recentAvg"], "prevAvg": top_riser["prevAvg"]} if top_riser else None),
                    "topFaller": ({"id": top_faller["id"], "name": top_faller["name"], "changePct": top_faller["changePct"], "medianChangePct": top_faller["medianChangePct"], "recentMedian": top_faller["recentMedian"], "prevMedian": top_faller["prevMedian"], "recentAvg": top_faller["recentAvg"], "prevAvg": top_faller["prevAvg"]} if top_faller else None),
                },
                "channels": ordered_rows,
            }
        return periods_out

    channel_growth_payload = {
        "live": compute_channel_growth_mode("live"),
        "clip": compute_channel_growth_mode("clip"),
    }

    # ---- 채널별 심층 분석 프로필 (주차별 12주 추이 · 요일별 강세 · 라이브 vs 클립 구조 · TOP 5 영상 · 단골 출연진 · 개편 전후 비교) ----
    channel_profiles = {}
    today_date_obj = datetime.strptime(d_today, "%Y-%m-%d").date()
    cur_week_monday = today_date_obj - timedelta(days=today_date_obj.weekday())

    def build_weekly_series(recs_list, num_weeks=12):
        # 최근 num_weeks 주 (월~일) 버킷 생성
        buckets = []
        idx_by_mon = {}
        for i in range(num_weeks - 1, -1, -1):
            mon = cur_week_monday - timedelta(days=i * 7)
            key = mon.strftime("%Y-%m-%d")
            idx_by_mon[key] = len(buckets)
            buckets.append({
                "weekStart": key,
                "label": f"{mon.month}/{mon.day}",
                "views": [],
            })
        for r in recs_list:
            bdate = r.get("broadcastDate") or ""
            vc = int(r.get("viewCount") or 0)
            if not bdate or vc <= 0:
                continue
            try:
                dt_d = datetime.strptime(bdate, "%Y-%m-%d").date()
                mon_k = (dt_d - timedelta(days=dt_d.weekday())).strftime("%Y-%m-%d")
            except Exception:
                continue
            bi = idx_by_mon.get(mon_k)
            if bi is not None:
                buckets[bi]["views"].append(vc)
        out = []
        for b in buckets:
            vs = b["views"]
            out.append({
                "weekStart": b["weekStart"],
                "label": b["label"],
                "count": len(vs),
                "avg": int(round(sum(vs) / len(vs))) if vs else 0,
                "median": calc_median(vs),
                "total": sum(vs),
            })
        # 앞쪽 빈 주차는 최대 4주까지만 유지하고 트림하되 최소 6주는 표시
        first_non_empty = next((i for i, x in enumerate(out) if x["count"] > 0), len(out))
        if first_non_empty > 0 and len(out) - first_non_empty >= 6:
            out = out[first_non_empty:]
        return out

    def build_monthly_series(recs_list, num_months=6):
        cur_y, cur_m = today_date_obj.year, today_date_obj.month
        buckets = []
        idx_by_ym = {}
        for i in range(num_months - 1, -1, -1):
            total_m = (cur_y * 12 + (cur_m - 1)) - i
            yy, mm = divmod(total_m, 12)
            mm += 1
            key = f"{yy:04d}-{mm:02d}"
            idx_by_ym[key] = len(buckets)
            buckets.append({
                "monthKey": key,
                "label": f"{mm}월",
                "views": [],
            })
        for r in recs_list:
            bdate = r.get("broadcastDate") or ""
            vc = int(r.get("viewCount") or 0)
            if len(bdate) < 7 or vc <= 0:
                continue
            bi = idx_by_ym.get(bdate[:7])
            if bi is not None:
                buckets[bi]["views"].append(vc)
        return [{
            "monthKey": b["monthKey"],
            "label": b["label"],
            "count": len(b["views"]),
            "avg": int(round(sum(b["views"]) / len(b["views"]))) if b["views"] else 0,
            "median": calc_median(b["views"]),
            "total": sum(b["views"]),
        } for b in buckets]

    def build_weekday_series(recs_list):
        day_names = ["월", "화", "수", "목", "금", "토", "일"]
        buckets = [[] for _ in range(7)]
        for r in recs_list:
            bdate = r.get("broadcastDate") or ""
            vc = int(r.get("viewCount") or 0)
            if not bdate or vc <= 0:
                continue
            try:
                wd = datetime.strptime(bdate, "%Y-%m-%d").weekday()
                buckets[wd].append(vc)
            except Exception:
                continue
        return [{
            "day": day_names[i],
            "count": len(buckets[i]),
            "avg": int(round(sum(buckets[i]) / len(buckets[i]))) if buckets[i] else 0,
            "median": calc_median(buckets[i]),
        } for i in range(7)]

    recs_by_channel = {}
    for r in all_recs:
        if r.get("isLiveNow"):
            continue
        ck = r.get("channelKey") or ""
        if ck:
            recs_by_channel.setdefault(ck, []).append(r)

    for ch in channels:
        ck = ch.get("id") or ""
        if not ck:
            continue
        ch_recs = recs_by_channel.get(ck) or []
        live_recs = [r for r in ch_recs if r.get("videoType") != "clip" and int(r.get("viewCount") or 0) > 0]
        clip_recs = [r for r in ch_recs if r.get("videoType") == "clip" and int(r.get("viewCount") or 0) > 0]

        live_30 = [r for r in live_recs if (r.get("broadcastDate") or "") >= d_month]
        clip_30 = [r for r in clip_recs if (r.get("broadcastDate") or "") >= d_month]
        live_30_tot = sum(int(r.get("viewCount") or 0) for r in live_30)
        clip_30_tot = sum(int(r.get("viewCount") or 0) for r in clip_30)
        tot_30 = live_30_tot + clip_30_tot
        clip_share = round((clip_30_tot / tot_30) * 100.0, 1) if tot_30 > 0 else 0.0
        if tot_30 <= 0:
            content_style = "collecting"
        elif clip_share >= 60.0:
            content_style = "clip_driven"
        elif clip_share <= 30.0:
            content_style = "live_driven"
        else:
            content_style = "hybrid"

        live_30_vs = [int(r.get("viewCount") or 0) for r in live_30]
        live_30_med = calc_median(live_30_vs)
        live_30_avg = int(round(sum(live_30_vs) / len(live_30_vs))) if live_30_vs else 0
        vol_ratio = round(live_30_avg / live_30_med, 2) if (live_30_med > 0 and len(live_30_vs) >= 3) else 1.0
        vol_type = "hit" if vol_ratio >= 1.35 else ("steady" if vol_ratio <= 1.12 else "balanced")

        def top_vids(rlist, limit=5):
            # 제목이 있는(최근 35일) 영상 우선, 없으면 전체
            named = [r for r in rlist if r.get("title")]
            pool = named if len(named) >= 2 else rlist
            pool_s = sorted(pool, key=lambda x: int(x.get("viewCount") or 0), reverse=True)
            return [{
                "videoId": r.get("videoId"),
                "title": r.get("title") or f"{r.get('broadcastDate', '')} 방송",
                "broadcastDate": r.get("broadcastDate") or "",
                "duration": r.get("duration") or "",
                "viewCount": int(r.get("viewCount") or 0),
            } for r in pool_s[:limit]]

        # 이 채널 최근 30일 단골 출연진 TOP 6
        p_counts = {}
        for r in live_30:
            for nm in dict.fromkeys(r.get("panels") or []):
                cn = normalize_person_name(nm)
                if cn and is_valid_person_name(cn):
                    p_counts[cn] = p_counts.get(cn, 0) + 1
        top_panels_ch = sorted(
            [{"name": k, "count": v, "role": role_directory.get(k) or ""} for k, v in p_counts.items()],
            key=lambda x: (x["count"], x["name"]),
            reverse=True,
        )[:6]

        # 개편 이력(reorgHistory)이 있으면 개편 전/후 조회수 자동 비교
        reorg_compare = None
        reorg_hist = ch.get("reorgHistory") or []
        if isinstance(reorg_hist, list) and reorg_hist:
            latest_reorg = reorg_hist[-1]
            r_date = str(latest_reorg.get("date") or "").strip()
            if r_date:
                before_vs = [int(r.get("viewCount") or 0) for r in live_recs if (r.get("broadcastDate") or "") < r_date]
                after_vs = [int(r.get("viewCount") or 0) for r in live_recs if (r.get("broadcastDate") or "") >= r_date and (r.get("broadcastDate") or "") < d_today]
                b_med = calc_median(before_vs)
                a_med = calc_median(after_vs)
                reorg_compare = {
                    "date": r_date,
                    "prevName": latest_reorg.get("prevName") or "",
                    "prevHost": latest_reorg.get("prevHost") or "",
                    "newName": latest_reorg.get("newName") or ch.get("name") or "",
                    "newHost": latest_reorg.get("newHost") or ch.get("host") or "",
                    "beforeCount": len(before_vs),
                    "afterCount": len(after_vs),
                    "beforeMedian": b_med,
                    "afterMedian": a_med,
                    "beforeAvg": int(round(sum(before_vs) / len(before_vs))) if before_vs else 0,
                    "afterAvg": int(round(sum(after_vs) / len(after_vs))) if after_vs else 0,
                    "changePct": round(((a_med - b_med) / b_med) * 100.0, 1) if (b_med > 0 and a_med > 0) else None,
                }

        dates_all_ch = sorted([r.get("broadcastDate") for r in ch_recs if r.get("broadcastDate")])
        channel_profiles[ck] = {
            "id": ck,
            "name": ch.get("name") or ck,
            "broadcaster": ch.get("broadcaster") or "",
            "slot": ch.get("slot") or "morning",
            "host": ch.get("host") or "",
            "oldestDate": dates_all_ch[0] if dates_all_ch else "",
            "newestDate": dates_all_ch[-1] if dates_all_ch else "",
            "liveCount90d": len(live_recs),
            "clipCount90d": len(clip_recs),
            "live30dTotal": live_30_tot,
            "clip30dTotal": clip_30_tot,
            "clipSharePct": clip_share,
            "contentStyle": content_style,
            "volatilityRatio": vol_ratio,
            "volatilityType": vol_type,
            "weeklyLive": build_weekly_series(live_recs, 12),
            "weeklyClip": build_weekly_series(clip_recs, 12),
            "monthlyLive": build_monthly_series(live_recs, 6),
            "monthlyClip": build_monthly_series(clip_recs, 6),
            "weekdayLive": build_weekday_series(live_recs),
            "weekdayClip": build_weekday_series(clip_recs),
            "topLiveVideos": top_vids(live_recs, 5),
            "topClipVideos": top_vids(clip_recs, 5),
            "topPanelists": top_panels_ch,
            "reorgCompare": reorg_compare,
        }

    return {
        "parserVersion": PARSER_VERSION,
        "updatedAt": now_iso,
        "dailyScope": daily_scope,
        "lastDiscoveryAt": last_discovery_at,
        "lastBackfillDate": last_backfill_date,
        "last90dBackfillDate": last_90d_backfill_date,
        "deepBackfill180d": deep_backfill_180d or {},
        "lastClipScanAt": last_clip_scan_at,
        "searchFallbackMeta": search_fallback_meta or {},
        "archiveStats": archive_stats,
        "top10": {
            "daily": make_top10(daily_clips),
            "weekly": make_top10(weekly_clips),
            "monthly": make_top10(monthly_clips),
        },
        "panelists": panelists_payload,
        "channelGrowth": channel_growth_payload,
        "channelProfiles": channel_profiles,
        "trends": {
            "hotYamas": hot_yamas,
            "highViewKeywords": high_view_keywords,
            "topHashtags": top_hashtags,
            "risingChannels": rising_channels or [],
        },
        "aiBriefing": ai_briefing,
        "archive": kept,
    }


def sanitize_utf8(obj):
    if isinstance(obj, str):
        return obj.encode("utf-8", "replace").decode("utf-8")
    if isinstance(obj, list):
        return [sanitize_utf8(x) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_utf8(v) for k, v in obj.items()}
    return obj


def main():
    if not API_KEY:
        raise RuntimeError("YT_API_KEY 환경변수가 설정되지 않았습니다.")

    with open(CHANNELS_PATH, "r", encoding="utf-8") as f:
        channels = json.load(f)

    # 기본 채널 메타 자동 보정 (관리자가 개편/수정한 customizedMeta 채널은 덮어쓰지 않음)
    for ch in channels:
        if ch.get("customizedMeta"):
            continue
        cid_k = ch.get("id") or ""
        if cid_k == "kbs-sisabonbu":
            ch["playlistId"] = "PLFnESzVU01TGQsMCK5G2_k15zezMjsuC8"
            ch["syncMode"] = "playlist"
            ch["minDurationSec"] = 900
            ch["strictKeywordMatch"] = True
            ch["matchKeywords"] = ["시사본부"]
        elif cid_k == "cbs-weekend-newsshow":
            ch["playlistId"] = "PLX6LonQ-H-DtS-jWduYRRk1aHqLubqQx6"
            ch["syncMode"] = "playlist"
            ch["strictKeywordMatch"] = True
            ch["minDurationSec"] = 1200
            ch["matchKeywords"] = ["주말뉴스쇼", "주말 뉴스쇼"]
            ch["excludeKeywords"] = ["박성태", "김현정", "댓꿀쇼", "하이라이트", "클립", "쇼츠"]
        elif cid_k == "cbs-newsshow":
            exs = list(ch.get("excludeKeywords") or [])
            for kw in ("주말뉴스쇼", "주말 뉴스쇼"):
                if kw not in exs:
                    exs.append(kw)
            ch["excludeKeywords"] = exs
        elif cid_k == "mbc-highkick":
            exs = list(ch.get("excludeKeywords") or [])
            for kw in ("김치형", "주말"):
                if kw not in exs:
                    exs.append(kw)
            ch["excludeKeywords"] = exs
        elif cid_k == "ytn-jeongmyeon":
            ch["matchKeywords"] = ["정면승부", "이동형", "🟢"]
            ch["excludeKeywords"] = ["뉴스명당", "장성철", "🔵", "슬기로운", "이슈&피플", "김준우"]
        elif cid_k == "ytn-myungdang":
            ch["matchKeywords"] = ["뉴스명당", "장성철", "🔵"]
            ch["excludeKeywords"] = ["정면승부", "이동형", "🟢"]
        elif cid_k == "kbs-jeongyeok":
            ch["minDurationSec"] = 900
        elif cid_k == "mbc-focus":
            if ch.get("panels"):
                ch["panels"] = [
                    "유승민(작가)" if str(p).strip() in ("유승민", "유승민(작가)") else p
                    for p in ch["panels"]
                ]
                pr = dict(ch.get("panelRoles") or {})
                if "유승민(작가)" in ch["panels"]:
                    pr["유승민(작가)"] = "MBC 시선집중 고정 작가"
                    pr.pop("유승민", None)
                ch["panelRoles"] = pr

    archive_map = {}
    prev_rising = []
    last_discovery_at = ""
    last_backfill_date = ""
    last_90d_backfill_date = ""
    last_clip_scan_at = ""
    prev_ai_briefing = None
    prev_parser_version = 0
    deep_backfill_180d = {}
    search_fallback_meta = {"date": "", "count": 0, "at": {}}
    if os.path.exists(ANALYTICS_PATH):
        try:
            with open(ANALYTICS_PATH, "r", encoding="utf-8") as af:
                prev_analytics = json.load(af)
                if isinstance(prev_analytics, dict):
                    if isinstance(prev_analytics.get("archive"), dict):
                        archive_map = prev_analytics["archive"]
                    prev_rising = ((prev_analytics.get("trends") or {}).get("risingChannels")) or []
                    last_discovery_at = prev_analytics.get("lastDiscoveryAt") or ""
                    last_backfill_date = prev_analytics.get("lastBackfillDate") or ""
                    last_90d_backfill_date = prev_analytics.get("last90dBackfillDate") or ""
                    last_clip_scan_at = prev_analytics.get("lastClipScanAt") or ""
                    prev_ai_briefing = prev_analytics.get("aiBriefing")
                    prev_parser_version = int(prev_analytics.get("parserVersion") or 0)
                    if isinstance(prev_analytics.get("deepBackfill180d"), dict):
                        deep_backfill_180d = dict(prev_analytics["deepBackfill180d"])
                    if isinstance(prev_analytics.get("searchFallbackMeta"), dict):
                        search_fallback_meta = {
                            "date": prev_analytics["searchFallbackMeta"].get("date") or "",
                            "count": int(prev_analytics["searchFallbackMeta"].get("count") or 0),
                            "at": dict(prev_analytics["searchFallbackMeta"].get("at") or {}),
                        }
        except Exception:
            archive_map = {}

    # 기존 아카이브에서 삭제된 채널(예: 장르만 여의도) 기록 및 쇼츠(<=3분 또는 #shorts/쇼츠/숏츠) 즉시 제거
    active_channel_ids_main = {c.get("id") for c in channels if c.get("id")}
    if archive_map:
        archive_map = {
            vid: rec for vid, rec in archive_map.items()
            if (not active_channel_ids_main or (rec.get("channelKey") or "") in active_channel_ids_main)
            and not is_shorts_archive_rec(rec)
        }

    # 신규 주말 시사 라디오 3종 1회 자동 추가 (parserVersion < 3 최초 실행 시에만, 이미 있으면 건너뜀)
    if prev_parser_version < 3:
        existing_ids = {c.get("id") for c in channels}
        weekend_seeds = [
            {
                "id": "cbs-weekend-newsshow",
                "slot": "weekend",
                "name": "손수호의 주말뉴스쇼",
                "broadcaster": "CBS 표준FM",
                "schedule": "토 07:00~09:00",
                "host": "손수호",
                "videoId": "",
                "broadcastDate": "2026-12-26",
                "duration": "1:31:18",
                "updatedAt": "2026-12-26T09:05:00+09:00",
                "channelId": "UC4Aa3OPkMenwTANpf0oWVRQ",
                "channelUrl": "https://www.youtube.com/playlist?list=PLX6LonQ-H-DtS-jWduYRRk1aHqLubqQx6",
                "playlistId": "PLX6LonQ-H-DtS-jWduYRRk1aHqLubqQx6",
                "syncMode": "playlist",
                "strictKeywordMatch": True,
                "minDurationSec": 1200,
                "matchKeywords": ["주말뉴스쇼", "주말 뉴스쇼"],
                "excludeKeywords": ["박성태", "김현정", "댓꿀쇼", "하이라이트", "클립", "쇼츠"],
                "title": "손수호의 주말뉴스쇼 최신 방송 불러오는 중...",
                "panels": [],
                "topics": ["동기화 시 최신 주말뉴스쇼 방송 내용과 출연진이 자동 반영됩니다."]
            },
            {
                "id": "mbc-weekend-highkick",
                "slot": "weekend",
                "name": "김치형의 뉴스하이킥",
                "broadcaster": "MBC 표준FM",
                "schedule": "토·일 18:05~20:00",
                "host": "김치형",
                "videoId": "zfJIUZR3eAY",
                "broadcastDate": "2026-12-27",
                "duration": "45:00",
                "updatedAt": "2026-12-27T20:10:00+09:00",
                "channelId": "UCTTmtS2ljy1vyl_s-d_LEHQ",
                "channelUrl": "https://www.youtube.com/@mbcradio_sisa/videos",
                "playlistId": "",
                "syncMode": "auto",
                "strictKeywordMatch": True,
                "minDurationSec": 900,
                "matchKeywords": ["김치형"],
                "excludeKeywords": ["이정민", "시선집중", "바사삭", "헬마장", "정치인싸", "물음표"],
                "title": "12/27(일) 김치형의 뉴스하이킥 [찐텐정치] (노영희·이창근)",
                "panels": ["노영희", "이창근"],
                "topics": ["동기화 시 최신 주말 김치형의 뉴스하이킥 방송과 출연진이 자동 반영됩니다."]
            },
            {
                "id": "mbc-questionmark",
                "slot": "weekend",
                "name": "김경일의 물음표",
                "broadcaster": "MBC 표준FM",
                "schedule": "토 06:05~07:00 (유튜브 목 20:00)",
                "host": "김경일",
                "videoId": "",
                "broadcastDate": "2026-12-26",
                "duration": "45:26",
                "updatedAt": "2026-12-26T07:05:00+09:00",
                "channelId": "UCTTmtS2ljy1vyl_s-d_LEHQ",
                "channelUrl": "https://www.youtube.com/@mbcradio_sisa/videos",
                "playlistId": "",
                "syncMode": "auto",
                "strictKeywordMatch": True,
                "minDurationSec": 1200,
                "matchKeywords": ["물음표", "김경일"],
                "excludeKeywords": ["시선집중", "하이킥", "바사삭", "헬마장", "정치인싸"],
                "title": "12/26(토) 김경일의 물음표 최신 방송 불러오는 중...",
                "panels": [],
                "topics": ["동기화 시 최신 김경일의 물음표 방송 내용과 출연진이 자동 반영됩니다."]
            },
        ]
        for seed in weekend_seeds:
            if seed["id"] not in existing_ids:
                channels.append(seed)

    vid_cache = {}
    pl_cache = {}
    comments_cache = {}
    now_dt = datetime.now(KST)
    today_kst = now_dt.strftime("%Y-%m-%d")
    now_iso = now_dt.isoformat()

    # 하루 1회 2페이지(100개), 주 1회(또는 파서 업그레이드 시) 최대 10페이지(500개 · 190일 컷오프)까지 훑어
    # 1개월·3개월·6개월 채널 흐름 분석에 필요한 표본 확보 (190일 도달 시 조기 중단해 할당량 절약)
    d_95d_cutoff = (now_dt - timedelta(days=190)).strftime("%Y-%m-%d")
    d_30d_chk = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    clip_count_prev = sum(1 for r in archive_map.values() if r.get("videoType") == "clip")
    need_90d_backfill = (not bool(last_90d_backfill_date)) or (prev_parser_version < PARSER_VERSION)
    if not need_90d_backfill and last_90d_backfill_date:
        try:
            d90_dt = datetime.strptime(last_90d_backfill_date, "%Y-%m-%d").replace(tzinfo=KST)
            if (now_dt - d90_dt).days >= 7:
                need_90d_backfill = True
        except Exception:
            need_90d_backfill = True
    need_deep_backfill = need_90d_backfill or (last_backfill_date != today_kst) or (len(archive_map) < 100) or (clip_count_prev < 30)
    pages_per_tier = 10 if need_90d_backfill else (2 if need_deep_backfill else 1)
    cutoff_for_backfill = d_95d_cutoff if need_90d_backfill else ""

    # 채널별 과거 구간 풀영상 표본 수 점검 (30일 이전 데이터가 5편 미만이면 개별 추가 탐색)
    prev60_full_counts = {}
    for rec in archive_map.values():
        if rec.get("videoType") != "clip" and d_95d_cutoff <= (rec.get("broadcastDate") or "") < d_30d_chk:
            ck_p = rec.get("channelKey") or ""
            if ck_p:
                prev60_full_counts[ck_p] = prev60_full_counts.get(ck_p, 0) + 1

    # 업로드(UU) 클립 스캔은 할당량 절약을 위해 35분 쿨다운 적용 (하루 ~25회, 1유닛×고유채널)
    need_clip_scan = need_deep_backfill or not last_clip_scan_at
    if not need_clip_scan and last_clip_scan_at:
        try:
            last_cs_dt = datetime.fromisoformat(last_clip_scan_at.replace("Z", "+00:00"))
            if (now_dt - last_cs_dt).total_seconds() >= 20 * 60:
                need_clip_scan = True
        except Exception:
            need_clip_scan = True

    d_rich_keep_main = (now_dt - timedelta(days=35)).strftime("%Y-%m-%d")

    def record_video_in_archive(ch, v, video_type="full"):
        vid_id = v.get("id")
        if not vid_id:
            return
        sn = v.get("snippet") or {}
        st = v.get("statistics") or {}
        ld = v.get("liveStreamingDetails") or {}
        v_title = sn.get("title") or ""
        v_desc = sn.get("description") or ""
        v_api_tags = sn.get("tags") or []
        v_live = is_live_video(v, now_dt=now_dt)
        v_sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
        if video_type == "clip" and (v_sec < MIN_CLIP_DURATION_SEC or is_shorts_text(v_title, v_desc, v_api_tags)):
            archive_map.pop(vid_id, None)
            return
        v_date = today_kst if v_live else get_video_kst_date(v)
        try:
            vc = int(st.get("viewCount") or 0)
        except Exception:
            vc = 0
        try:
            cv = int(ld.get("concurrentViewers") or 0) if v_live else 0
        except Exception:
            cv = 0
        if v_date < d_rich_keep_main and not v_live:
            # 35일 이전 과거 기록은 채널 분석용 경량 필드만 고속 저장
            archive_map[vid_id] = {
                "videoId": vid_id,
                "channelKey": ch.get("id") or "",
                "channelName": ch.get("name") or "",
                "broadcaster": ch.get("broadcaster") or "",
                "slot": ch.get("slot") or "morning",
                "videoType": video_type,
                "broadcastDate": v_date,
                "duration": format_duration(v_sec, False),
                "durationSec": v_sec,
                "isLiveNow": False,
                "viewCount": vc,
            }
            return
        v_panels, v_topics, v_hashes, v_panel_roles = parse_description_full(
            v_title, v_desc, host=ch.get("host") or "", channel_name=ch.get("name") or "", api_tags=v_api_tags, past_hosts=ch.get("pastHosts")
        )
        v_yt_tags = extract_yt_tags(v_api_tags, channel_name=ch.get("name") or "")
        v_kws = extract_yama_keywords(v_title, v_topics, v_hashes, v_yt_tags, panel_names=v_panels, channel_name=ch.get("name") or "")
        archive_map[vid_id] = {
            "videoId": vid_id,
            "channelKey": ch.get("id") or "",
            "channelName": ch.get("name") or "",
            "broadcaster": ch.get("broadcaster") or "",
            "slot": ch.get("slot") or "morning",
            "videoType": video_type,
            "title": v_title[:160],
            "broadcastDate": v_date,
            "duration": format_duration(v_sec, v_live),
            "durationSec": v_sec,
            "isLiveNow": v_live,
            "viewCount": vc,
            "concurrentViewers": cv,
            "panels": v_panels[:25],
            "panelRoles": v_panel_roles,
            "hashtags": v_hashes[:8],
            "ytTags": v_yt_tags[:12],
            "keywords": v_kws[:14],
        }

    # 날짜 바뀌면 search.list 폴백 카운터 초기화
    if search_fallback_meta.get("date") != today_kst:
        search_fallback_meta["date"] = today_kst
        search_fallback_meta["count"] = 0
    search_calls_this_run = 0

    # 1단계: 현재 등록된 모든 videoId를 1회 배치 호출로 최신화 (제목·라이브 종료·동접자·조회수·설명글)
    existing_vids = [c.get("videoId") for c in channels if c.get("videoId")]
    current_vmap = fetch_videos_by_ids(existing_vids, vid_cache)
    for ch in channels:
        vid = ch.get("videoId")
        if vid and vid in current_vmap:
            v = current_vmap[vid]
            cid = (v.get("snippet") or {}).get("channelId")
            if cid and cid.startswith("UC") and not str(ch.get("channelId") or "").startswith("UC"):
                ch["channelId"] = cid
            # MBC 헬마장이 뉴스하이킥으로 스트림을 넘겨준 시간(평일 18:04~20:20)이라면 헬마장은 더 이상 LIVE가 아님
            if ch.get("id") == "mbc-helma" and is_mbc_highkick_live_window(now_dt) and is_live_video(v, now_dt=now_dt):
                ch["isLiveNow"] = False
                ch["concurrentViewers"] = 0
                if ch.get("duration") == "LIVE":
                    ch["duration"] = "1:00:00"
                ch["broadcastDate"] = today_kst
                ch["metricsSyncedAt"] = now_iso
            else:
                apply_video_details_to_channel(ch, v, ch.get("lastSyncSource") or "", today_kst, now_iso, is_new_episode=False, comments_cache=comments_cache, now_dt=now_dt)
                if not is_cut_clip_video(v, ch, "uploads", now_dt=now_dt):
                    record_video_in_archive(ch, v, video_type="full")
        elif vid:
            # 이전 videoId가 삭제·비공개·교체되어 API 응답에서 사라졌다면 좀비 LIVE 상태 즉시 해제
            if ch.get("isLiveNow"):
                ch["isLiveNow"] = False
                ch["concurrentViewers"] = 0
                if str(ch.get("duration") or "").strip().upper() == "LIVE":
                    ch["duration"] = "집계중"
            ch["metricsSyncedAt"] = now_iso
        else:
            # videoId가 비어있는 채널도 방어 정화
            if ch.get("isLiveNow"):
                ch["isLiveNow"] = False
                ch["concurrentViewers"] = 0

    # 2단계: LIVE 최우선 확인(UULV) -> 재생목록(PL)/실시간(UULV)/업로드(UU) 통합 최신 후보 비교 -> 필요 시 search.list 보완
    for ch in channels:
        mode = ch.get("syncMode") or "auto"
        cid = ch.get("channelId") or ""
        matched = None
        source = ""
        is_empty_channel = not bool(ch.get("videoId"))

        # (2-A) LIVE 최우선 탐색 (streams UULV)
        allow_live_scan = (
            (mode in ("auto", "streams") and cid.startswith("UC"))
            or (ch.get("id") == "cbs-weekend-newsshow" and now_dt.weekday() == 5 and cid.startswith("UC"))
        )
        if allow_live_scan:
            ch_need_hist = need_90d_backfill or (need_deep_backfill and prev60_full_counts.get(ch.get("id") or "", 0) < 3)
            stream_pages = 10 if ch_need_hist else pages_per_tier
            stream_items = fetch_playlist_videos("UULV" + cid[2:], 50, pl_cache, vid_cache, max_pages=stream_pages, stop_before_date=(d_95d_cutoff if ch_need_hist else ""))
            for item_v in stream_items:
                if is_full_archive_video(item_v, ch, "streams", now_dt=now_dt):
                    record_video_in_archive(ch, item_v, video_type="full")
            live_found = find_live_match(stream_items, ch, tier="streams", now_dt=now_dt)
            if live_found:
                matched = live_found
                source = "실시간 탭"

        # (2-B) 진행 중인 LIVE가 없을 때: 모든 후보 티어를 비교해 가장 최신(오늘 우선) 방송을 선택
        #       기존처럼 첫 티어에서 어제 영상이 잡혔다고 break 하지 않음! (질문하는 기자 누락 완벽 해결)
        if not matched:
            tiers = []
            if mode in ("auto", "playlist") and ch.get("playlistId"):
                tiers.append(("playlist", ch["playlistId"], 50, "재생목록"))
            if mode in ("auto", "streams") and cid.startswith("UC"):
                tiers.append(("streams", "UULV" + cid[2:], 50, "실시간 탭"))
            if mode in ("auto", "uploads") and cid.startswith("UC"):
                tiers.append(("uploads", "UU" + cid[2:], 50, "업로드"))

            best_score = None
            for tier, pid, max_r, label in tiers:
                # 이미 오늘 날짜의 진짜 풀영상을 앞 티어(PL/UULV)에서 찾았다면, 추가 UU 호출 생략해 API 절약
                if tier == "uploads" and best_score is not None and best_score[1] >= today_kst and best_score[2] >= 2 and not is_empty_channel:
                    continue
                ch_need_hist_b = need_90d_backfill or (need_deep_backfill and prev60_full_counts.get(ch.get("id") or "", 0) < 3)
                tier_pages = (10 if ch_need_hist_b else pages_per_tier) if (need_deep_backfill or (tier == "uploads" and (best_score is None or best_score[1] < today_kst))) else 1
                items = fetch_playlist_videos(pid, max_r, pl_cache, vid_cache, max_pages=tier_pages, stop_before_date=(d_95d_cutoff if tier_pages >= 3 else ""))
                for item_v in items:
                    if is_full_archive_video(item_v, ch, tier, now_dt=now_dt):
                        record_video_in_archive(ch, item_v, video_type="full")
                found = find_match(items, ch, tier, allow_short_fallback=False, now_dt=now_dt)
                if found:
                    sc = score_full_candidate(found, now_dt=now_dt, ch=ch)
                    if sc is not None and (best_score is None or sc > best_score):
                        best_score = sc
                        matched = found
                        source = label

            if not matched and is_empty_channel:
                for tier, pid, max_r, label in tiers:
                    items = fetch_playlist_videos(pid, max_r, pl_cache, vid_cache, max_pages=1)
                    found = find_match(items, ch, tier, allow_short_fallback=True, now_dt=now_dt)
                    if found:
                        matched = found
                        source = label
                        break

        # (2-C) 최후 보완: 정규 방송 시작 15분 지났는데도 오늘 방송을 못 찾았으면 제한적 search.list 보완
        #       (형제 채널 업로드, 100개+ 뉴스 쇼츠에 밀림 등 완벽 방어 · 하루 최대 5회/채널 90분 쿨다운)
        best_date_so_far = get_video_kst_date(matched) if matched else (ch.get("broadcastDate") or "")
        if (
            not (matched and is_live_video(matched, now_dt=now_dt))
            and best_date_so_far < today_kst
            and is_scheduled_today_and_started(ch, now_dt)
            and search_calls_this_run < 2
            and search_fallback_meta["count"] < 5
        ):
            ch_key_sf = ch.get("id") or ch.get("name") or ""
            last_sf_iso = (search_fallback_meta["at"] or {}).get(ch_key_sf) or ""
            allow_sf = True
            if last_sf_iso:
                try:
                    last_sf_dt = datetime.fromisoformat(last_sf_iso.replace("Z", "+00:00"))
                    if (now_dt - last_sf_dt).total_seconds() < 90 * 60:
                        allow_sf = False
                except Exception:
                    allow_sf = True
            if allow_sf:
                search_calls_this_run += 1
                search_fallback_meta["count"] += 1
                search_fallback_meta["at"][ch_key_sf] = now_iso
                sf_found = try_search_fallback(ch, today_kst, vid_cache, now_dt)
                if sf_found:
                    matched = sf_found
                    source = "검색 보완"

        if matched:
            cand_date = get_video_kst_date(matched)
            curr_date = ch.get("broadcastDate") or "1970-01-01"
            cand_ts = get_video_ts(matched)
            curr_ts = 0
            if ch.get("videoPublishedAt"):
                try:
                    curr_ts = datetime.fromisoformat(ch["videoPublishedAt"].replace("Z", "+00:00")).timestamp()
                except Exception:
                    curr_ts = 0
            cand_is_live = is_live_video(matched, now_dt=now_dt)

            # 현재 videoId가 오염된 오매칭 영상(24시간 실시간 스트리밍, 주말뉴스쇼에 평일 뉴스쇼 등)인지 검증!
            cur_vid = ch.get("videoId")
            cur_is_valid = is_stored_channel_video_valid(ch, current_vmap, now_dt=now_dt)
            cur_confirmed_live = bool(
                cur_is_valid
                and cur_vid
                and cur_vid in current_vmap
                and is_live_video(current_vmap[cur_vid], now_dt=now_dt)
                and not (ch.get("id") == "mbc-helma" and is_mbc_highkick_live_window(now_dt))
            )

            if cur_confirmed_live and not cand_is_live and matched["id"] != cur_vid:
                pass
            elif matched["id"] == cur_vid:
                apply_video_details_to_channel(ch, matched, source, today_kst, now_iso, is_new_episode=False, comments_cache=comments_cache, now_dt=now_dt)
            elif (not cur_is_valid) or cand_is_live or is_empty_channel or cand_date > curr_date or (cand_date == curr_date and (curr_ts == 0 or cand_ts >= curr_ts)):
                treat_as_reset = is_empty_channel or (not cur_is_valid)
                apply_video_details_to_channel(ch, matched, source, today_kst, now_iso, is_new_episode=not treat_as_reset, comments_cache=comments_cache, now_dt=now_dt)
                if treat_as_reset:
                    ch["videoId"] = matched["id"]
                    ch["broadcastDate"] = cand_date
                    ch["updatedAt"] = now_iso

    # 3단계: 업로드(UU) + 재생목록에서 '따로 잘라 올린 동영상 클립' 수집 -> archive_map(videoType="clip") & ch["dailyClips"] 갱신
    if need_clip_scan:
        for ch in channels:
            cid = ch.get("channelId") or ""
            clip_pools = []
            if cid.startswith("UC"):
                clip_pages = 8 if need_90d_backfill else pages_per_tier
                uu_items = fetch_playlist_videos("UU" + cid[2:], 50, pl_cache, vid_cache, max_pages=clip_pages, stop_before_date=cutoff_for_backfill)
                clip_pools.append(("uploads", uu_items))
            if ch.get("playlistId"):
                pl_clip_pages = 6 if need_90d_backfill else 1
                pl_items = fetch_playlist_videos(ch["playlistId"], 50, pl_cache, vid_cache, max_pages=pl_clip_pages, stop_before_date=cutoff_for_backfill)
                clip_pools.append(("playlist", pl_items))

            for tier_name, items in clip_pools:
                for item_v in items:
                    if is_cut_clip_video(item_v, ch, tier=tier_name, now_dt=now_dt):
                        record_video_in_archive(ch, item_v, video_type="clip")
        last_clip_scan_at = now_iso

    # 3.5단계: 6개월(180일) 과거 클립·풀영상 1회 깊은 백필 (공유 방송국 채널도 이전 90일 구간까지 완전 수집)
    #          고유 유튜브 channelId별로 묶어 1회만 페이지네이션하고, 1회 실행당 최대 450페이지 예산으로 할당량 보호
    #          (미완료 채널은 5분 뒤 다음 자동 실행에서 이어서 완료, 완료된 채널은 30일간 재탐색 생략)
    def ch_needs_180d_backfill(ch_obj):
        ck_id = ch_obj.get("id") or ""
        if not ck_id:
            return False
        last_d = deep_backfill_180d.get(ck_id) or ""
        if not last_d:
            return True
        try:
            dt_prev = datetime.strptime(last_d, "%Y-%m-%d").replace(tzinfo=KST)
            return (now_dt - dt_prev).days >= 30
        except Exception:
            return True

    pending_180d_channels = [c for c in channels if ch_needs_180d_backfill(c)]
    if pending_180d_channels:
        existing_old_vids = {
            vid for vid, rec in archive_map.items()
            if (rec.get("broadcastDate") or "") < d_rich_keep_main and int(rec.get("viewCount") or 0) > 0
        }
        deep_page_budget = 450
        deep_groups_done = 0

        # 공유 channelId별로 묶어 중복 API 호출 원천 제거
        cid_groups = {}
        pl_only_channels = []
        for ch_p in pending_180d_channels:
            cid_p = ch_p.get("channelId") or ""
            if cid_p.startswith("UC"):
                cid_groups.setdefault(cid_p, []).append(ch_p)
            elif ch_p.get("playlistId"):
                pl_only_channels.append(ch_p)
            else:
                deep_backfill_180d[ch_p.get("id") or ""] = today_kst

        for cid_p, grp_chs in cid_groups.items():
            if deep_groups_done > 0 and deep_page_budget <= 0:
                break
            all_chs_on_cid = [c for c in channels if (c.get("channelId") or "") == cid_p]
            # (a) 전체 업로드(UU) 최대 160페이지(8,000편, 190일 도달 시 조기 중단) -> 6개월 일반 클립 + 풀영상
            uu_deep_items, uu_done, uu_pages = fetch_playlist_videos_deep(
                "UU" + cid_p[2:],
                all_chs_on_cid,
                vid_cache,
                max_pages=160,
                stop_before_date=d_95d_cutoff,
                existing_old_vids=existing_old_vids,
                d_rich_keep=d_rich_keep_main,
                tier="uploads",
            )
            deep_page_budget -= uu_pages

            # (b) 실시간 탭(UULV) 최대 30페이지(1,500편, 190일 도달 시 조기 중단) -> 6개월 라이브·풀영상
            uulv_deep_items, uulv_done, uulv_pages = fetch_playlist_videos_deep(
                "UULV" + cid_p[2:],
                all_chs_on_cid,
                vid_cache,
                max_pages=30,
                stop_before_date=d_95d_cutoff,
                existing_old_vids=existing_old_vids,
                d_rich_keep=d_rich_keep_main,
                tier="streams",
            )
            deep_page_budget -= uulv_pages

            # (c) 해당 채널군 중 재생목록(PL)이 지정된 프로그램도 30페이지(1,500편) 깊은 탐색
            pl_items_by_ch = {}
            for ch_item in all_chs_on_cid:
                pl_id_item = ch_item.get("playlistId") or ""
                if pl_id_item:
                    pl_deep_items, _, pl_pages = fetch_playlist_videos_deep(
                        pl_id_item,
                        [ch_item],
                        vid_cache,
                        max_pages=30,
                        stop_before_date=d_95d_cutoff,
                        existing_old_vids=existing_old_vids,
                        d_rich_keep=d_rich_keep_main,
                        tier="playlist",
                    )
                    deep_page_budget -= pl_pages
                    pl_items_by_ch[ch_item.get("id") or ""] = pl_deep_items

            # 수집된 영상들을 같은 channelId 소속 모든 프로그램에 매칭해 아카이브 반영
            for ch_item in all_chs_on_cid:
                for item_v in uulv_deep_items:
                    if is_full_archive_video(item_v, ch_item, "streams", now_dt=now_dt):
                        record_video_in_archive(ch_item, item_v, video_type="full")
                for item_v in uu_deep_items:
                    if is_cut_clip_video(item_v, ch_item, tier="uploads", now_dt=now_dt):
                        record_video_in_archive(ch_item, item_v, video_type="clip")
                    elif is_full_archive_video(item_v, ch_item, "uploads", now_dt=now_dt):
                        record_video_in_archive(ch_item, item_v, video_type="full")
                for item_v in (pl_items_by_ch.get(ch_item.get("id") or "") or []):
                    if is_cut_clip_video(item_v, ch_item, tier="playlist", now_dt=now_dt):
                        record_video_in_archive(ch_item, item_v, video_type="clip")
                    elif is_full_archive_video(item_v, ch_item, "playlist", now_dt=now_dt):
                        record_video_in_archive(ch_item, item_v, video_type="full")

            if uu_done and uulv_done:
                for ch_item in grp_chs:
                    if ch_item.get("id"):
                        deep_backfill_180d[ch_item["id"]] = today_kst
            deep_groups_done += 1

        for ch_item in pl_only_channels:
            if deep_groups_done > 0 and deep_page_budget <= 0:
                break
            pl_deep_items, pl_done, pl_pages = fetch_playlist_videos_deep(
                ch_item.get("playlistId") or "",
                [ch_item],
                vid_cache,
                max_pages=30,
                stop_before_date=d_95d_cutoff,
                existing_old_vids=existing_old_vids,
                d_rich_keep=d_rich_keep_main,
                tier="playlist",
            )
            deep_page_budget -= pl_pages
            for item_v in pl_deep_items:
                if is_cut_clip_video(item_v, ch_item, tier="playlist", now_dt=now_dt):
                    record_video_in_archive(ch_item, item_v, video_type="clip")
                elif is_full_archive_video(item_v, ch_item, "playlist", now_dt=now_dt):
                    record_video_in_archive(ch_item, item_v, video_type="full")
            if pl_done and ch_item.get("id"):
                deep_backfill_180d[ch_item["id"]] = today_kst
            deep_groups_done += 1

    # 각 채널의 방송일(broadcastDate)에 따로 잘라 올린 당일 클립 목록(dailyClips)을 조회수 순으로 첨부
    for ch in channels:
        ch_key = ch.get("id") or ""
        target_date = ch.get("broadcastDate") or today_kst
        main_vid = ch.get("videoId") or ""
        day_clips = []
        for rec in archive_map.values():
            if rec.get("videoType") != "clip" or is_shorts_archive_rec(rec):
                continue
            if rec.get("channelKey") != ch_key:
                continue
            if rec.get("videoId") == main_vid:
                continue
            if rec.get("broadcastDate") == target_date:
                day_clips.append({
                    "videoId": rec.get("videoId"),
                    "title": rec.get("title"),
                    "duration": rec.get("duration"),
                    "durationSec": int(rec.get("durationSec") or 0) or parse_duration_str_sec(rec.get("duration")),
                    "viewCount": int(rec.get("viewCount") or 0),
                    "broadcastDate": rec.get("broadcastDate"),
                    "panels": (rec.get("panels") or [])[:6],
                })
        day_clips.sort(key=lambda x: x["viewCount"], reverse=True)
        ch["dailyClips"] = day_clips[:15]

    # 4단계: (A) 파서 버전 업그레이드 시 1회성 30일 풀영상 아카이브 일괄 재파싱 (요일 고정 출연진 등 과거 오염 자동 정화)
    need_parser_reparse = (prev_parser_version < PARSER_VERSION) and bool(archive_map)
    if need_parser_reparse:
        d_month_rp = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
        ch_by_key = {c.get("id"): c for c in channels if c.get("id")}
        reparse_ids = [
            vid for vid, rec in archive_map.items()
            if (rec.get("broadcastDate") or "") >= d_month_rp and rec.get("videoType") != "clip"
        ][:400]
        if reparse_ids:
            refreshed_rp = fetch_videos_by_ids(reparse_ids, vid_cache)
            for vid, v in refreshed_rp.items():
                rec = archive_map.get(vid)
                if not rec:
                    continue
                ch_obj = ch_by_key.get(rec.get("channelKey")) or {
                    "id": rec.get("channelKey") or "",
                    "name": rec.get("channelName") or "",
                    "broadcaster": rec.get("broadcaster") or "",
                    "slot": rec.get("slot") or "morning",
                    "host": "",
                }
                record_video_in_archive(ch_obj, v, video_type=rec.get("videoType") or "full")

        # 기존 90일 클립 아카이브 중 설명글/태그에 #shorts가 숨어 있거나 3분 이하인 쇼츠 1회 일괄 정화
        clip_verify_ids = [
            vid for vid, rec in list(archive_map.items())
            if rec.get("videoType") == "clip"
        ][:300]
        if clip_verify_ids:
            refreshed_clips = fetch_videos_by_ids(clip_verify_ids, vid_cache)
            for vid, v in refreshed_clips.items():
                sn = v.get("snippet") or {}
                c_sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
                if c_sec < MIN_CLIP_DURATION_SEC or is_shorts_text(sn.get("title") or "", sn.get("description") or "", sn.get("tags") or []):
                    archive_map.pop(vid, None)
                elif vid in archive_map:
                    archive_map[vid]["duration"] = format_duration(c_sec, False)
                    archive_map[vid]["durationSec"] = c_sec

    # 4단계: (B) 하루 1회 기존 90일 아카이브(클립+풀영상) 조회수 일괄 갱신 (50개당 1유닛)
    if need_deep_backfill and archive_map:
        d_90_ref = (now_dt - timedelta(days=90)).strftime("%Y-%m-%d")
        stale_ids = [
            vid for vid, rec in archive_map.items()
            if (rec.get("broadcastDate") or "") >= d_90_ref and vid not in vid_cache
        ][:350]
        if stale_ids:
            refreshed = fetch_videos_by_ids(stale_ids, vid_cache)
            for vid, v in refreshed.items():
                if vid in archive_map:
                    st = v.get("statistics") or {}
                    ld = v.get("liveStreamingDetails") or {}
                    live_now = is_live_video(v, now_dt=now_dt)
                    archive_map[vid]["isLiveNow"] = live_now
                    try:
                        archive_map[vid]["viewCount"] = int(st.get("viewCount") or archive_map[vid].get("viewCount") or 0)
                    except Exception:
                        pass
                    archive_map[vid]["concurrentViewers"] = int(ld.get("concurrentViewers") or 0) if live_now else 0
        last_backfill_date = today_kst
        if need_90d_backfill:
            last_90d_backfill_date = today_kst

    # 5단계: 채널 프로필 이미지(아바타) 배치 조회 (누락 채널 또는 하루 1회 1유닛)
    avatar_cids = [
        c.get("channelId") for c in channels
        if str(c.get("channelId") or "").startswith("UC") and (need_deep_backfill or not c.get("channelAvatar"))
    ]
    if avatar_cids:
        avatar_map = fetch_channel_avatars(avatar_cids)
        for ch in channels:
            cid = ch.get("channelId") or ""
            if cid in avatar_map:
                ch["channelAvatar"] = avatar_map[cid]

    rising_channels = []

    safe_channels = sanitize_utf8(channels)
    with open(CHANNELS_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_channels, f, ensure_ascii=False, indent=2)

    # 6단계: (선택) GitHub Secret에 GEMINI_API_KEY가 있으면 45분마다 (또는 브리핑 엔진 업그레이드 시 즉시) 클립 야마 중심 AI 브리핑 자동 갱신
    ai_briefing_obj = prev_ai_briefing
    if GEMINI_API_KEY:
        need_brief = (
            not isinstance(prev_ai_briefing, dict)
            or not prev_ai_briefing.get("text")
            or int(prev_ai_briefing.get("briefingVersion") or 0) < BRIEFING_VERSION
        )
        if not need_brief and prev_ai_briefing.get("generatedAt"):
            try:
                last_b_dt = datetime.fromisoformat(prev_ai_briefing["generatedAt"].replace("Z", "+00:00"))
                if (now_dt - last_b_dt).total_seconds() >= 45 * 60:
                    need_brief = True
            except Exception:
                need_brief = True
        if need_brief:
            gen_b = generate_server_ai_briefing(channels, now_dt, archive_map=archive_map)
            if gen_b:
                ai_briefing_obj = gen_b

    analytics_data = sanitize_utf8(
        build_analytics(
            archive_map,
            channels,
            today_kst,
            now_iso,
            rising_channels=rising_channels,
            last_discovery_at=last_discovery_at,
            last_backfill_date=last_backfill_date,
            last_90d_backfill_date=last_90d_backfill_date,
            last_clip_scan_at=last_clip_scan_at,
            ai_briefing=ai_briefing_obj,
            search_fallback_meta=search_fallback_meta,
            deep_backfill_180d=deep_backfill_180d,
        )
    )
    with open(ANALYTICS_PATH, "w", encoding="utf-8") as af:
        json.dump(analytics_data, af, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
