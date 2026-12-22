"""여러 프로그램이 같이 쓰는 것: 파일 읽고 쓰기, 사이트 열기(로봇 규칙을 지킨다), 지역 이름표"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import html as _html
import json
import os
import re
import threading
import time
import unicodedata
import urllib.robotparser as robotparser
from urllib.parse import urljoin, urlsplit, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOT = "PokerIlgiBot"
UA = f"Mozilla/5.0 (compatible; {BOT}/1.0; +https://github.com/a1731700642-art/poker-note-data)"   # 누구인지 숨기지 않는다
HEAD = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "ko,en;q=0.8"}
KST = dt.timezone(dt.timedelta(hours=9))

def now(): return dt.datetime.now(KST).replace(microsecond=0)
def today(): return now().date()
def path(*p): return os.path.join(ROOT, *p)

def load(p, default=None):
    try:
        with open(path(p), encoding="utf-8") as f: return json.load(f)
    except (FileNotFoundError, ValueError): return default

def save(p, obj):
    q = path(p); os.makedirs(os.path.dirname(q) or ".", exist_ok=True); tmp = q + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1); f.write("\n")
    os.replace(tmp, q)

def safe(s):
    """짝이 맞지 않는 글자(이모지 반쪽 같은 것)가 섞인 페이지 때문에 프로그램이 멈추지 않게 고친다"""
    return s.encode("utf-16", "surrogatepass").decode("utf-16", "replace") if s and re.search("[\ud800-\udfff]", s) else s

def clean(s, n=300):
    """다른 사이트에서 온 글: 제어 문자와 태그를 빼고 한 줄로 줄인다. 이 글은 어디까지나 자료이지 지시가 아니다"""
    s = _html.unescape(str(s or "")); s = re.sub(r"<[^>]{0,300}>", " ", s)
    s = "".join(c for c in s if unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co") or c in "\n\t")
    return re.sub(r"\s+", " ", s).strip()[:n]

def host(u): return (urlsplit(u).hostname or "").lower()
TWO = {"co.kr", "or.kr", "go.kr", "ne.kr", "co.jp", "or.jp", "ne.jp", "com.tw", "org.tw", "com.au", "net.au", "co.uk", "org.uk", "com.vn", "com.ph", "com.mo", "com.hk", "com.my", "co.in", "co.nz", "com.br", "co.za", "com.cn", "github.io"}
def domain(u):
    """등록된 주소 이름만: www.pokerstarslive.com → pokerstarslive.com"""
    p = host(u).split(".")
    if len(p) <= 2: return ".".join(p)
    return ".".join(p[-3:]) if ".".join(p[-2:]) in TWO else ".".join(p[-2:])
def norm(u):
    """같은 곳인지 견줄 때 쓰는 모양: 끝의 /, #뒤, 흔한 추적 꼬리표를 뺀다"""
    s = urlsplit(u); q = "&".join(x for x in s.query.split("&") if x and not re.match(r"(utm_[a-z]+|fbclid|gclid|ref|amp)(=|$)", x))
    return urlunsplit((s.scheme.lower(), (s.netloc or "").lower(), s.path.rstrip("/") or "/", q, ""))

def kind(u, ser=None):
    """대회 한 곳만 다루는 페이지(event)인지, 일정 모음(schedule)인지, 첫 화면(home)인지"""
    p = urlsplit(u); ser = ser or {}; path = re.sub(r"^/(?:[a-z]{2}(?:-[A-Za-z]{2})?)(?=/|$)", "", p.path).strip("/")
    if u == ser.get("official") or ((len(path) < 3 or re.fullmatch(r"(?:home|main|index(?:\.\w+)?|default\.\w+)", path, re.I)) and not p.query): return "home"
    if u == ser.get("schedule") or re.search(r"(?:^|/)(schedule|events?|tours?|series|calendar|tournaments|editions|festivals?|circuit|notice|news)$", path, re.I) and not p.query and not re.search(r"\d{2,}|-[^/]*-", path.rpartition("/")[0]): return "schedule"
    return "event"

