#!/usr/bin/env python3
"""올리기 관문: incoming/events.json 을 검사해서 통과한 것만 events.json(앱이 읽는 파일)으로 만든다.
- 형식·날짜·중복을 검사한다. 틀린 대회 하나 때문에 나머지가 막히지 않게, 틀린 것은 이전 내용을 그대로 둔다
- 연결은 검수(links.py)를 통과한 것만 단추로 내보낸다. 끊긴 것은 주최사 일정 페이지 → 첫 화면 순서로 바꾸고, 다 안 되면 단추를 뺀다
- 해외 실제 돈 도박 사이트와 등록되지 않은 사이트로는 연결하지 않는다
- 프로그램이 스스로 찾은 대회(auto.py)는 공식 페이지를 열어 그 날짜와 해가 적혀 있는 것을 본 뒤에만 보탠다"""
import datetime as dt
import os
import re
import sys

import common as C
import match as M
from auto import merged
from common import kind

FIELDS = ["name", "tour", "organizer", "venue", "city", "country", "start", "end", "buyin", "prize", "entry", "url", "source", "sourceName", "checked", "korea", "note", "links", "satFee", "prizeType", "prizeNote", "mainName", "mainBuyin", "mainGtd", "cur", "mainNet",
          "scope", "bizVerified", "bizName", "noCashout", "heldCount", "heldNote", "payout", "en", "series"]
TOURS = {"WSOP", "WPT", "EPT", "APT", "KR", "ETC"}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
STORE = {"play.google.com", "apps.apple.com"}

TEMP = re.compile(r"maintenance|/maint\b|under-?construction|점검|[?&](?:sdate|edate)=", re.I)

def registry():
    d = C.load("domains.json", {}) or {}; ok = set(d.get("ok", {})); no = set(d.get("no", {}))
    for s in M.series(): ok |= {C.domain(s[k]) for k in ("official", "schedule") if s.get(k)} | set(s.get("domains", []))
    return ok - no, no

def valid(e, today):
    """이상한 점을 글로 돌려준다. 비어 있으면 통과"""
    if not re.fullmatch(r"[a-z0-9-]{3,80}", str(e.get("id", ""))): return "id 모양이 틀림"
    if not str(e.get("name", "")).strip(): return "이름 없음"
    if e.get("tour") not in TOURS: return f"투어 값이 틀림({e.get('tour')})"
    s, t = e.get("start") or "", e.get("end") or ""
    if bool(s) != bool(t): return "시작일과 끝나는 날 가운데 하나만 있음"
    if s:
        if not DATE.fullmatch(s) or not DATE.fullmatch(t) or not M.d(s) or not M.d(t): return "날짜 모양이 틀림"
        a, b = M.d(s), M.d(t)
        if b < a: return "끝나는 날이 시작일보다 빠름"
        if (b - a).days > 80: return "기간이 80일보다 김"
        if a > today + dt.timedelta(days=800): return "2년 넘게 뒤의 대회"
    for k, v in e.items():
        if isinstance(v, str) and re.search(r"<[a-z/!]", v, re.I): return f"{k} 에 태그가 들어 있음"
    return ""

# 대회에 참가하라고 이끄는 말은 단추에 쓰지 않는다(구글 플레이 정책). 그렇게 적혀 와도 안내하는 말로 바꿔 내보낸다. 앱(calendar.html)의 calm 과 같은 규칙이다
def calm(t):
    if not re.search(r"(참가|등록|접수|신청) ?(하기|하러|하세요|방법)|지금 ?(참가|등록|신청)", t): return t
    m = re.match(r".{0,24}?(공지|안내|홈페이지|페이지)", t); return (m.group(0) if m else "대회 안내") + " 보기"


