#!/usr/bin/env python3
"""참가비와 보장 상금 읽기: Card Player 의 대회 일정표(대회마다 한 페이지)를 열어, 보장 상금이 가장 큰 이벤트 하나의 참가비, 보장 상금, 시작일만 state/detail.json 에 적는다.
쓰는 곳은 셋이다. 1) 나라 밖 대회의 규모를 보고 큰 대회만 후보로 올린다  2) 참가비와 상금이 비어 있는 우리 대회를 채운다(어디서 옮겼는지 적는다)  3) 후보를 확인할 때 참고한다
한 번 본 페이지는 이레 뒤에 다시 보고, 하루에 60쪽을 넘지 않는다. 일정표 전체를 옮기지 않는다."""
import datetime as dt
import re
import sys

import common as C
import match as M

SITE = re.compile(r"^https://www\.cardplayer\.com/poker-tournaments/\d+-[a-z0-9-]+$")
SIGN = {"$": "USD", "US$": "USD", "USD$": "USD", "C$": "CAD", "CA$": "CAD", "A$": "AUD", "AU$": "AUD", "HK$": "HKD", "NT$": "TWD", "NTD": "TWD", "NZ$": "NZD", "S$": "SGD", "R$": "BRL", "€": "EUR", "£": "GBP", "₩": "KRW", "¥": "JPY", "₱": "PHP", "₫": "VND", "₹": "INR", "RMB": "CNY", "RM": "MYR", "DH": "MAD"}
CODE = "USD EUR GBP KRW JPY TWD HKD CAD AUD NZD SGD PHP VND INR LKR MYR THB CZK MAD MOP CNY BRL MXN GEL TRY PLN SEK DKK NOK CHF ZAR".split()
SYM = "(?:" + "|".join(sorted((re.escape(x) for x in [*SIGN, *CODE]), key=len, reverse=True)) + ")"
NUM = r"\d[\d,]*(?:\.\d+)?"
ROW = re.compile(rf"(?<![\w$€£])(?P<c>{SYM})\s?\$?(?P<b>{NUM})(?:/{SYM}?\s?{NUM})*\s+(?P<name>[A-Z0-9][^$€£₩¥₱]{{2,90}}?)[\s-]*(?:(?P<gc>{SYM})\s?\$?(?P<g>{NUM})\s*(?P<gu>K|M|Million|Billion)?\s*GTD)?\s*\*?\s*(?P<m>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?P<d>\d{{1,2}})\s+(?P<n>\d{{1,2}})\s+\$(?P<usd>\d[\d,]*)")
UNIT = {None: 1, "K": 1e3, "M": 1e6, "Million": 1e6, "Billion": 1e9}
BIG = 1_000_000                                                      # 아시아 밖의 대회는 보장 상금이 미화 100만 달러 이상인 이벤트가 있는 것만 후보로 올린다. 작은 지역 대회까지 실으면 정작 볼 대회가 묻힌다
def f(s): x = float(s.replace(",", "")); return int(x) if x == int(x) else x

def rows(text, start, end):
    """일정표의 이벤트들: 참가비(원래 통화), 보장 상금, 미화로 바꾼 보장 상금, 시작일"""
    out = []
    for m in ROW.finditer(text):
        b, usd = f(m["b"]), f(m["usd"]); mon = "JanFebMarAprMayJunJulAugSepOctNovDec".index(m["m"]) // 3 + 1; cur = SIGN.get(m["c"], m["c"])
        try: d = next(x for x in (dt.date(y, mon, int(m["d"])) for y in {start.year, end.year}) if start - dt.timedelta(days=1) <= x <= end)
        except (StopIteration, ValueError): continue
        if not b or not usd: continue
        g = int(f(m["g"]) * UNIT[m["gu"]]) if m["g"] else 0; same = not m["gc"] or SIGN.get(m["gc"], m["gc"]) == cur
        out.append({"name": m["name"].strip(" -"), "cur": cur, "buy": b, "gtd": g if same else 0, "usd": round(g * usd / b) if same else 0, "day": str(d), "days": int(m["n"])})
    return out

PLACE = re.compile(r"'\d\d\s*[-–]\s*[A-Z][a-z]{2}\.? \d{1,2}, '\d\d\s+([A-Z][^()]{2,70}?)\s*\(([^()]{2,50})\)\s*(?:Complete Schedule|Help Card Player)")
def place(text):
    """기간 바로 뒤에 적힌 (장소, 도시): Wynn Las Vegas (Las Vegas, NV)"""
    m = PLACE.search(text); return (C.clean(m[1], 70).replace(" - ", " & "), C.clean(m[2], 50)) if m else ("", "")

def won(n, cur):
    """$150만, €3,500, KRW 22억, TWD 3,000만"""
    u = {"USD": "$", "EUR": "€", "GBP": "£"}.get(cur, cur + " "); n = int(round(n)); a, r = divmod(n, 100_000_000)
    if a: return u + f"{a:,}억" + (f" {r // 10_000:,}만" if r >= 10_000 else "")
    return u + (f"{n // 10_000:,}만" if n >= 10_000 and n % 10_000 == 0 else f"{n / 10_000:,.1f}만" if n >= 100_000 and n % 1_000 == 0 else f"{n:,}")

