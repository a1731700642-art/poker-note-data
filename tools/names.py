"""주최사 사이트에 적힌 대회 이름을 앱에서 쓰는 이름으로 고친다. 예) 2027 Osaka #01 → JOPT 2027 오사카 #01, Taipei, Taiwan 2027 → APT Taipei 2027
이름으로 쓰기 어려운 글(문장, 광고, 달 이름뿐인 것)이면 빈 글을 돌려준다."""
import re
import unicodedata
from urllib.parse import unquote, urlsplit

import match as M
from dates import find_ranges
from places import CITY, LAND, cities, land, where

WORD = {"festival": "페스티벌", "championship": "챔피언십", "championships": "챔피언십", "series": "시리즈", "cup": "컵", "classic": "클래식", "grand final": "그랜드 파이널", "grand finals": "그랜드 파이널", "spring": "스프링", "summer": "서머", "autumn": "오텀", "fall": "폴", "winter": "윈터", "masters": "마스터스", "season": "시즌", "super": "슈퍼", "million": "밀리언", "millions": "밀리언스", "open": "오픈", "showdown": "쇼다운", "special": "스페셜", "circuit": "서킷",
        "poker": "포커", "tour": "투어", "event": "이벤트", "western": "웨스턴", "carmen": "카르멘", "signature": "시그니처", "metro": "메트로", "megastack": "메가스택", "wynn": "윈", "battle of": "배틀 오브", "walk to a": "워크 투 어", "okada": "오카다", "champs": "챔프스"}
WORD = [(re.compile(r"(?<![A-Za-z])" + re.escape(k) + r"(?![A-Za-z])", re.I), v) for k, v in sorted(WORD.items(), key=lambda x: -len(x[0]))]
MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
# 이름이 아니라 문장이나 안내 글에 쓰이는 말, 대회 안의 한 경기나 부대 행사를 가리키는 말
NOISE = re.compile(r"\b(?:reminder|unfortunately|postpon\w*|cancel\w*|heads? to|return\w*|announc\w*|reveal\w*|unveil\w*|welcome|join|want|choose|register|registration|book(?:ing)?|hotels?|travel|package|room rate|stay|tickets?|upcoming|updates?|news|results?|recap|winners?|wins?|won|live (?:stream|reporting)|full schedule|structure|satellites?|qualifiers?|freerolls?|day ?\d\w?|flights?|main event|side events?|event ?#?\d|high ?rollers?|no[- ]limit|hold'?em|omaha|plo|nlh|bounty|turbo|freezeout|ladies|seniors|last chance|warm[- ]?up|estimate|guaranteed?|gtd|prize|buy[- ]?in|tba|tbc|tbd|coming soon|venue|location|online|industry|conference|expo|backgammon|blackjack|baccarat|calendar|festivals|events|tournaments)\b|새틀|예선|안내|공지|결과|우승|신청|참가|접수|모집|이벤트|컨벤션|호텔|취소|연기|保証|大会|予選|開催|予定", re.I)
EDITION = re.compile(r"#\s?\d+|(?<![A-Za-z\d])\d{1,2}(?:st|nd|rd|th)\b|\b(?:II|III|IV|VI|VII|VIII|IX|XI|XII|XIII|XIV|XV|V|X)\b|제\s?\d+\s?회|시즌\s?\d+|[Ss](?:eason |EASON |eries |ERIES )?\d{1,2}\b|(?<![A-Za-z\d.,])\d{1,3}(?![A-Za-z\d.,])")
SEASON = re.compile(r"\b(?:spring|summer|autumn|fall|winter|classic|grand finals?|championships?)\b", re.I)      # QPC Winter 처럼 철 이름으로 나누는 대회
EN = re.compile(r"[A-Za-z]")
def word(a): return r"(?<![A-Za-z0-9])" + re.escape(a) + r"(?![A-Za-z0-9])" if EN.match(a) else re.escape(a)

def tidy(t):
    """앞뒤 군더더기를 뺀다: 그림 글자, 화살표, 줄 뒤의 사이트 이름, 'Special Event:' 같은 머리말"""
    t = unicodedata.normalize("NFKC", t or ""); t = "".join(c for c in t if unicodedata.category(c) not in ("So", "Cs", "Co", "Cf"))
    t = re.split(r"\s+[|›»]\s*|\s*[›»→]\s*$", t.strip())[0]; t = re.sub(r"^\s*(?:special event|upcoming|next|festival)\s*[:\-–]\s*", "", t, flags=re.I)
    return re.sub(r"\s+[-–]\s+[A-Z]{2}$", "", re.sub(r"\s+", " ", t).strip(" -–—·:,."))                                    # 'São Paulo - SP' 의 주 이름

