#!/usr/bin/env python3
"""연결 검수: 앱에 실릴 모든 주소를 실제로 열어 보고, 열리는지 + 그 대회 이야기가 맞는지 확인한다.
state/links.json 에 주소마다 결과를 쌓고, 문제만 reports/links.json 에 적는다.
쓰기: python3 tools/links.py          모든 주소
      python3 tools/links.py --new    처음 보는 주소와 20시간 넘게 안 본 주소만"""
import datetime as dt
import re
import sys
from urllib.parse import urlsplit

import common as C
import match as M
from auto import merged
from common import kind
from dates import find_days, find_ranges

GONE = re.compile(r"\b404\b|not found|page (?:does ?n[o']t|cannot be|can'?t be|no longer) (?:exist|found|available)|can(?:'t|not) find (?:the|this|that) page|페이지를 찾을 수 없|존재하지 않는|삭제(?:된|되었)|없는 (?:페이지|게시)|요청하신 페이지|잘못된 (?:접근|주소)|ページが見つかりません|页面不存在|找不到(?:頁面|页面)", re.I)
PARK = re.compile(r"domain (?:is |may be )?for sale|buy this domain|this domain (?:has expired|is parked)|parked (?:free|domain)|도메인 ?(?:판매|만료)|hugedomains|sedoparking|godaddy.*parked", re.I)
STORE = {"play.google.com", "apps.apple.com"}
OURS = ("https://a1731700642-art.github.io/poker-note-data/privacy.html", "https://a1731700642-art.github.io/poker-note-data/terms.html")   # 앱이 여는 우리 약관 페이지도 함께 살핀다

def uses(data):
    """주소 → 그 주소를 쓰는 대회들"""
    out = {}
    for e in data["events"]:
        for u in [e.get("url"), e.get("source")] + [l.get("u") for l in (e.get("links") or []) if isinstance(l, dict)]:
            if isinstance(u, str) and u.startswith("http"): out.setdefault(u, []).append(e)
    for s in M.series():
        for k in ("official", "schedule"):
            if s.get(k): out.setdefault(s[k], [])
    for u in OURS: out.setdefault(u, [])
    return out

def same_page(u, f):
    """옮겨졌어도 사실상 같은 곳: 앱 스토어의 같은 앱, 언어 표시만 붙음(/en-US/...), 뒤에 하위 화면만 붙음(/events)"""
    a, b = urlsplit(u), urlsplit(f); pa, pb = a.path.rstrip("/"), b.path.rstrip("/")
    if C.domain(u) != C.domain(f): return False
    if (a.hostname or "") in STORE: ia, ib = re.search(r"id\d{6,}|id=[\w.]+", u), re.search(r"id\d{6,}|id=[\w.]+", f); return bool(ia and ib and ia[0] == ib[0])
    if not pa: return len(pb.strip("/").split("/")) <= 2                  # 첫 화면이 언어별 첫 화면으로 넘어감
    return len(pa) > 1 and (pb.endswith(pa) or pb.startswith(pa + "/")) and (not a.query or a.query == b.query)

def single(u):
    """대회 한 곳만 다루는 페이지인가. 시리즈 표에 일정 모음으로 적어 둔 주소는 아니다"""
    return kind(u) == "event" and C.norm(u) not in {C.norm(s[k]) for s in M.series() for k in ("official", "schedule") if s.get(k)}

def judge(u, o):
    """연 결과를 말로: ok 잘 열림 / moved 다른 주소로 옮겨짐 / blocked 로봇을 막아 확인 못 함 / gone 없어짐 / down 지금 안 열림"""
    if o.get("err"): return ("gone" if o["err"] == "주소 없음" else "down"), o["err"], "", ""
    title, text = C.page_text(o.get("body") or "") if o.get("body") else ("", ""); st, fin = o.get("st") or 0, o.get("final") or u
    if C.is_challenge(o, title, text): return "blocked", f"사이트가 로봇을 막음({st})", title, text
    if st in (404, 410): return "gone", f"페이지 없음({st})", title, text
    if st >= 400: return "down", f"응답 {st}", title, text
    if PARK.search((title + " " + text[:1500])): return "gone", "주인이 바뀌었거나 비어 있는 주소", title, text
    if GONE.search(title) or (len(text) < 1800 and GONE.search(text[:900])): return "gone", "열리지만 '없는 페이지'라고 나옴", title, text
    a, b = urlsplit(u), urlsplit(fin)
    if len(a.path.strip("/")) > 1 and a.path.strip("/") != b.path.strip("/") and b.path.strip("/") in ("", "en", "ko", "kr", "home", "index.html") and not b.query: return "gone", "대회 페이지가 없어지고 첫 화면으로 넘어감" if C.domain(u) == C.domain(fin) else f"다른 사이트로 넘어감({C.domain(fin)})", title, text
    if C.norm(u).split("://")[1].replace("www.", "") != C.norm(fin).split("://")[1].replace("www.", "") and not same_page(u, fin): return "moved", "주소가 바뀜" if C.domain(u) == C.domain(fin) else f"다른 사이트로 넘어감({C.domain(fin)})", title, text
    return "ok", "", title, text