def main():
    dry = "--dry" in sys.argv          # 시험: 앱이 읽는 파일은 그대로 두고 reports/preview.json 에만 쓴다
    inc = C.load("incoming/events.json"); old = C.load("events.json", {"events": []}); today = C.today(); td = str(today); state = C.load("state/links.json", {}) or {}; OK, NO = registry(); ser = {s["id"]: s for s in M.series()}
    rep = {"at": str(C.now()), "ok": False, "from": (inc or {}).get("updated", ""), "stamp": (inc or {}).get("stamp", ""), "errors": [], "fixed": [], "dropped": [], "warn": [], "auto": []}
    def fail(m): rep["errors"].append(m); C.save("reports/publish.json", rep); print("올리지 않음:", m); sys.exit(1)
    if not inc or not isinstance(inc.get("events"), list): fail("incoming/events.json 을 읽을 수 없음")
    prev = {e["id"]: e for e in old["events"]}; out, ids = [], set()
    def link(u, e, hand):
        """이 주소를 내보내도 되나 → (주소, 까닭)"""
        if not isinstance(u, str) or not u.startswith("https://"): return "", "https 주소가 아님"
        dm = C.domain(u)
        if dm in NO or C.host(u) in NO: return "", "연결하지 않기로 한 사이트"
        if dm not in OK and C.host(u) not in STORE: return "", "등록되지 않은 사이트(" + dm + ")"
        s = state.get(u) or {}; k = s.get("state"); f = s.get("final") or ""; fd = C.domain(f) if f else ""
        if k == "ok" or (k == "robots" and C.host(u) in STORE): return u, ""
        # 우리가 확인하지 않은 다른 사이트로 넘어가면 바로 뺀다. 주인이 바뀐 주소가 도박 사이트나 엉뚱한 곳으로 이어질 수 있어 하루도 기다리지 않는다
        if k in ("moved", "gone") and fd and fd != dm and (fd not in OK or fd in NO): return "", f"다른 사이트로 넘어감({fd})"
        if k == "moved" and TEMP.search(f): return u, ""        # 점검 안내로 잠깐 넘어간 것이다. 새 주소로 바꾸면 점검이 끝난 뒤에도 점검 안내로 이어진다
        if k == "moved": return (f, "moved") if f.startswith("https://") and fd in OK and fd not in NO else (u, "")
        if k in ("blocked", "robots"): return (u, "") if hand else ("", "로봇이 확인할 수 없고 손으로 확인한 날짜도 오래됨")
        if k == "down" and s.get("lastOk", "") >= str(today - dt.timedelta(days=3)): return u, ""        # 잠깐 멈춘 것은 사흘까지 기다린다
        if k == "gone" and s.get("lastOk", "") >= str(today - dt.timedelta(days=1)) and s.get("bad", 0) < 2: return u, ""   # 어제까지 열리던 것은 하루 더 본다
        return "", s.get("why") or "아직 검수하지 않음"
    def seen(e):
        """공식 페이지가 열리고, 그 페이지에 이 대회의 날짜와 해가 적혀 있나"""
        for u in {e.get("url"), e.get("source")} - {None, ""}:
            s = state.get(u) or {}; ab = (s.get("about") or {}).get(e["id"])
            if s.get("state") in ("ok", "moved") and ab and ab[1] == "match" and len(ab) > 2 and ab[2]: return True
        return False
    rep["auto"] = []; every = []
    for e in merged(inc["events"]):
        a = e.get("auto")
        if a in ("new", "date") and not seen(e):
            rep["auto"].append(f"{e['id']}: 공식 페이지에서 날짜가 확인되지 않아 {'싣지 않음' if a == 'new' else '옛 날짜를 그대로 둠'}({e.get('start')}) {e.get('source', '')}")
            if a == "date": every.append(e["raw"])
            continue
        if a: rep["auto"].append(f"{e['id']}: " + {"new": f"새 대회로 실음 {e.get('start')}~{e.get('end')} {e['name']}", "date": f"날짜를 고쳐 실음 → {e.get('start')}~{e.get('end')}", "note": "안내를 덧붙임", "info": f"참가비와 보장 상금을 채움 {e.get('buyin', '')} · {e.get('prize', '')}"}[a])
        every.append(e)
    for e0 in every:
        e = {k: e0[k] for k in FIELDS if k in e0}; e["id"] = e0.get("id"); bad = valid(e, today)
        if e0.get("auto"): e["auto"] = e0["auto"]                          # 프로그램이 스스로 싣거나 고친 것이라는 표시
        first = prev[e["id"]].get("added") if e["id"] in prev else td      # 앱에 처음 올라온 날. 앱이 '새로 올라온 대회'를 모아 보여 줄 때 쓴다
        if first: e["added"] = first
        if bad:
            rep["errors"].append(f"{e.get('id')}: {bad}")
            if e.get("id") in prev and e["id"] not in ids: out.append(prev[e["id"]]); ids.add(e["id"])
            continue
        if e["id"] in ids: rep["errors"].append(f"{e['id']}: 같은 id 가 두 번"); continue
        if e.get("end") and M.d(e["end"]) < today - dt.timedelta(days=60): continue
        ids.add(e["id"]); hand = bool(M.d(e.get("checked"))) and (today - M.d(e["checked"])).days <= 45
        # 주최사 페이지: 대회 페이지 → 시리즈의 일정 페이지 → 시리즈 첫 화면
        chain = [("url", e.get("url"))] if e.get("url") else []; sid = e.get("series") or next(iter(M.brand(M.names(e))), "")
        s = ser.get(sid) or {}
        chain += [(k, s[k]) for k in ("schedule", "official") if s.get(k) and s[k] != e.get("url")]
        want, e["url"], e["urlKind"], why0 = e.get("url", ""), "", "", ""
        for k, u in chain:
            v, why = link(u, e, hand or k != "url")
            if v:
                e["url"] = v; e["urlKind"] = "home" if k == "official" else "schedule" if k == "schedule" else kind(v, s)
                if k != "url" and want: rep["fixed"].append(f"{e['id']}: 대회 페이지가 안 열려({why0}) 주최사 {'일정 페이지' if k == 'schedule' else '첫 화면'}로 바꿈")
                elif why == "moved": rep["fixed"].append(f"{e['id']}: 주소가 바뀌어 새 주소로 고침 → {v}")
                break
            if k == "url": why0 = why
        if want and not e["url"]: rep["dropped"].append(f"{e['id']}: 연결 뺌({why0}) {want}")
        ls, seen = [], {C.norm(e["url"])} if e["url"] else set()
        for l in e.get("links") or []:
            if not isinstance(l, dict) or not l.get("t"): continue
            v, why = link(l.get("u"), e, hand)
            if not v: rep["dropped"].append(f"{e['id']}: '{l.get('t')}' 뺌({why}) {l.get('u')}"); continue
            if C.norm(v) in seen: continue
            seen.add(C.norm(v)); ls.append({"t": calm(str(l["t"])[:40]), "u": v})
        if ls: e["links"] = ls[:4]
        else: e.pop("links", None)
        if e.get("source"):
            v, why = link(e["source"], e, hand); e["source"] = v
            if not v: rep["dropped"].append(f"{e['id']}: 출처 연결 뺌({why})")
        if e["url"]:
            st = state.get(e["url"]) or state.get(want) or {}; e["linkAt"] = td if st.get("state") in ("ok", "moved") else st.get("lastOk") or e.get("checked", "")
            ab = (st.get("about") or {}).get(e["id"])
            if ab and ab[1] == "other" and e["urlKind"] == "event" and e.get("end", "") >= td: rep["warn"].append(f"{e['id']}: 대회 페이지에 {e.get('start')} 가 안 보이고 다른 날짜가 있음 {e['url']}")
        out.append(e)
    # 같은 대회가 두 번 실렸는지
    P = [(e, M.prep(e)) for e in out if e.get("start")]
    for i, (a, pa) in enumerate(P):
        for b, pb in P[i + 1:]:
            if abs((pa["s"] - pb["s"]).days) <= 3 and pa["c"] == pb["c"] and pa["city"] & pb["city"] and (pa["b"] & pb["b"] or len(pa["t"] & pb["t"]) >= 2): rep["warn"].append(f"같은 대회일 수 있음: {a['id']} / {b['id']}")
    if len(out) < max(10, len(old["events"]) / 2): fail(f"일정이 너무 적음: {len(out)}건 (전에는 {len(old['events'])}건)")
    out.sort(key=lambda e: (e.get("start") or "9999", e["id"]))
    new = {"updated": inc.get("updated") or td, "note": str(inc.get("note", ""))[:200], "linksAt": td, "events": out}
    if dry: C.save("reports/preview.json", new)
    elif new != old: C.save("events.json", new)
    rep.update(ok=True, count=len(out), changed=new != old); C.save("reports/publish.json", rep)
    print(f"올림: {len(out)}건 · 고침 {len(rep['fixed'])} · 뺀 연결 {len(rep['dropped'])} · 살펴볼 것 {len(rep['warn'])} · 오류 {len(rep['errors'])}")
    for k in ("errors", "fixed", "dropped", "warn", "auto"):
        for x in rep[k]: print("  -", x)

if __name__ == "__main__": main()