def from_slug(u, ser):
    """주소 끝의 이름: .../wsop-circuit-card-casino-february-2027/ → wsop circuit card casino 2027"""
    w = [x for x in re.split(r"[-_]+", unquote(urlsplit(u).path).rstrip("/").split("/")[-1].lower()) if x]
    if len(w) < 3 or not any(re.search(word(a), " ".join(w), re.I) for a in ser.get("aliases", [])): return ""
    t = re.sub(r"\.(?:html?|php|aspx?|jhtml|pdf)$", "", " ".join(w)); t = re.sub(r"\b" + MON + r"\b|\b20\d\d\b|\bseason$", " ", t, flags=re.I); t = re.sub(r"\s+", " ", t).strip().title()
    lb = ser.get("label") or ""; return re.sub(word(lb), lb, t, flags=re.I) if lb else t

def good(t, ser, brands):
    """대회 이름으로 쓸 만한가: 너무 길거나 문장이거나, 시리즈 이름·해·달을 빼면 남는 것이 없으면 아니다"""
    if not 3 <= len(t) <= 64 or NOISE.search(t) or re.search(r"[!?$€£₩¥;\"“”。、]|[.:]\s|\.$|\d{1,3}(?:,\d{3})+|https?:", t) or find_ranges(t): return False
    if any(re.search(word(a), t, re.I) for a in ser.get("solo", [])): return True
    r = t
    for b in brands: r = re.sub(word(b), " ", r, flags=re.I)
    r = re.sub(r"\b" + MON + r"\b|\b20\d\d\b", " ", r, flags=re.I); return bool(where(r)[0] or land(r) or EDITION.search(r) or M.toks(r) or SEASON.search(r))

def make(raw, ser, start, city="", country=""):
    """(앱에서 쓸 이름, 원래 이름, 문서 id 에 쓸 말). 이름으로 쓰기 어려우면 모두 빈 글"""
    t = tidy(raw); label = ser.get("label", ser["name"]); ab = sorted(set(ser.get("abbr", [])) | {ser["name"]} | ({label} if label else set()), key=len, reverse=True); solo = next((a for a in ser.get("solo", []) if re.search(word(a), t, re.I)), "")
    if not good(t, ser, ab): return "", "", ""
    has = any(re.search(word(a), t, re.I) for a in ab)
    if ser.get("tour") == "KR" and not has and not any(re.search(word(a), t, re.I) for a in ser.get("aliases", [])): return "", "", ""      # 국내 대회는 이름에 시리즈 이름이 있는 것만
    body, y = t, re.search(r"\b20\d\d\b", t); year = y[0] if y else start[:4]; keep = bool(solo) and not has                    # keep: 이름이 그 자체로 완성된 것(PokerStars Open Campione)
    if label and not keep:
        for a in ab: body = re.sub(word(a), " ", body, flags=re.I)
    body = re.sub(r"\b20\d\d\b", " ", body)
    for _, p in LAND:                                                                                                      # 'Taipei, Taiwan' 은 도시만 남긴다
        b2 = re.sub(r"\s*,\s*" + p.pattern, "", body, flags=re.I)
        if where(b2)[0] or b2 == body: body = b2
    body = re.sub(r"\s*,\s*|\s+", " ", body).strip(" -–—·,:|"); full = ser.get("full") or ser["name"]
    en = t if (has and not ser.get("full")) or keep or not label else (full + " " + body + ("" if EDITION.search(body) else " " + year))
    sl = " ".join(x for x in ("" if keep or not label else label if label.isascii() else full, year if ser.get("yearFirst") else "", body, "" if ser.get("yearFirst") else year) if x)
    if ser.get("en"): body = " ".join(w.title() if w.isupper() and len(w) > 4 and w != "LATAM" else w for w in body.split())
    else:
        for k, _, p in CITY: body = p.sub(k, body)
        for k, p in LAND: body = p.sub(k, body)
        for p, v in WORD: body = p.sub(v, body)
    head = "" if keep and (ser.get("en") or not label) else label
    if keep and head and re.fullmatch(word(solo) + r"\W*", re.sub(r"\b20\d\d\b", " ", t).strip(), re.I): body = ""              # 이름이 곧 시리즈 이름인 것
    if not body.strip() and not ser.get("en") and not cities(label) and not any(k in label for k, _ in LAND): body = city or country                # 시리즈 이름뿐이면 도시를 붙인다
    nth = re.match(r"(제\s?\d+\s?회)\s+(.+)$", body)
    if nth and head: return f"{nth[1]} {head} {nth[2]}", "", sl                                                            # 제10회 WPL 홀덤 마스터스
    if ser.get("yearFirst"): out = [head, year, body]
    else: out = [head, body, "" if not ser.get("en") and EDITION.search(body) else year]                                   # '27', '시즌3', '4th' 처럼 회차가 있으면 해를 붙이지 않는다
    f = lambda x: re.sub(r"\s+", " ", x).strip(); return f(" ".join(x for x in out if x)), "" if re.search("[가-힣]", en) else f(en), f(sl)