def about(e, title, text):
    """그 대회 이야기가 맞나: [이름이 몇 할 나오는지, 시작일이 적혀 있는지, 그 해가 적혀 있는지]. 작년 페이지의 '1월 22일'을 올해로 잘못 읽지 않으려고 해도 본다"""
    p = M.prep(e); low = (title + " " + text).lower(); t = p["t"]; hit = sum(1 for w in t if w in low); s = p["s"]
    if not s: when = "none"
    else:
        body = text[:120000]; days = find_days(body, s, s.year); rs = find_ranges(body, s); e2 = p["e"] or s; D = dt.timedelta
        near = any(s - D(days=1) <= d <= s + D(days=1) for d in days) or any(min(r[1], e2) - max(r[0], s) >= (e2 - s) / 2 for r in rs)      # 시작일이 적혀 있거나 기간이 절반 넘게 겹친다
        when = "match" if near else "other" if rs else "none"
    yy = {str(x.year) for x in (s, p["e"]) if x}; ty = set(re.findall(r"(?<!\d)20[2-3]\d(?!\d)", title))
    return round(hit / len(t), 2) if t else None, when, bool(yy and any(y in title + text for y in yy) and (not ty or ty & yy))

def main():
    new = "--new" in sys.argv; data = C.load("incoming/events.json") or C.load("events.json"); data = {"events": merged(data["events"])}; state = C.load("state/links.json", {}) or {}; U = uses(data); td = str(C.today()); nw = C.now()
    def due(u):
        s = state.get(u)
        if not new or not s: return True
        try: return (nw - dt.datetime.fromisoformat(s["at"])).total_seconds() > 20 * 3600 or s["state"] not in ("ok", "moved", "blocked", "robots")
        except (KeyError, ValueError): return True
    todo = [u for u in U if due(u)]; print(f"주소 {len(U)}곳 가운데 {len(todo)}곳을 엽니다")
    def first(u):
        a = C.allowed(u)
        if a is False: return u, {"robots": True}
        return u, C.fetch(u, tries=2)
    got = dict(C.pool(first, todo, 10)); res = {}
    with C.Browser() as br:
        def see(u):
            o = got[u]
            if o.get("robots"): return "robots", "사이트가 로봇의 읽기를 막아 두어 확인 못 함", "", "", o
            r = judge(u, o)
            # 글로 읽어서 안 되거나 내용이 비면 진짜 화면으로 한 번 더. 로봇을 막은 곳은 더 두드리지 않는다
            if r[0] != "blocked" and C.host(u) not in STORE and (r[0] in ("gone", "down") or len(r[3]) < 400):
                o2 = br.get(u, wait=8000); r2 = judge(u, o2)
                if r2[0] in ("ok", "moved", "blocked") or r[0] not in ("ok", "moved"): r, o = r2, o2
            elif r[0] in ("ok", "moved") and not o.get("js") and kind(u) == "event":      # 열리지만 글에 이름도 날짜도 없으면, 화면을 그려야 내용이 나오는 사이트일 수 있다
                evs = [e for e in U[u] if e.get("url") == u and e.get("start")]; ab = [about(e, r[2], r[3]) for e in evs]
                if ab and all(not x[0] and x[1] == "none" for x in ab):
                    o2 = br.get(u, wait=8000); r2 = judge(u, o2)
                    if r2[0] in ("ok", "moved") and len(r2[3]) > len(r[3]): r, o = r2, o2
            return (*r, o)
        for u in todo:                                                      # 이상한 페이지 하나 때문에 검수 전체가 멈추지 않게 한다
            try: res[u] = see(u)
            except Exception as e: res[u] = ("down", f"프로그램 오류 {type(e).__name__}", "", "", {})
    for u, (s, why, title, text, o) in res.items():
        old = state.get(u, {}); good = s in ("ok", "moved"); x = {"state": s, "why": why, "st": o.get("st"), "at": str(nw), "title": title[:120]}
        if o.get("final") and s in ("moved", "gone") and C.norm(o["final"]) != C.norm(u): x["final"] = o["final"][:400]
        x["lastOk"] = td if good else old.get("lastOk", ""); x["bad"] = 0 if good or s in ("blocked", "robots") else (old.get("bad", 0) + (1 if str(old.get("at", ""))[:10] != td or not old.get("bad") else 0))
        x["about"] = {e["id"]: about(e, title, text) for e in U[u]} if good and text else old.get("about", {}) if s in ("blocked", "robots") else {}
        state[u] = x
    state = {u: s for u, s in state.items() if u in U or (s.get("lastOk") or str(s.get("at", ""))[:10]) >= str(C.today() - dt.timedelta(days=90))}
    C.save("state/links.json", state)
    prob, look = [], []
    for u, evs in U.items():
        s = state.get(u) or {}; evs = list({e["id"]: e for e in evs}.values())
        if s.get("state") in ("gone", "down", "moved"): prob.append({"u": u, "state": s["state"], "why": s["why"], "final": s.get("final", ""), "bad": s.get("bad", 0), "lastOk": s.get("lastOk", ""), "events": [e["id"] for e in evs]})
        elif s.get("state") in ("blocked", "robots"): look.append({"u": u, "why": s["why"], "events": [e["id"] for e in evs]})
        for e in evs:
            ab = (s.get("about") or {}).get(e["id"])
            if not ab or u != e.get("url") or s.get("state") not in ("ok", "moved") or not e.get("start") or e.get("end", "") < td or not single(u): continue
            if ab[1] == "other" or (ab[1] == "none" and ab[0] == 0): prob.append({"u": u, "state": "check", "why": ("대회 페이지에 우리와 다른 날짜만 적혀 있음" if ab[1] == "other" else "대회 페이지에 이름도 날짜도 안 나옴"), "events": [e["id"]], "start": e.get("start", "")})
    cnt = {}
    for u in U: k = (state.get(u) or {}).get("state", "?"); cnt[k] = cnt.get(k, 0) + 1
    C.save("reports/links.json", {"at": str(nw), "count": cnt, "problems": prob, "unseen": look}); print("연결 검수:", cnt, f"· 문제 {len(prob)}건")
    for p in prob: print("  -", p["state"], p["why"], p["u"], "→ " + p["final"] if p.get("final") else "", p["events"])

if __name__ == "__main__": main()