# ---------------- 로봇 규칙 ----------------
_rob, _rl = {}, threading.Lock()
def allowed(u):
    """robots.txt 가 막은 곳은 열지 않는다. robots.txt 를 읽을 수 없게 서버가 고장이면 오늘은 건너뛴다(None)"""
    import requests
    b = "{0.scheme}://{0.netloc}".format(urlsplit(u))
    with _rl: hit = _rob.get(b)
    if hit is None:
        rp = robotparser.RobotFileParser(); ok = True
        try:
            r = requests.get(b + "/robots.txt", headers=HEAD, timeout=15)
            if r.status_code >= 500: ok = False
            elif r.status_code == 200 and "<html" not in r.text[:300].lower(): rp.parse(r.text.splitlines())
            else: rp.parse([])
        except Exception: rp.parse([])            # 연결이 안 되면 본 페이지에서 다시 판정된다
        hit = (rp, ok)
        with _rl: _rob[b] = hit
    if not hit[1]: return None
    return hit[0].can_fetch(BOT, u)

# ---------------- 사이트 열기 ----------------
_last, _ll = {}, threading.Lock()
def _polite(u, gap=2.0):
    """같은 사이트에는 2초에 한 번만"""
    h = host(u)
    while True:
        with _ll:
            t = time.time(); w = _last.get(h, 0) + gap - t
            if w <= 0: _last[h] = t; return
        time.sleep(min(w, gap))

CHALLENGE = re.compile(r"just a moment\.\.\.|attention required!|checking your browser|verify(ing)? you are (a )?human|enable javascript and cookies to continue|access denied|request unsuccessful\. incapsula|pardon our interruption|ddos protection by", re.I)

def fetch(u, tries=3, timeout=25):
    """글로 읽기. {st, final, ct, body, err, hops}"""
    import requests
    out = {}
    for i in range(tries):
        _polite(u)
        try:
            r = requests.get(u, headers=HEAD, timeout=timeout)
            enc = r.encoding
            if not enc or enc.lower() == "iso-8859-1": r.encoding = r.apparent_encoding or "utf-8"
            out = {"st": r.status_code, "final": r.url, "ct": (r.headers.get("content-type") or "").split(";")[0].lower(), "hops": len(r.history), "body": r.text[:3_000_000] if not (r.headers.get("content-type") or "").startswith(("image/", "video/", "application/pdf")) else "", "cf": r.headers.get("cf-mitigated", "")}
            if r.status_code not in (429, 500, 502, 503, 504): return out
        except requests.exceptions.SSLError as e: out = {"err": "인증서 " + type(e).__name__}
        except requests.exceptions.ConnectionError as e:
            s = str(e); out = {"err": "주소 없음" if re.search(r"Name or service not known|NameResolution|getaddrinfo|nodename", s) else "연결 안 됨"}
        except requests.exceptions.Timeout: out = {"err": "응답 없음"}
        except Exception as e: out = {"err": type(e).__name__}
        if i < tries - 1: time.sleep(3 * (i + 1))
    return out

class Browser:
    """화면을 그려야 내용이 나오는 사이트용 크롬. 그림과 글꼴은 받지 않는다. 사람 확인(캡차)이 나오면 거기서 멈춘다"""
    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        try: self.b = self.pw.chromium.launch(channel="chrome", headless=True)
        except Exception: self.b = self.pw.chromium.launch(headless=True)
        self.c = self.b.new_context(user_agent=UA, locale="ko-KR", timezone_id="Asia/Seoul", viewport={"width": 1280, "height": 1800})
        self.c.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_())
        return self
    def __exit__(self, *a):
        try: self.b.close()
        finally: self.pw.stop()
    def get(self, u, wait=7000, scroll=2):
        _polite(u); p = self.c.new_page(); out = {}
        try:
            r = p.goto(u, wait_until="domcontentloaded", timeout=35000)
            try: p.wait_for_load_state("networkidle", timeout=wait)
            except Exception: pass
            for _ in range(scroll): p.evaluate("window.scrollTo(0, document.body ? document.body.scrollHeight : 0)"); p.wait_for_timeout(700)
            out = {"st": r.status if r else None, "final": p.url, "ct": "text/html", "body": safe(p.content())[:4_000_000], "js": True}
        except Exception as e:
            s = str(e); out = {"err": "주소 없음" if "ERR_NAME_NOT_RESOLVED" in s else "인증서" if "ERR_CERT" in s else "응답 없음" if "Timeout" in s else "연결 안 됨" if "ERR_" in s else type(e).__name__, "js": True}
        finally: p.close()
        return out

def soup(html):
    from bs4 import BeautifulSoup
    return BeautifulSoup(safe(html) if isinstance(html, str) else html, "lxml")

def page_text(html):
    s = soup(html); title = clean(s.title.get_text(), 200) if s.title else ""
    for t in s(["script", "style", "noscript", "svg", "template"]): t.decompose()
    return title, re.sub(r"\s+", " ", s.get_text(" ")).strip()