def sure(q, p):
    """같은 대회가 확실한가: 이름이나 도시까지 맞거나, 같은 시리즈가 같은 나라에서 같은 날 시작해 같은 날 끝나고 이름이 어긋나지 않는다"""
    v, n = M.grade(q, p); return v == "known" and (n == 2 or (abs((q["s"] - p["s"]).days) <= 1 and abs((q["e"] - p["e"]).days) <= 1 and bool(q["b"] & p["b"]) and not M.clash(q, p)))

def fill(evs, D=None):
    """참가비와 상금이 모두 비어 있는 우리 대회에 보장 상금이 가장 큰 이벤트를 적어 준다. 이름이나 도시까지 확실히 맞는 것만"""
    D = D if D is not None else C.load("state/detail.json", {}) or {}; L = [(M.prep({"title": d["title"], "start": d["start"], "end": d["end"], "country": d.get("country", ""), "series": d.get("series") or None}), d) for d in D.values() if d.get("top") and d.get("title")]; out = []
    for e in evs:
        if e.get("start") and not (e.get("buyin") or e.get("prize") or e.get("mainBuyin")) and not str(e.get("name", "")).startswith("[취소]"):
            p = M.prep(e); hit = next((d for q, d in L if sure(q, p) and e["start"] <= d["top"]["day"] <= e["end"]), None)
            if hit:
                t = hit["top"]; n = str(e.get("note") or "").replace("참가비와 상금은 아직 확인하지 못했습니다.", "").strip(); day = f"{int(t['day'][5:7])}/{int(t['day'][8:])}"
                e = {**e, "buyin": f"보장 상금이 가장 큰 이벤트 {won(t['buy'], t['cur'])} · {day} 시작", "prize": f"가장 큰 이벤트 {won(t['gtd'], t['cur'])} 개런티", "prizeType": "gtd", "mainName": "가장 큰 이벤트", "mainBuyin": t["buy"], "mainGtd": t["gtd"], "cur": t["cur"],
                     "note": (n + " " if n else "") + f"참가비와 보장 상금은 Card Player 일정표에서 옮겼습니다({hit['at'][5:7]}.{hit['at'][8:]} 확인).", "auto": e.get("auto") or "info"}
        out.append(e)
    return out

def main():
    today = C.today(); td = str(today); D = C.load("state/detail.json", {}) or {}; again = str(today - dt.timedelta(days=7)); cap = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    it = {}                                                              # 주소 → 달력에 적힌 이름과 기간
    for i, t, a, b, co, u in C.load("state/items.json", []) or []:
        if SITE.match(u or "") and b >= td: it.setdefault(u, {"title": t, "start": a, "end": b, "country": co, "series": next(iter(M.brand(t)), "")})
    todo = sorted((u for u in it if D.get(u, {}).get("at", "") <= again), key=lambda u: (D.get(u, {}).get("at", ""), it[u]["start"]))[:cap]; n = 0
    for u in todo:
        if not C.allowed(u): print("사이트가 로봇의 읽기를 막아 둠"); break
        o = C.fetch(u, tries=2)
        if o.get("err") or (o.get("st") or 0) >= 400 or not o.get("body"): continue
        title, text = C.page_text(o["body"])
        if C.is_challenge(o, title, text): print("사람 확인 화면이 나와 멈춤"); break
        L = rows(text, M.d(it[u]["start"]), M.d(it[u]["end"])); g = [r for r in L if r["usd"]]; n += 1; v, ct = place(text); D[u] = {**it[u], "at": td, "venue": v, "at_city": ct, "n": len(L), "top": max(g, key=lambda r: (r["usd"], r["buy"])) if g else None}
    D = {u: {**d, **it.get(u, {})} for u, d in D.items() if u in it or d.get("end", "") >= td}; C.save("state/detail.json", D)
    R = C.load("reports/candidates.json", {}) or {}; up = []
    for c in R.get("new", []) + R.get("local", []):
        d = next((D[u] for u in [b["u"] for b in c.get("by", [])] + c["links"] if u in D), {})
        if d.get("top"): c["top"] = d["top"]
        if d.get("venue"): c["at"] = d["venue"] + " · " + d.get("at_city", "")
    for c in list(R.get("local", [])):                                   # 큰 대회는 후보로 올린다
        if (c.get("top") or {}).get("usd", 0) >= BIG and c["days"] >= 4: c["tier"] = 2; R["local"].remove(c); R["new"].append(c); up.append(c["title"])
    if R: C.save("reports/candidates.json", R)
    print(f"일정표 {n}쪽을 새로 읽음(모두 {len(D)}쪽) · 규모가 커서 후보로 올린 대회 {len(up)}: {', '.join(up)[:600]}")

if __name__ == "__main__": main()
