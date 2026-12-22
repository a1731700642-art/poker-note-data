"""사이트 글에서 '대회 이름 + 기간 + 장소 + 주소'를 뽑는다. 사이트마다 따로 짜지 않고, 어느 사이트에나 통하는 네 가지 방법을 함께 쓴다.
1) 검색 엔진용으로 적어 둔 행사 정보(JSON-LD)  2) 페이지에 들어 있는 자료 덩어리(JSON)  3) 날짜 범위가 적힌 칸 찾기  4) RSS, 사이트맵"""
import datetime as dt
import json
import re
from urllib.parse import urljoin

from common import clean, place, soup
from dates import find_ranges

QUICK = re.compile(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d|\d\s*(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\d{1,2}\s?[月월]|20\d\d\s?[.\-/年년]|\d{1,2}[./]\d{1,2}", re.I)
DULL = re.compile(r"^(?:more( info(rmation)?)?|read more|view( all| event| details| more)?|details?|learn more|add to calendar|buy (now|tickets?)|register( now)?|book( now)?|upcoming|ongoing|live|schedule|events?|festivals?|tournaments?|see (all|more)|info|here|link|results?|home|news|순위|결과|자세히( 보기)?|더 ?보기|일정|신청(하기)?|예약|바로가기|공지(사항)?|대회 ?일정|詳細|もっと見る|開催中|予定|festival dates?:?|dates?:?|when:?|where:?|date|기간|장소|날짜|미정|예정|진행 ?중|종료|tba|n/?a)$", re.I)
BLOCKS = ("li", "tr", "article", "section", "div", "p", "td", "a", "dl", "dd", "h1", "h2", "h3", "h4", "h5", "h6", "span", "figure", "button", "time", "strong", "b", "em")

def iso(s):
    m = re.match(r"\s*(20\d\d)-(\d\d)-(\d\d)", str(s or ""))
    if m:
        try: return dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError: return None
    if isinstance(s, (int, float)) and 1.6e9 < s < 2.2e9: return dt.datetime.fromtimestamp(s, dt.timezone.utc).date()
    if isinstance(s, (int, float)) and 1.6e12 < s < 2.2e12: return dt.datetime.fromtimestamp(s / 1000, dt.timezone.utc).date()
    return None

def item(title, s, e, link="", ctx="", where=""):
    title = clean(title, 140); pl = place(where or ctx) if (where or ctx) else ("", "")
    if not pl[0]: pl = place(title)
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
            if s <= e and (e - s).days <= 100: out.append(item(nm, s, e, u or base, nm + " " + wh, wh))
        for v in obj.values():
            if isinstance(v, (dict, list)): from_json(v, base, out, depth + 1)
    return out

def title_in(card, rng_texts):
    """칸 안에서 대회 이름을 고른다: 제목 태그 → 이름처럼 보이는 칸 → 링크 글 → 굵은 글 → 첫 줄"""
    def ok(t):
        t = clean(t, 160)
        for r in rng_texts: t = t.replace(r, " ")
        t = re.sub(r"\b(20\d\d)\b\s*$", r"\1", re.sub(r"\s+", " ", t)).strip(" -–—·|,:~•▶►[]()")
        if len(re.sub(r"[^A-Za-z가-힣ぁ-んァ-ン一-龥]", "", t)) < 3 or DULL.match(t): return ""
        if find_ranges(t) and len(t) < 40: return ""
        return t
    for sel in ("h1,h2,h3,h4,h5,h6", "[class*=title i],[class*=name i],[class*=heading i]", "a", "strong,b"):
        for x in card.select(sel):
            t = ok(x.get_text(" ", strip=True))
            if t and len(t) <= 140: return t
    for line in card.get_text("\n", strip=True).split("\n"):
        t = ok(line)
        if t and len(t) <= 140: return t
    return ""

def from_blocks(html, base, today=None, year=None, where=""):
    s = soup(html); out, used = [], set()
    for t in s(["script", "style", "noscript", "svg", "template", "iframe"]): t.decompose()
    marks = {}
    for x in s.find_all(BLOCKS):
        t = x.get_text(" ", strip=True)
        if len(t) > 700 or len(t) < 6 or not QUICK.search(t): continue
        r = find_ranges(t, today, year)
        if r: marks[id(x)] = (x, r, t)
    for i, (x, r, t) in list(marks.items()):
        if len(r) != 1: continue
        if any(id(c) in marks for c in x.find_all(BLOCKS)): continue          # 가장 안쪽 칸에서 시작한다
        card, ct = x, t
        for p in x.parents:                                                    # 다른 대회가 섞이기 전까지 바깥으로 넓힌다
            if p is None or p.name in ("body", "html", "[document]", "main"): break
            pt = p.get_text(" ", strip=True)
            if len(pt) > 700: break
            pr = marks[id(p)][1] if id(p) in marks else find_ranges(pt, today, year)
            if len({(a[0], a[1]) for a in pr}) > 1: break
            card, ct = p, pt
        k = (id(card))
        if k in used: continue
        used.add(k); a, b, m0, m1 = r[0]
        name = title_in(card, [t[m0:m1]])
        if not name:                                                           # 칸 안에 이름이 없으면 바로 앞 제목
            h = card.find_previous(["h1", "h2", "h3", "h4", "h5"])
            name = clean(h.get_text(" ", strip=True), 140) if h else ""
        if not name: continue
        link = ""
        for q in ([card] if card.name == "a" else []) + card.select("a[href]") + [pp for pp in card.parents if pp.name == "a"][:1]:
            h = q.get("href", "")
            if h and not h.startswith(("#", "javascript", "mailto", "tel")): link = urljoin(base, h); break
        alts = " ".join(im.get("alt", "") + " " + im.get("title", "") for im in card.select("img[alt],img[title],i[title],span[title]"))[:200]
        out.append(item(name, a, b, link or base, ct, (ct + " " + alts + " " + where)))
    return out

def from_html(html, base, today=None, year=None, where=""):
    out = []; s = soup(html)
    for t in s.find_all("script"):
        ty = (t.get("type") or "").lower(); tx = t.string or t.get_text() or ""
        if "json" not in ty or len(tx) > 6_000_000: continue
        try: out += from_json(json.loads(tx), base)
        except ValueError: pass
    out += from_blocks(html, base, today, year, where)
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
    from bs4 import BeautifulSoup
    s = BeautifulSoup(xml, "xml")
    return [x.get_text(strip=True) for x in s.select("sitemap > loc")], [(x.find("loc").get_text(strip=True), x.find("lastmod").get_text(strip=True)[:10] if x.find("lastmod") else "") for x in s.find_all("url") if x.find("loc")]