def is_challenge(o, title="", text=""):
    if o.get("cf"): return True
    return bool(CHALLENGE.search(title or "")) or (o.get("st") in (401, 403, 429, 503) and len(text) < 1500) or (len(text) < 700 and bool(CHALLENGE.search(text or "")))

# ---------------- 지역 이름표 ----------------
# (나라 한글, 지역, 찾을 말). 지역: KR 한국 / AS 아시아·태평양 / WW 그 밖
PLACES = [
 ("한국", "KR", r"south korea|\bkorea\b|한국|대한민국|\bseoul\b|서울|\bjeju\b|제주|\bincheon\b|인천|\bbusan\b|부산|대구|대전|광주|울산|강원|정선|경기|수원|성남|고양|일산|\bshinhwa\b|신화월드|paradise city|파라다이스시티|les a casino|landing casino|\binspire\b|인스파이어|韓国|韩国|韓國"),
 ("대만", "AS", r"\btaiwan\b|\btaipei\b|대만|타이베이|타이페이|台湾|台灣|台北|kaohsiung|taichung|가오슝"),
 ("일본", "AS", r"\bjapan\b|\btokyo\b|\bosaka\b|\bsapporo\b|\bnagoya\b|\bfukuoka\b|\bkyoto\b|\byokohama\b|\bokinawa\b|일본|도쿄|오사카|삿포로|나고야|후쿠오카|日本|東京|大阪|札幌|名古屋|福岡"),
 ("마카오", "AS", r"\bmacau\b|\bmacao\b|마카오|澳門|澳门|cotai"),
 ("홍콩", "AS", r"hong kong|홍콩|香港"),
 ("필리핀", "AS", r"\bphilippines\b|\bmanila\b|\bpasig\b|\bparanaque\b|parañaque|\bcebu\b|\bclark\b|\bokada\b|필리핀|마닐라|세부|클락|フィリピン"),
 ("베트남", "AS", r"\bvietnam\b|\bviet nam\b|\bhanoi\b|ha noi|ho chi minh|\bsaigon\b|da nang|danang|phu quoc|nha trang|ha long|vung tau|베트남|하노이|호치민|호찌민|다낭|푸꾸옥|나트랑|ベトナム"),
 ("캄보디아", "AS", r"\bcambodia\b|phnom penh|siem reap|sihanouk|nagaworld|캄보디아|프놈펜"),
 ("말레이시아", "AS", r"\bmalaysia\b|\bgenting\b|kuala lumpur|말레이시아|겐팅|쿠알라룸푸르"),
 ("싱가포르", "AS", r"\bsingapore\b|싱가포르|싱가폴"),
 ("태국", "AS", r"\bthailand\b|\bbangkok\b|\bphuket\b|\bpattaya\b|태국|방콕|푸켓|파타야"),
 ("스리랑카", "AS", r"sri lanka|\bcolombo\b|스리랑카|콜롬보"),
 ("인도", "AS", r"\bindia\b|\bgoa\b|new delhi|\bmumbai\b|인도(?!네시아)|고아"),
 ("인도네시아", "AS", r"\bindonesia\b|\bbali\b|인도네시아|발리"),
 ("네팔", "AS", r"\bnepal\b|kathmandu|네팔|카트만두"),
 ("몽골", "AS", r"\bmongolia\b|ulaanbaatar|몽골|울란바토르"),
 ("중국", "AS", r"\bchina\b|\bbeijing\b|\bshanghai\b|\bsanya\b|\bhainan\b|중국|베이징|상하이|하이난"),
 ("라오스", "AS", r"\blaos\b|vientiane|라오스|비엔티안"),
 ("호주", "AS", r"\baustralia\b|\bsydney\b|\bmelbourne\b|\bbrisbane\b|gold coast|\bperth\b|\badelaide\b|호주|시드니|멜버른|멜번|브리즈번"),
 ("뉴질랜드", "AS", r"new zealand|\bauckland\b|christchurch|뉴질랜드|오클랜드"),
 ("괌", "AS", r"\bguam\b|괌"), ("사이판", "AS", r"\bsaipan\b|사이판"),
 ("미국", "WW", r"\busa\b|united states|las vegas|\bnevada\b|\bflorida\b|\bcalifornia\b|atlantic city|new jersey|\btexas\b|\bcolorado\b|\bmississippi\b|\btunica\b|\boklahoma\b|\bchicago\b|\bindiana\b|\biowa\b|\bmaryland\b|\bpennsylvania\b|\bphiladelphia\b|\bvirginia\b|north carolina|\bcherokee\b|new orleans|\blouisiana\b|\bconnecticut\b|\bminnesota\b|\bwisconsin\b|\bmilwaukee\b|\barizona\b|\bmichigan\b|\bohio\b|\bmissouri\b|st\. louis|\bbaltimore\b|\bbiloxi\b|\blos angeles\b|\bhammond\b|\bhollywood, fl\b|pompano|\btampa\b|jacksonville|미국|라스베이거스|플로리다|캘리포니아|ラスベガス"),
 ("바하마", "WW", r"\bbahamas\b|\bnassau\b|바하마|나소"), ("캐나다", "WW", r"\bcanada\b|\bmontreal\b|\btoronto\b|\bcalgary\b|\bniagara\b|\bquebec\b|\bvancouver\b|\bplayground\b|캐나다|몬트리올|토론토|캘거리"),
 ("멕시코", "WW", r"\bmexico\b|\bcancun\b|monterrey|멕시코"), ("도미니카공화국", "WW", r"dominican|punta cana|도미니카|푼타카나"), ("브라질", "WW", r"\bbrazil\b|\bbrasil\b|sao paulo|são paulo|rio de janeiro|iguazu|브라질|상파울루"),
 ("아르헨티나", "WW", r"\bargentina\b|buenos aires|rosario|아르헨티나"), ("칠레", "WW", r"\bchile\b|\bsantiago\b|칠레"), ("우루과이", "WW", r"\buruguay\b|punta del este|우루과이"), ("파나마", "WW", r"\bpanama\b|파나마"), ("페루", "WW", r"\bperu\b|\blima\b|페루"), ("코스타리카", "WW", r"costa rica|코스타리카"), ("콜롬비아", "WW", r"\bcolombia\b|\bbogota\b|medellin|콜롬비아"), ("아루바", "WW", r"\baruba\b|아루바"),
 ("영국", "WW", r"united kingdom|\bengland\b|\blondon\b|\bmanchester\b|\bnottingham\b|\bbirmingham\b|\bbrighton\b|\bleeds\b|\bluton\b|\bscotland\b|\bglasgow\b|\bedinburgh\b|\bwales\b|\bblackpool\b|영국|런던|노팅엄"),
 ("아일랜드", "WW", r"\bireland\b|\bdublin\b|\bcork\b|\bgalway\b|\bkillarney\b|아일랜드|더블린"), ("프랑스", "WW", r"\bfrance\b|\bparis\b|\blyon\b|\bdeauville\b|\bcannes\b|\bbordeaux\b|\bgujan\b|\baix-en-provence\b|프랑스|파리"), ("모나코", "WW", r"\bmonaco\b|monte[- ]?carlo|모나코|몬테카를로"),
 ("스페인", "WW", r"\bspain\b|\bbarcelona\b|\bmadrid\b|m[aá]laga|\bmarbella\b|\bvalencia\b|\bseville\b|스페인|바르셀로나|마드리드"), ("포르투갈", "WW", r"\bportugal\b|\blisbon\b|\bvilamoura\b|\bestoril\b|포르투갈"), ("안도라", "WW", r"\bandorra\b|안도라"), ("이탈리아", "WW", r"\bitaly\b|\bcampione\b|san ?remo|\bvenice\b|saint[- ]vincent|이탈리아|캄피오네|산레모"), ("몰타", "WW", r"\bmalta\b|\bst\.? julian|몰타"),
 ("독일", "WW", r"\bgermany\b|\bberlin\b|\bhamburg\b|\baachen\b|\bbaden\b|독일"), ("오스트리아", "WW", r"\baustria\b|\bvienna\b|\bwien\b|\bsalzburg\b|\binnsbruck\b|\bseefeld\b|\bvelden\b|\bbregenz\b|오스트리아|빈\b"), ("스위스", "WW", r"\bswitzerland\b|\bzurich\b|\bgeneva\b|\bbern\b|\bmontreux\b|스위스"), ("리히텐슈타인", "WW", r"\bliechtenstein\b|리히텐슈타인"),
 ("체코", "WW", r"\bczech\b|\bczechia\b|\bprague\b|\brozvadov\b|king'?s resort|\bbrno\b|체코|프라하|로즈바도프"), ("슬로바키아", "WW", r"\bslovakia\b|\bbratislava\b|슬로바키아|브라티슬라바"), ("슬로베니아", "WW", r"\bslovenia\b|nova gorica|슬로베니아"), ("헝가리", "WW", r"\bhungary\b|\bbudapest\b|헝가리|부다페스트"), ("폴란드", "WW", r"\bpoland\b|\bwarsaw\b|폴란드"), ("크로아티아", "WW", r"\bcroatia\b|\bzagreb\b|크로아티아"),
 ("벨기에", "WW", r"\bbelgium\b|\bnamur\b|\bbrussels\b|\bblankenberge\b|벨기에|나뮈르|브뤼셀"), ("네덜란드", "WW", r"\bnetherlands\b|\bamsterdam\b|\brotterdam\b|네덜란드|암스테르담"), ("덴마크", "WW", r"\bdenmark\b|\bcopenhagen\b|덴마크"), ("노르웨이", "WW", r"\bnorway\b|\boslo\b|노르웨이"), ("스웨덴", "WW", r"\bsweden\b|\bstockholm\b|\bmalmo\b|스웨덴"), ("핀란드", "WW", r"\bfinland\b|\bhelsinki\b|\btampere\b|핀란드"), ("에스토니아", "WW", r"\bestonia\b|\btallinn\b|에스토니아|탈린"), ("라트비아", "WW", r"\blatvia\b|\briga\b|라트비아"), ("리투아니아", "WW", r"\blithuania\b|\bvilnius\b|리투아니아"),
 ("불가리아", "WW", r"\bbulgaria\b|\bsofia\b|\bvarna\b|sunny beach|불가리아"), ("루마니아", "WW", r"\bromania\b|\bbucharest\b|루마니아"), ("세르비아", "WW", r"\bserbia\b|\bbelgrade\b|세르비아"), ("몬테네그로", "WW", r"\bmontenegro\b|\bbudva\b|\btivat\b|몬테네그로|부드바"), ("북마케도니아", "WW", r"\bmacedonia\b|gevgelija|북마케도니아"), ("그리스", "WW", r"\bgreece\b|\bathens\b|\bthessaloniki\b|\bloutraki\b|그리스|아테네"), ("키프로스", "WW", r"\bcyprus\b|\bkyrenia\b|\blimassol\b|\bmerit\b|키프로스|사이프러스"), ("튀르키예", "WW", r"\bturkey\b|\bturkiye\b|\bistanbul\b|튀르키예|터키"), ("조지아", "WW", r"\bgeorgia\b(?!,)|\bbatumi\b|\btbilisi\b|조지아|바투미"), ("아르메니아", "WW", r"\barmenia\b|\byerevan\b|아르메니아"), ("카자흐스탄", "WW", r"\bkazakhstan\b|\balmaty\b|카자흐스탄"), ("우크라이나", "WW", r"\bukraine\b|\bkyiv\b|우크라이나"), ("벨라루스", "WW", r"\bbelarus\b|\bminsk\b|벨라루스"), ("러시아", "WW", r"\brussia\b|\bsochi\b|\bmoscow\b|러시아"),
 ("모로코", "WW", r"\bmorocco\b|marrakech|marrakesh|모로코|마라케시"), ("남아프리카공화국", "WW", r"south africa|johannesburg|cape town|남아프리카|남아공"), ("케냐", "WW", r"\bkenya\b|\bnairobi\b|케냐"), ("아랍에미리트", "WW", r"\buae\b|\bdubai\b|abu dhabi|아랍에미리트|두바이"), ("이스라엘", "WW", r"\bisrael\b|이스라엘"),
]
_PL = [(a, b, re.compile(c, re.I)) for a, b, c in PLACES]
def place(text):
    """글에서 나라와 지역을 찾는다. 가장 먼저 나오는 것을 고르되 한국을 우선한다"""
    best = None
    for name, reg, p in _PL:
        m = p.search(text or "")
        if m and (best is None or m.start() < best[2] or (reg == "KR" and best[1] != "KR")):
            if best and best[1] == "KR" and reg != "KR": continue
            best = (name, reg, m.start())
    return (best[0], best[1]) if best else ("", "")

def key_of(title, start):
    t = re.sub(r"[^0-9a-z가-힣ぁ-んァ-ン一-龥]+", "-", unicodedata.normalize("NFKC", title or "").lower()).strip("-")[:60].strip("-")
    return f"{start}-{t}" if t else f"{start}-{hashlib.md5((title or '').encode()).hexdigest()[:8]}"

def pool(fn, items, n=10):
    with cf.ThreadPoolExecutor(n) as ex: return list(ex.map(fn, items))
