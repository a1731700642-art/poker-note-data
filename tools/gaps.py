#!/usr/bin/env python3
"""빠짐 점검: 지난 대회 기록과 견줘 '열릴 때가 됐는데 우리 일정에 없는 대회'를 찾아 reports/gaps.json 에 적는다.
watch.py 가 모아 둔 시리즈 모음 페이지(지난 대회와 다음 대회가 함께 적힌 페이지)를 쓰므로 사이트를 따로 열지 않는다.
- 다음 대회가 하나도 없는 시리즈   - 작년 이맘때 열렸는데 올해 일정이 없는 대회   - 다음 대회가 없는 국내 시리즈"""
import datetime as dt
import re

import common as C
import match as M

HIST = re.compile(r"^https://somuchpoker\.com/events-calendar/([^/]+)/(20\d\d)/([^/]+)/?$")
DEAD = re.compile(r"cancel|postpone|취소|연기", re.I)

def history():
    """시리즈 모음 페이지에 적힌 대회들: 주소 → 대회. 한 대회가 여러 페이지에 나오면 이름이 가장 긴 것"""
    H = {}
    for k, v in (C.load("state/opened.json", {}) or {}).items():
        if not k.startswith("page:"): continue
        for i in v.get("items", []):
            m = HIST.match(i.get("link", ""))
            if not m or not M.d(i["start"]) or not M.d(i["end"]): continue
            o = H.get(i["link"]); x = {**i, "tour": m[1], "u": i["link"], "title": i["title"][:90]}
            if not o or (m[3].replace("-", " ")[:14] in i["title"].lower() and len(i["title"]) < len(o["title"])): H[i["link"]] = x
    return H

def main():
    H = history(); today = C.today(); D = dt.timedelta
    ours = [M.prep(e) for e in (C.load("incoming/events.json") or {"events": []})["events"]]; ours = [o for o in ours if not o["e"] or o["e"] >= today - D(days=10)]
    rep = C.load("reports/candidates.json", {}) or {}; cand = [{**M.prep(c), "b": set(c.get("series", []))} for c in rep.get("new", []) + rep.get("moved", [])]
    tours = {}
    for h in H.values():
        if h.get("region") in ("KR", "AS") and M.d(h["end"]) >= today - D(days=430) and not DEAD.search(h["title"] + h["u"]): tours.setdefault(h["tour"], []).append(h)
    out = []; row = lambda h: {"name": h["title"], "start": h["start"], "end": h["end"], "country": h["country"]}
    for t, hs in tours.items():
        ps = [M.prep(h) for h in hs]; b = set().union(*[p["b"] for p in ps]); words = {w for p in ps for w in p["t"] if sum(w in q["t"] for q in ps) > len(ps) / 2}
        def mine(x): return bool(x["b"] & b) or (not b and len(x["t"] & words) >= max(1, min(2, len(words))))
        now = [x for x in ours + cand if mine(x)]; hs.sort(key=lambda h: h["start"]); future = [x for x in now if not x["s"] or x["s"] >= today]; kr = any(h["region"] == "KR" for h in hs)
        if not future:
            if M.d(hs[-1]["end"]) < today: out.append({"key": "next-" + t, "tour": t, "series": sorted(b), "why": "다음 대회가 일정에 없음", "kr": kr, "last": [row(h) for h in hs[-3:]], "page": hs[-1]["u"]})
            continue
        for h in hs:
            s = M.d(h["start"]); ex = s + D(days=365)
            if not today - D(days=20) <= ex <= today + D(days=240): continue
            if any(x["s"] and x["c"] == h["country"] and abs((x["s"] - ex).days) <= 50 for x in now): continue
            if any(o is not h and o["country"] == h["country"] and abs((M.d(o["start"]) - ex).days) <= 50 for o in hs): continue
            out.append({"key": f"year-{t}-{h['start'][:7]}", "tour": t, "series": sorted(b), "why": f"작년 {s.month}월에 {h['country']}에서 열렸는데 올해 일정이 없음", "kr": h["region"] == "KR", "last": [row(h)], "page": h["u"]})
    for s in M.series():                                   # 모음 페이지에 없는 국내 시리즈
        if s.get("region") == "KR" and not any(s["id"] in g["series"] for g in out) and not any(s["id"] in x["b"] and (not x["s"] or x["s"] >= today) for x in ours + cand): out.append({"key": "next-" + s["id"], "tour": s["name"], "series": [s["id"]], "why": "다음 대회가 일정에 없음", "kr": True, "last": [], "page": s.get("schedule") or s.get("official", "")})
    out.sort(key=lambda g: (not g["kr"], g["key"])); C.save("reports/gaps.json", {"at": str(C.now()), "history": len(H), "gaps": out}); print(f"빠짐 점검: 지난 기록 {len(H)}건과 견줘 {len(out)}건 (국내 {sum(g['kr'] for g in out)}건)")

if __name__ == "__main__": main()
