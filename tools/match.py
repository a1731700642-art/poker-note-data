"""밖에서 찾은 대회가 이미 우리 일정에 있는 것인지 견준다"""
import datetime as dt
import re
import unicodedata

from common import load, place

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

def prep(e):
    """비교에 쓰는 값만 뽑아 둔다"""
    nm = names(e); c = e.get("country") or place(nm + " " + str(e.get("city") or ""))[0]
    return {"id": e.get("id"), "t": toks(nm), "b": set(brand(nm)), "s": d(e.get("start")), "e": d(e.get("end")), "c": c, "city": toks(str(e.get("city") or "")), "nm": nm}

def compare(a, k):
    """a: 후보, k: 우리 일정. known 이미 있음 / moved 날짜가 달라진 듯 / '' 다른 대회"""
    if a["c"] and k["c"] and a["c"] != k["c"]: return ""
    tk, bk = a["t"] & k["t"], a["b"] & k["b"]
    if not k["s"]:                                             # 우리 쪽이 날짜 미정: 이름이 거의 같으면 날짜가 나온 것
        return "moved" if bk and len(tk) >= 1 and a["s"] and abs((a["s"] - dt.date.today()).days) < 400 else ""
    if not a["s"]: return ""
    ds, de = abs((a["s"] - k["s"]).days), abs((a["e"] - k["e"]).days)
    inter = (min(a["e"], k["e"]) - max(a["s"], k["s"])).days + 1; short = min((a["e"] - a["s"]).days, (k["e"] - k["s"]).days) + 1
    if bk and (ds <= 4 or inter >= max(1, short * 0.5)): return "known"
    if ds <= 2 and de <= 3 and (tk or (a["c"] and a["c"] == k["c"] and not a["b"] and not k["b"] and a["city"] & k["city"])): return "known"
    if tk and inter >= max(1, short * 0.5) and a["c"] == k["c"] and (len(tk) >= 2 or ds <= 4): return "known"
    if (bk or not a["b"]) and tk and a["t"] and k["t"]:
        j = len(tk) / len(a["t"] | k["t"])
        if j >= 0.6 and ds <= 75 and a["s"].year == k["s"].year and a["c"] and a["c"] == k["c"]: return "moved"
    return ""

def verdict(c, D):
    """후보에 대해 적어 둔 결정. 자료처마다 이름이 조금씩 달라 key 가 바뀌어도 같은 대회면 찾아낸다"""
    if c["key"] in D: return D[c["key"]]
    t, s = toks(c["title"]), d(c["start"])
    for x in D.values():
        s2 = d(x.get("start"))
        if not t or not s or not s2 or abs((s - s2).days) > 2: continue
        t2 = toks(x.get("title", ""))
        if t2 and len(t & t2) / len(t | t2) >= 0.6: return x
    return None

def closed(c, D, day):
    """더 볼 필요가 없는 후보인가(나중에 보기로 한 것은 그날이 되면 다시 나온다)"""
    x = verdict(c, D); return bool(x) and not (x.get("do") == "later" and x.get("until", "") <= day)
