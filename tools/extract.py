"""사이트 글에서 '대회 이름 + 기간 + 장소 + 주소'를 뽑는다. 사이트마다 따로 짜지 않고, 어느 사이트에나 통하는 네 가지 방법을 함께 쓴다.
1) 검색 엔진용으로 적어 둔 행사 정보(JSON-LD)  2) 페이지에 들어 있는 자료 덩어리(JSON)  3) 날짜 범위가 적힌 칸 찾기  4) RSS, 사이트맵"""
import datetime as dt
import json
import re
from urllib.parse import urljoin

from common import clean, place, soup
from dates import DM, KMD, MD, YMD, find_ranges  # noqa: F401 (다른 파일이 X.find_ranges 로 쓴다)

QUICK = re.compile(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d|\d\s*(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\d{1,2}\s?[月월]|20\d\d\s?[.\-/年년]|\d{1,2}[./]\d{1,2}|\d\s+de\s+(?:jan|fev|feb|mar|abr|mai|may|jun|jul|ago|set|sep|out|oct|nov|dez|dic|ene)", re.I)
DULL = re.compile(r"^(?:more( info(rmation)?)?|read more|view( all| event| details| more)?|details?|learn more|add to calendar|buy (now|tickets?)|register( now)?|book( now)?|upcoming|ongoing|live|schedule|events?|festivals?|tournaments?|see (all|more)|info|here|link|results?|home|news|순위|결과|자세히( 보기)?|더 ?보기|일정|신청(하기)?|예약|바로가기|공지(사항)?|대회 ?일정|詳細|もっと見る|開催中|予定|festival dates?:?|dates?:?|when:?|where:?|date|기간|장소|날짜|미정|예정|開催(?:場所|日程|日時|期間|日|地)|会場|場所|日程|日時|期間|venue|location|진행 ?중|종료|tba|n/?a|公式サイト.*|公式.{0,4}|詳細はこちら.*|こちら.{0,3}|official (?:web)?(?:site|page).{0,4}|공식 ?(?:사이트|홈페이지|페이지).{0,6}|visit website|website|saiba mais|em breve|pr[oó]ximas? etapas?|veja como foi|realizado|inscreva-se|m[aá]s informaci[oó]n|pr[oó]ximamente|ver m[aá]s|en savoir plus|mehr infos?|all series|full schedule|main event|메인 ?이벤트|event schedule|schedule & results|마지막 갱신.{0,20}|최근 갱신.{0,20}|last updated.{0,30}|register as .{0,20}|log ?in|sign ?in)$", re.I)
LABEL = re.compile(r"^(?:[■●・▶◆🗓📅\-*]\s*)?(?:開催)?(?:予定)?(?:日程|日時|期間|場所|会場|開催日|開催地)|^(?:대회 ?)?(?:일정|기간|일시|날짜|장소)\b|^(?:festival )?dates?\b|^when\b", re.I)
ONEDATE = re.compile("|".join("(?:" + re.sub(r"[?]P<[a-z]>", "", x) + ")" for x in (MD, DM, YMD, KMD)), re.I)   # 날짜 하나
MONEYISH = re.compile(r"\b(?:gtd|guaranteed|usd|krw|twd|eur|php|vnd|jpy|cny|hkd|million|billion|total|prize|buy-?in|events?|entries)\b|총상금|보장|억|만|원|円|保証|総額", re.I)      # "1,900,000,000 GTD" 는 이름이 아니다
FRAG = re.compile(r"[、。]$|日間に|連休|エントリー$|円?保証$|できる$|共催$|(?:は|が|を|に)、?$|入賞|開催(?:され|します|決定)|합니다|입니다|에서$|부터[,，]?|까지는|열린다|열리고|별도 신청|신청 없|매일 \d+회|앞으로|^\d{1,2}월|^[월화수목금토일]\)|\(일\)에는|요일$|^이번 (?:주|달)$|대회 일정$|기준$|まとめ|開催予定|公式.{0,12}こちら|の開催日程|日間$|にまたがる|をまたぐ|^(?:에|에서|은|는|이|가|을|를|와|과|로|으로|의)\s|있다[.]?$|한다[.]?$|된다[.]?$|이다[.]?$|\d{1,2}월 [첫둘셋넷다]\S* ?(?:째)? ?주")        # 문장 토막도 이름이 아니다
HEADDAY = re.compile(r"^\s*[【\[(（]\s*(?:(20\d\d)\s?[./年]\s?)?(\d{1,2})\s?[./月]\s?(\d{1,2})\s?日?\s*(?:[（(][^）)]{1,3}[）)])?\s*[】\])）]\s*(\S.*)$")      # 【12.27】 대회 이름
HEADS = [False]   # 글 가운데 대회마다 소제목이 있는 페이지: 소제목을 이름으로 쓰고 그 아래에서 가장 긴 기간을 고른다
BLOCKS = ("li", "tr", "article", "section", "div", "p", "td", "a", "dl", "dd", "h1", "h2", "h3", "h4", "h5", "h6", "span", "figure", "button", "time", "strong", "b", "em")

def iso(s):
    m = re.match(r"\s*(20\d\d)-(\d\d)-(\d\d)", str(s or ""))
    if m:
        try: return dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError: return None
    if isinstance(s, (int, float)) and 1.6e9 < s < 2.2e9: return dt.datetime.fromtimestamp(s, dt.timezone.utc).date()
    if isinstance(s, (int, float)) and 1.6e12 < s < 2.2e12: return dt.datetime.fromtimestamp(s / 1000, dt.timezone.utc).date()
    return None

PRE = re.compile(r"^(?:ongoing|upcoming|live now|live|new|featured|next|registration open|開催中|開催予定|進行中|진행 ?중|예정|접수 ?중)\s*[:·|\-–]?\s+(?=\S)", re.I)
def item(title, s, e, link="", ctx="", where="", base=""):
    title = PRE.sub("", clean(title, 140)); pl = ("", "")
    for t in (title, where, ctx, base):
        if t and not pl[0]: pl = place(t)
    return {"title": title, "start": str(s), "end": str(e), "country": pl[0], "region": pl[1], "link": link if str(link).startswith("http") else "", "ctx": clean(ctx, 200)}

def words(v):
    """JSON 안의 이름·장소 값: 글이거나 {ko:..., en:...} 이거나 {name:...}"""
    if isinstance(v, str): return v
    if isinstance(v, dict):
        for k in ("en", "ko", "name", "title", "rendered", "text", "value", "city", "country"):
            if isinstance(v.get(k), (str, dict)): 
                w = words(v[k])
                if w: return w
    if isinstance(v, list) and v: return words(v[0])
    return ""

SK = ("startdate", "start_date", "startat", "start_at", "datestart", "date_start", "starttime", "start_time", "startsat", "starts_at", "start", "from", "begindate", "begin_date", "fromdate", "from_date", "opendate", "eventstartdate", "event_start_date", "startdt", "start_dt", "sdate", "strtdt")
EK = ("enddate", "end_date", "endat", "end_at", "dateend", "date_end", "endtime", "end_time", "endsat", "ends_at", "end", "to", "finishdate", "finish_date", "todate", "to_date", "closedate", "eventenddate", "event_end_date", "enddt", "end_dt", "edate")
NK = ("name", "title", "eventname", "event_name", "festivalname", "festival_name", "seriesname", "series_name", "tournamentname", "headline", "subject", "label")
PK = ("location", "venue", "place", "country", "city", "address", "region", "casino", "countryname", "country_name", "cityname", "area")
LK = ("url", "link", "href", "permalink", "website", "slug", "path")

WHERE = [""]   # 자료처의 기본 장소(JSON 안에 장소가 없을 때)
def from_json(obj, base, out=None, depth=0):
    out = [] if out is None else out
    if depth > 14 or len(out) > 800: return out
    if isinstance(obj, list):
        for x in obj: from_json(x, base, out, depth + 1)
    elif isinstance(obj, dict):
        low = {str(k).lower(): k for k in obj}
        s = next((iso(obj[low[k]]) for k in SK if k in low and iso(obj[low[k]])), None)
        nm = next((words(obj[low[k]]) for k in NK if k in low and words(obj[low[k]])), "")
        if s and nm:
            e = next((iso(obj[low[k]]) for k in EK if k in low and iso(obj[low[k]])), None) or s
            wh = " ".join(json.dumps(obj[low[k]], ensure_ascii=False)[:300] for k in PK if k in low)
            u = next((words(obj[low[k]]) for k in LK if k in low and words(obj[low[k]])), "")
            u = u if u.startswith("http") else urljoin(base, u) if u.startswith("/") else ""
            if s <= e and (e - s).days <= 100: out.append(item(nm, s, e, u or base, nm + " " + wh, wh, WHERE[0]))
        for v in obj.values():
            if isinstance(v, (dict, list)): from_json(v, base, out, depth + 1)
    return out

def title_in(card, rng_texts):
    """칸 안에서 대회 이름을 고른다: 제목 태그 → 이름처럼 보이는 칸 → 링크 글 → 굵은 글 → 첫 줄"""
    def ok(t):
        t = clean(t, 160)
        for r in rng_texts:
            if r.strip(): t = t.replace(r, " ")
        t = re.sub(r"\b(20\d\d)\b\s*$", r"\1", re.sub(r"\s+", " ", t)).strip(" -–—·|,:~•▶►[]()"); t += ")" if t.count("(") > t.count(")") else ""
        if len(re.sub(r"[^A-Za-z가-힣ぁ-んァ-ン一-龥]", "", ONEDATE.sub(" ", t))) < 3 or DULL.match(t): return ""
        if find_ranges(t) and len(t) < 40: return ""
        if len(re.sub(r"[^A-Za-z가-힣ぁ-んァ-ン一-龥]", "", MONEYISH.sub(" ", t))) < 3 or FRAG.search(t): return ""
        return t
    for sel in ("h1,h2,h3,h4,h5,h6", "[class*=title i],[class*=name i],[class*=heading i]", "a", "strong,b"):
        for x in card.select(sel):
            t = ok(x.get_text(" ", strip=True))
            if t and len(t) <= 140: return t
    for line in card.get_text("\n", strip=True).split("\n"):
        t = ok(line)
        if t and len(t) <= 140: return t
    return ""

def ranges(t, today, year):
    """기간 찾기. 기간에 해가 없는데 같은 칸에 해가 하나만 적혀 있으면 그 해로 읽는다"""
    r = find_ranges(t, today, year)
    if r and year is None:
        ys = {int(y) for y in re.findall(r"(?<!\d)(20[12]\d)(?!\d)", t)}
        if len(ys) == 1 and any(a.year not in ys and b.year not in ys for a, b, *_ in r): r = find_ranges(t, today, ys.pop())
    return r

def from_blocks(html, base, today=None, year=None, where=""):
    s = soup(html); out, used = [], set()
    for t in s(["script", "style", "noscript", "svg", "template", "iframe"]): t.decompose()
    marks = {}
    for x in s.find_all(BLOCKS):
        t = x.get_text(" ", strip=True)
        if len(t) > 700 or len(t) < 6 or not QUICK.search(t): continue
        r = ranges(t, today, year)
        if r: marks[id(x)] = (x, r, t)
    for i, (x, r, t) in list(marks.items()):
        if len(r) != 1: continue
        if any(id(c) in marks for c in x.find_all(BLOCKS)): continue          # 가장 안쪽 칸에서 시작한다
        card, ct, rt = x, t, t                                                 # rt: r 의 위치가 가리키는 글
        for p in x.parents:                                                    # 다른 대회가 섞이기 전까지 바깥으로 넓힌다
            if p is None or p.name in ("body", "html", "[document]", "main"): break
            pt = p.get_text(" ", strip=True)
            if len(pt) > 700: break
            pr = marks[id(p)][1] if id(p) in marks else ranges(pt, today, year)
            if len({(a[0], a[1]) for a in pr}) > 1: break
            if {(a[0], a[1]) for a in pr} != {(a[0], a[1]) for a in r}:           # 넓혔더니 해가 정해져 날짜가 바뀌면 그쪽을 믿는다
                if pr: r, rt = pr, pt
            card, ct = p, pt
        k = (id(card))
        if k in used: continue
        used.add(k); a, b, m0, m1 = r[0]
        name = "" if HEADS[0] or LABEL.match(ct) and not card.select("h1,h2,h3,h4,h5,h6") else title_in(card, [rt[m0:m1]])      # "일정: ..." 처럼 이름표만 있는 줄은 위 제목이 대회 이름이다
        if not name:                                                           # 칸 안에 이름이 없으면 바로 앞 제목
            h = card.find_previous(["h2", "h3", "h4"] if HEADS[0] else ["h1", "h2", "h3", "h4", "h5"])
            name = clean(h.get_text(" ", strip=True), 140) if h else ""
        if not name or FRAG.search(name) or DULL.match(name): continue
        if HEADS[0] and HEADDAY.match(name): continue                          # 하루짜리로 적힌 소제목: 아래에서 그 날짜로 넣는다
        link = ""
        for q in ([card] if card.name == "a" else []) + card.select("a[href]") + [pp for pp in card.parents if pp.name == "a"][:1]:
            h = q.get("href", "")
            if h and not h.startswith(("#", "javascript", "mailto", "tel")): link = urljoin(base, h); break
        alts = " ".join(im.get("alt", "") + " " + im.get("title", "") for im in card.select("img[alt],img[title],i[title],span[title]"))[:200]
        out.append(item(name, a, b, link or base, ct, ct + " " + alts, where))
    if HEADS[0]:
        for h in s.select("h2,h3,h4"):
            t = clean(h.get_text(" ", strip=True), 160); r = find_ranges(t, today, year); one = HEADDAY.match(t)
            if one and not r and not FRAG.search(one[4]):
                now = today or dt.date.today(); y = int(one[1] or year or now.year)
                try:
                    d1 = dt.date(y, int(one[2]), int(one[3]))
                    if not one[1] and not year and d1 < now - dt.timedelta(days=75): d1 = d1.replace(year=y + 1)
                    out.append(item(one[4], d1, d1, base, one[4], one[4], where))
                except ValueError: pass
            if len(r) == 1 and (r[0][1] - r[0][0]).days >= 1:
                n = re.sub(r"^[\s】\])）:：|-]+|[\s【\[(（:：|-]+$", "", (t[:r[0][2]] + " " + t[r[0][3]:]).replace("【】", " ").replace("【 】", " ").strip())
                if len(n) >= 5: out = [x for x in out if x["title"] != t]; out.append(item(n, r[0][0], r[0][1], base, n, n, where))
        best = {}
        for x in out:
            o = best.get(x["title"])
            if not o or (iso(x["end"]) - iso(x["start"])) > (iso(o["end"]) - iso(o["start"])): best[x["title"]] = x
        out = list(best.values())
    return out

DAILY = re.compile(r"(20\d\d-\d\d-\d\d)\s+([A-Za-z][A-Za-z&'’. -]{3,48}?)\s+(?=\d{1,2}\s)")
def from_daily(text, base, where=""):
    """달력 칸마다 날짜와 대회 이름이 되풀이되는 페이지: 이어진 날을 한 대회로 묶는다"""
    days = {}
    for a, n in DAILY.findall(text): days.setdefault(clean(n, 60), set()).add(iso(a))
    out = []
    for n, ds in days.items():
        run = []
        for d in sorted(x for x in ds if x) + [None]:
            if run and (d is None or (d - run[-1]).days > 2):
                if len(run) >= 3: out.append(item(n, run[0], run[-1], base, n, "", where))
                run = []
            if d: run.append(d)
    return out

def from_html(html, base, today=None, year=None, where=""):
    out = []; s = soup(html); WHERE[0] = where
    for t in s.find_all("script"):
        ty = (t.get("type") or "").lower(); tx = t.string or t.get_text() or ""
        if "json" not in ty or len(tx) > 6_000_000: continue
        try: out += from_json(json.loads(tx), base)
        except ValueError: pass
    out += from_blocks(html, base, today, year, where)
    if not out:
        for t in s(["script", "style", "noscript"]): t.decompose()
        out = from_daily(re.sub(r"\s+", " ", s.get_text(" ")), base, where)
    return out

def anchors(html, base):
    """페이지의 링크 목록 [(글, 주소)]"""
    out, seen = [], set()
    for a in soup(html).select("a[href]"):
        h = a.get("href", ""); t = clean(a.get_text(" ", strip=True) or a.get("title") or a.get("aria-label") or "", 160)
        if not h or h.startswith(("#", "javascript", "mailto", "tel")): continue
        u = urljoin(base, h)
        if u.startswith("http") and (u, t) not in seen: seen.add((u, t)); out.append((t, u))
    return out

def from_rss(xml):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(xml, "xml"); out = []
    for it in s.find_all(["item", "entry"])[:80]:
        g = lambda n: (it.find(n).get_text(" ", strip=True) if it.find(n) else "")
        l = it.find("link"); link = (l.get("href") or l.get_text(strip=True)) if l else ""
        out.append({"title": clean(g("title"), 200), "link": link, "date": clean(g("pubDate") or g("published") or g("updated") or g("date"), 40), "desc": clean(g("description") or g("summary"), 600)})
    return out

def from_sitemap(xml):
    """사이트맵은 수만 줄일 수 있어 글자만 훑는다"""
    import html
    def loc(b): m = re.search(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", b); return html.unescape(m[1]) if m else ""
    subs = [loc(b) for b in re.findall(r"<sitemap[ >].*?</sitemap>", xml, re.S)]; urls = []
    for b in re.findall(r"<url[ >].*?</url>", xml, re.S):
        m = re.search(r"<lastmod>\s*(?:<!\[CDATA\[)?\s*(\d{4}-\d\d-\d\d)", b); u = loc(b)
        if u: urls.append((u, m[1] if m else ""))
    return [x for x in subs if x], urls
