#!/usr/bin/env python3
"""빠짐 점검: 지난 대회 기록과 견줘 '열릴 때가 됐는데 우리 일정에 없는 대회'를 찾는다.
1) 자료처가 공개한 지난 대회 페이지를 조금씩 읽어 state/history.json 에 쌓는다(하루 상한이 있다)
2) 시리즈마다 최근 14개월에 열린 대회와 우리 일정·후보를 견줘 reports/gaps.json 에 적는다
쓰기: python3 tools/gaps.py [읽을 페이지 수]"""
import datetime as dt
import re
import sys

import common as C
import match as M

HIST = re.compile(r"^https://somuchpoker\.com/events-calendar/([^/]+)/(20\d\d)/([^/]+)/?$")

def collect(limit):
    from watch import Reader
    maps = (C.load("state/maps.json", {}) or {}).get("somuchpoker", {}); H = C.load("state/history.json", {}) or {}; y = C.today().year
    urls = sorted((u for u in (k.split(" ")[0] for k in maps) if HIST.match(u) and int(HIST.match(u)[2]) >= y - 1), key=lambda u: (u in H, -int(HIST.match(u)[2])))
    todo = [u for u in urls if u not in H][:limit]
    if not todo: return H
    with C.Browser() as br:
        R = Reader(br); R.br = None                       # 글로만 읽는다
        for u in todo:
            it, why = R.event(u, {"id": "somuchpoker"}, {})
            H[u] = {"tour": HIST.match(u)[1], "name": it["title"].split(" | ")[0].split(" / ")[0][:90], "start": it["start"], "end": it["end"], "country": it["country"], "region": it["region"]} if it else {"tour": HIST.match(u)[1], "why": why}
    print(f"지난 대회 {len(todo)}건 읽음, 모두 {len(H)}건"); C.save("state/history.json", H); return H

def main():
    H = collect(int(sys.argv[1]) if len(sys.argv) > 1 else 60); today = C.today(); D = dt.timedelta
    ours = [M.prep(e) for e in (C.load("incoming/events.json") or {"events": []})["events"]]; ours = [o for o in ours if not o["e"] or o["e"] >= today - D(days=10)]
    rep = C.load("reports/candidates.json", {}) or {}; cand = [{**M.prep(c), "b": set(c.get("series", []))} for c in rep.get("new", []) + rep.get("moved", [])]
    tours = {}
    for u, h in H.items():
        if h.get("start") and h.get("region") in ("KR", "AS") and M.d(h["end"]) >= today - D(days=430): tours.setdefault(h["tour"], []).append({**h, "u": u})
    out = []
    for t, hs in tours.items():
        ps = [M.prep(h) for h in hs]; b = set().union(*[p["b"] for p in ps]); words = {w for p in ps for w in p["t"] if sum(w in q["t"] for q in ps) > len(ps) / 2}
        def mine(x): return bool(x["b"] & b) or (not b and len(x["t"] & words) >= max(1, min(2, len(words))))
        now = [x for x in ours + cand if mine(x)]; hs.sort(key=lambda h: h["start"]); last = [{"name": h["name"], "start": h["start"], "end": h["end"], "country": h["country"]} for h in hs[-4:]]
        future = [x for x in now if not x["s"] or x["s"] >= today]; kr = any(h["region"] == "KR" for h in hs)
        if not future: out.append({"key": "next-" + t, "tour": t, "series": sorted(b), "why": "다음 대회가 일정에 없음", "kr": kr, "last": last, "page": hs[-1]["u"]}); continue
        for h in hs:
            s, e = M.d(h["start"]), M.d(h["end"]); ex = s + D(days=365)
            if not today - D(days=20) <= ex <= today + D(days=240): continue
            if any(x["s"] and x["c"] == h["country"] and abs((x["s"] - ex).days) <= 50 for x in now): continue
            out.append({"key": f"year-{t}-{h['start'][:7]}", "tour": t, "series": sorted(b), "why": f"작년 {s.month}월에 {h['country']}에서 열림. 올해 일정이 없음", "kr": h["region"] == "KR", "last": [{"name": h["name"], "start": h["start"], "end": h["end"], "country": h["country"]}], "page": h["u"]})
    for s in M.series():                                   # 자료처에 없는 국내 시리즈: 다음 대회가 없으면 직접 찾아본다
        if s.get("region") == "KR" and not any(s["id"] in g["series"] for g in out) and not any(s["id"] in x["b"] and (not x["s"] or x["s"] >= today) for x in ours + cand): out.append({"key": "next-" + s["id"], "tour": s["name"], "series": [s["id"]], "why": "다음 대회가 일정에 없음", "kr": True, "last": [], "page": s.get("schedule") or s.get("official", "")})
    out.sort(key=lambda g: (not g["kr"], g["key"])); C.save("reports/gaps.json", {"at": str(C.now()), "history": sum(1 for h in H.values() if h.get("start")), "gaps": out}); print(f"빠짐 점검: {len(out)}건 (국내 {sum(g['kr'] for g in out)}건)")

if __name__ == "__main__": main()
