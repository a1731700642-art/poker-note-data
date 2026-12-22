"""밖에서 찾은 대회가 이미 우리 일정에 있는 것인지 견준다"""
import datetime as dt
import re
import unicodedata

from common import kind, load, norm, place
from places import cities

GENERIC = set("""poker series tour festival championship championships open main event events tournament tournaments classic cup live the of at in and by for a an de la el casino resort hotel club room center centre card
january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec winter spring summer fall autumn season schedule upcoming international world national grand special holdem hold'em texas nlh
day days week weekend gtd guaranteed million millions edition vol part stop leg city new asia asian south north korea seoul jeju incheon taiwan taipei japan tokyo vietnam hanoi philippines manila
대회 홀덤 포커 시리즈 투어 토너먼트 페스티벌 챔피언십 메인 이벤트 일정 시즌 제 회 년 월 일 개최 총상금 서울 제주 인천 부산""".split())

def series(): return load("series.json", []) or []
_AL = None
def brand(name):
    """대회 이름에 들어 있는 시리즈. 가장 길게 맞는 것부터"""
    global _AL
    if _AL is None:
        _AL = []
        for s in series():
            for a in s.get("aliases", []) + [s["name"]]:
                w = a.lower(); _AL.append((len(w), re.compile((r"(?<![a-z0-9가-힣])" if re.match(r"[a-z0-9]", w) else "") + re.escape(w) + (r"(?![a-z0-9])" if re.search(r"[a-z0-9]$", w) else ""), re.I), s["id"], re.compile(s["unless"], re.I) if s.get("unless") else None))
        _AL.sort(key=lambda x: -x[0])
    t = unicodedata.normalize("NFKC", name or ""); out = []
    for _, p, i, no in _AL:                                    # unless: 이 말이 있으면 다른 시리즈다(예: Australian Poker Tour 는 APT 가 아니다)
        if i not in out and p.search(t) and not (no and no.search(t)): out.append(i)
    return out

def toks(name):
    t = unicodedata.normalize("NFKC", name or "").lower(); t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"); t = unicodedata.normalize("NFC", t)
    w = re.findall(r"[a-z0-9']+|[가-힣]+|[一-龥ぁ-んァ-ン]+", t)
    return {x for x in w if x not in GENERIC and not re.fullmatch(r"(19|20)\d\d|제\d+|\d", x) and len(x) > 1}

def d(s):
    try: return dt.date.fromisoformat(str(s))
    except ValueError: return None

def names(e): return " ".join(str(e.get(k) or "") for k in ("name", "en", "title", "mainName", "aliases"))

COMMON = set("circuit prime super champs samurai main mini stop leg side satellite special 서킷 프라임 슈퍼 메인 투어 스페셜".split())      # 같은 시리즈 안에서 되풀이되는 말이라 어느 대회인지 가려 주지 못한다
_BW = None
def brand_words(ids):
    """시리즈 이름에 쓰인 낱말. 이것을 뺀 나머지로 어느 회차, 어느 도시의 대회인지 가린다"""
    global _BW
    if _BW is None: _BW = {s["id"]: set().union(*(words(x) for x in [s["name"], s.get("label") or "", *s.get("abbr", [])])) for s in series()}
    return set().union(*(_BW.get(i, set()) for i in ids)) if ids else set()

def words(name):
    """이름의 낱말. toks 와 달리 철 이름(spring, winter ...)과 회차(27, VII)를 남긴다"""
    t = unicodedata.normalize("NFKC", name or "").lower(); w = re.findall(r"[a-z0-9']+|[가-힣]+|[一-龥ぁ-んァ-ン]+", "".join(c for c in unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"))))
    return {x for x in w if (x not in GENERIC or x in SEASON) and x not in COMMON and not re.fullmatch(r"(19|20)\d\d|\d", x) and (len(x) > 1 or x in "vx")}
SEASON = set("spring summer fall autumn winter classic grand 스프링 서머 오텀 윈터 클래식".split())

_LISTS = None      # 시리즈 표에 적힌 일정 모음 페이지와 첫 화면. 여러 대회가 같이 쓰므로 증거로 치지 않는다
def pages(e):
    """그 대회만 다루는 페이지의 주소들. 같은 주소면 같은 대회이고, 같은 사이트의 나란한 다른 주소면 다른 대회다"""
    global _LISTS
    if _LISTS is None: _LISTS = {norm(s[k]) for s in series() for k in ("official", "schedule") if s.get(k)}
    out = set()
    for u in [e.get("url"), e.get("link"), e.get("source")] + [l.get("u") for l in (e.get("links") or []) if isinstance(l, dict)]:
        if isinstance(u, str) and u.startswith("http") and kind(u) == "event" and norm(u) not in _LISTS: out.add(norm(u).split("://", 1)[1].replace("www.", ""))
    return out

def prep(e):
    """비교에 쓰는 값만 뽑아 둔다"""
    nm = names(e); ct = str(e.get("city") or ""); c = e.get("country") or place(nm + " " + ct)[0]; b = set(brand(nm)) | ({e["series"]} if isinstance(e.get("series"), str) and e["series"] else set())
    return {"id": e.get("id"), "t": toks(nm), "b": b, "s": d(e.get("start")), "e": d(e.get("end")), "c": c, "city": toks(ct), "nm": nm, "x": words(nm) - brand_words(b), "ci": cities(nm, ct), "u": pages(e)}

def beside(A, K):
    """같은 사이트의 같은 칸에 나란히 있는 서로 다른 주소인가: /tournaments/wsop-circuit-lyon 과 /tournaments/wsop-circuit-choctaw-durant"""
    up = lambda u: u.split("?")[0].rstrip("/").rpartition("/")[0]
    return any(up(x) == up(y) and "/" in up(x) for x in A for y in K if x != y)

def alike(a, k):
    """같은 대회라는 증거: 같은 페이지, 같은 도시, 이름에 같은 말. 철 이름(winter ...)만 같은 것은 양쪽에 다른 말이 없을 때만 친다. 'Las Vegas (Winter)' 와 'Choctaw (Winter)' 는 다르다"""
    s = a["x"] & k["x"]; return bool(a["u"] & k["u"] or a["ci"] & k["ci"] or s - SEASON or (s and not (a["x"] - SEASON and k["x"] - SEASON)))

def apart(a, k):
    """같은 시리즈가 비슷한 때 열더라도 다른 대회라는 증거: 나라나 도시가 다르거나, 주최사 사이트에 페이지가 따로 있다"""
    if alike(a, k): return False
    return bool(a["ci"] and k["ci"]) or bool(a["c"] and k["c"] and a["c"] != k["c"]) or beside(a["u"], k["u"])

def clash(a, k):
    """어느 대회인지 가려 주는 말이 양쪽에 다 있는데 하나도 겹치지 않는다: 'WPT Seminole' 과 'WPT Cambodia'"""
    return bool(a["x"] and k["x"]) and not alike(a, k)

def grade(a, k):
    """a: 후보, k: 우리 일정 → (known 이미 있음 / moved 날짜가 달라진 듯 / '' 다른 대회, 확실한 정도 0~2)"""
    if a["c"] and k["c"] and a["c"] != k["c"] and not a["ci"] & k["ci"]: return "", 0
    tk, bk = a["t"] & k["t"], a["b"] & k["b"]; sure = 2 if alike(a, k) else 1
    if not k["s"]:                                             # 우리 쪽이 날짜 미정: 이름이 거의 같으면 날짜가 나온 것
        yr = re.findall(r"(?<!\d)20\d\d(?!\d)", k["nm"]); side = lambda p: bool(re.search(r"circuit|서킷|prime|프라임", p["nm"], re.I))      # 'WSOP 2027' 과 'WSOP Circuit 라스베이거스' 는 다른 대회다
        return ("moved", 2) if bk and sure == 2 and a["s"] and (not yr or str(a["s"].year) in yr) and side(a) == side(k) and abs((a["s"] - dt.date.today()).days) < 560 else ("", 0)
    if not a["s"]: return "", 0
    ds, de = abs((a["s"] - k["s"]).days), abs((a["e"] - k["e"]).days)
    inter = (min(a["e"], k["e"]) - max(a["s"], k["s"])).days + 1; short = min((a["e"] - a["s"]).days, (k["e"] - k["s"]).days) + 1
    if bk and (ds <= 4 or inter >= max(1, short * 0.5)): return ("", 0) if apart(a, k) else ("known", sure)
    if a["b"] and k["b"] and not bk and (len(tk) < 2 or len(tk) / len(a["t"] | k["t"]) < 0.5): return "", 0      # 서로 다른 시리즈: 'Triton ONE Jeju' 와 'R1 러너원(RUNNER ONE)' 처럼 낱말 하나가 우연히 같은 것
    if ds <= 2 and de <= 3 and (tk or (a["c"] and a["c"] == k["c"] and not a["b"] and not k["b"] and a["city"] & k["city"])): return "known", sure
    if tk and inter >= max(1, short * 0.5) and a["c"] == k["c"] and (len(tk) >= 2 or ds <= 4): return "known", sure
    la, lk = (a["e"] - a["s"]).days, (k["e"] - k["s"]).days
    if abs(la - lk) > max(3, max(la, lk) * 0.5): return "", 0           # 날짜가 옮겨져도 길이는 비슷하다. 하루짜리 경기는 옮겨진 대회가 아니다
    if a["u"] & k["u"] and ds <= 120 and bk: return "moved", 2          # 같은 페이지인데 날짜가 달라졌다
    if bk and a["ci"] & k["ci"] and ds <= 75 and a["s"].year == k["s"].year and not a["x"] - k["x"]: return "moved", 2                   # 같은 시리즈, 같은 도시. 이름에 다른 말이 없다
    if (bk or not a["b"]) and tk and a["t"] and k["t"] and not apart(a, k):
        j = len(tk) / len(a["t"] | k["t"])
        if j >= 0.6 and ds <= 75 and a["s"].year == k["s"].year and a["c"] and a["c"] == k["c"]: return "moved", sure
    return "", 0

def compare(a, k): return grade(a, k)[0]

def best(ps, k):
    """한 대회로 묶인 여러 줄(ps)을 k 와 견준다. 한 줄이라도 다른 대회라는 증거가 있으면 어렴풋한 일치는 버린다"""
    top = max((grade(p, k) for p in ps), key=lambda g: (g[1], g[0] == "known"), default=("", 0))
    return ("", 0) if top[1] < 2 and any(apart(p, k) for p in ps) else top

def verdict(c, D):
    """후보에 대해 적어 둔 결정. 자료처마다 이름이 조금씩 달라 key 가 바뀌어도 같은 대회면 찾아낸다"""
    if c["key"] in D: return D[c["key"]]
    T = lambda x: toks(x) | cities(x); t, s = T(c["title"]), d(c["start"])
    for x in D.values():
        s2 = d(x.get("start"))
        if not t or not s or not s2 or abs((s - s2).days) > 2: continue
        t2 = T(x.get("title", ""))
        if t2 and len(t & t2) / len(t | t2) >= 0.6: return x
    return None

def closed(c, D, day):
    """더 볼 필요가 없는 후보인가(나중에 보기로 한 것은 그날이 되면 다시 나온다)"""
    x = verdict(c, D); return bool(x) and not (x.get("do") == "later" and x.get("until", "") <= day)
