#!/usr/bin/env python3
"""오늘 할 일: 프로그램이 새벽에 찾고 검수한 것을 사람이(또는 매일 작업이) 확인할 차례대로 보여 준다.
쓰기: python3 tools/todo.py          다 보기
      python3 tools/todo.py more     줄인 것까지 모두"""
import datetime as dt
import sys

import common as C
import match as M
from detail import won

FULL = "more" in sys.argv; today = C.today(); td = str(today)
def cut(L, n): return L if FULL else L[:n]
def head(t, n): print(f"\n## {t}: {n}건" if n else f"\n## {t}: 없음")
def rest(L, n):
    if not FULL and len(L) > n: print(f"   … {len(L) - n}건 더 있음(python3 tools/todo.py more)")
def age(at):
    try: return (C.now() - dt.datetime.fromisoformat(at)).total_seconds() / 3600
    except (TypeError, ValueError): return 999

def facts(k, F, n=3, top=None, at=""):
    """미리 모아 둔 확인 거리: 장소와 참가비·상금 토막"""
    if at: print("   Card Player 일정표의 장소: " + at)
    if top: print(f"   Card Player 일정표: 보장 상금이 가장 큰 이벤트 {won(top['buy'], top['cur'])} · {won(top['gtd'], top['cur'])} 개런티 · {top['day']} 시작 · {top['name'][:50]}")
    ps = (F.get(k) or {}).get("pages", []); v = [x for p in ps for x in p["venue"]][:3]; m = [x for p in ps for x in p["money"]][:n]
    if v: print("   장소로 보이는 말: " + " / ".join(v))
    for x in m: print("   · " + x)

def waiting(cs, ours):
    """찾은 뒤에 우리 목록에 넣었거나 어떻게 할지 적어 둔 후보는 뺀다"""
    D = C.load("decisions.json", {}) or {}; known = [M.prep(e) for e in ours.values()]; out = []
    for c in cs:
        if M.closed(c, D, td): continue
        p = M.prep({**c, "id": ""}); p["b"] |= set(c.get("series", []))
        if not any(M.compare(p, k) == "known" for k in known): out.append(c)
    return out

def queries():
    done = (C.load("state/checked.json", {}) or {}).get("query", {}); out = []
    for q in C.load("queries.json", []) or []:
        last = M.d(done.get(q["id"])); left = (today - last).days - q.get("every", 7) if last else 999 - q.get("every", 7)
        if left >= 0: out.append((q.get("pri", 2), -left, q))
    out.sort(key=lambda x: x[:2]); return [q for *_, q in out]

def main():
    cand = C.load("reports/candidates.json", {}) or {}; src = C.load("reports/sources.json", {}) or {}; link = C.load("reports/links.json", {}) or {}; pub = C.load("reports/publish.json", {}) or {}; gap = C.load("reports/gaps.json", {}) or {}; news = C.load("reports/news.json", {}) or {}; pages = C.load("reports/pages.json", {}) or {}
    F = (C.load("reports/facts.json", {}) or {}).get("facts", {}); A = C.load("state/auto.json", {}) or {}; done = {a["key"]: i for i, a in (A.get("add") or {}).items()}; why = {h["key"]: h["why"] for h in A.get("held", [])}
    ours = {e["id"]: e for e in (C.load("incoming/events.json") or {"events": []})["events"]}; live = {i for i, e in ours.items() if not e.get("end") or e["end"] >= td}; checked = C.load("state/checked.json", {}) or {}
    print(f"# 오늘 할 일 {td} · 우리 일정 {len(ours)}건(앞으로 {len(live)}건)")
    print(f"찾기 {cand.get('at', '없음')} · 연결 검수 {link.get('at', '없음')} · 관문 {pub.get('at', '없음')} {'통과' if pub.get('ok') else '막힘'}")
    if age(cand.get("at", "")) > 30: print("!! 새벽 자동 찾기가 하루 넘게 돌지 않았다. GitHub Actions 의 '대회 찾기와 연결 검수'를 살펴보고 보고에 적는다")
    L = [("오류", x) for x in pub.get("errors", [])] + [("뺀 연결", x) for x in pub.get("dropped", [])] + [("고친 연결", x) for x in pub.get("fixed", [])] + [("살펴볼 것", x) for x in pub.get("warn", [])]
    head("1. 관문에서 걸린 것(목록 원본을 고친다)", len(L)); [print(f" - [{a}] {b}") for a, b in cut(L, 25)]; rest(L, 25)
    L = [p for p in link.get("problems", []) if not p["events"] or live & set(p["events"])]
    head("2. 연결 문제(새 주소를 찾아 바꾼다)", len(L))
    for p in cut(L, 25): print(f" - [{p['state']}] {p['why']} · {p['u']}" + (f" → {p['final']}" if p.get("final") else "") + f" · {', '.join(p['events']) or '시리즈 표(series.json)'}")
    rest(L, 25)
    L = waiting(cand.get("moved", []), ours); head("3. 날짜가 바뀐 듯한 우리 대회(공식 페이지에서 확인)", len(L))
    for c in cut(L, 20): print(f" - {c['key']}\n   밖: {c['start']}~{c['end']} {c['country']} {c['title'][:80]} · {','.join(c['sources'])} · {' '.join(c['links'][:2])}\n   우리: " + " / ".join(f"{i} {ours.get(i, {}).get('start') or '날짜 미정'}~{ours.get(i, {}).get('end', '')}" + (" (앱에는 이미 새 날짜로 나감)" if i in (A.get("fix") or {}) else "") for i in c.get("ours", [])))
    L = cand.get("lost", []); head("4. 주최사 일정에서 사라진 우리 대회(취소·연기 확인)", len(L)); [print(f" - {x['id']} · {x['src']} " + ("에 취소 표시가 붙음" if x.get("why") else f"에서 {x['last']} 까지 보임")) for x in cut(L, 15)]
    new = waiting(cand.get("new", []), ours)
    for t, tier in (("5. 새 후보: 한국", 0), ("6. 새 후보: 아시아·태평양", 1), ("7. 새 후보: 그 밖의 큰 시리즈", 2)):
        L = [c for c in new if c["tier"] == tier]; head(t, len(L)); n = 40 if tier < 2 else 20
        for c in cut(L, n): print(f" - {c['key']}\n   {c['start']}~{c['end']} {c['country']} {c['title'][:90]}" + (f" [{','.join(c['series'])}]" if c["series"] else "") + f" · {','.join(c['sources'])}{' · 주최사 페이지' if c['official'] else ''} · {' '.join(c['links'][:2])}" + (f"\n   ※ 앱에 자동으로 실려 있다. 확인한 뒤 문서 id 를 {done[c['key']]} 그대로 해서 넣고 참가비·상금·장소를 채운다" if c["key"] in done else f"\n   (자동으로 싣지 않은 까닭: {why[c['key']]})" if c["key"] in why else "")); facts(c["key"], F, top=c.get("top"), at=c.get("at", ""))
        rest(L, n)
    L = [g for g in gap.get("gaps", []) if (M.d((checked.get("gap") or {}).get(g["key"])) or dt.date(2000, 1, 1)) < today - dt.timedelta(days=14)]
    head("8. 빠짐 점검(다음 일정이 나왔는지 찾아본다. 본 것은 decide.py gap)", len(L))
    for g in cut(L, 14): print(f" - {g['key']} · {g['tour']} · {g['why']}" + (" · 지난: " + " / ".join(f"{h['name'][:50]} {h['start']}~{h['end']}" for h in g["last"][-1:]) if g["last"] else "") + f" · {g['page']}")
    rest(L, 14)
    near = str(today - dt.timedelta(days=2)); L = [x for x in news.get("items", []) if x["first"] >= near]; head("9. 새 소식(새 대회 발표가 있는지)", len(L))
    for x in cut(L, 30): print(f" - {x['title'][:110]}" + (f" ({x['when'][0]}~{x['when'][1]})" if x.get("when") else "") + f" · {x['src']} · {x['link']}")
    rest(L, 30)
    L = [x for x in pages.get("items", []) if x["first"] >= near]; head("10. 주최사 사이트에 새로 생긴 페이지와 공지", len(L)); [print(f" - {x['title'][:80] or '(제목 없음)'} · {x['src']} · {x['link']}") for x in cut(L, 25)]; rest(L, 25)
    L = queries(); head("11. 오늘 돌릴 검색(돌린 것은 decide.py query)", len(L)); [print(f" - {q['id']}: {q['q'].replace('{y1}', str(today.year + 1)).replace('{y}', str(today.year))}") for q in cut(L, 14)]; rest(L, 14)
    need = sorted((e for i, e in ours.items() if i in live and e.get("start") and (not e.get("prizeType") or not e.get("url") or not e.get("buyin"))), key=lambda e: e["start"]); head("12. 참가비·상금·공식 주소가 비어 있는 가까운 대회", len(need))
    for e in cut(need, 12): print(f" - {e['id']} {e['start']} · 없는 것: {', '.join(k for k, t in (('buyin', '참가비'), ('prizeType', '상금 구조'), ('url', '공식 주소')) if not e.get(k))}")
    rest(need, 12)
    old = sorted((e for i, e in ours.items() if i in live and (M.d(e.get("checked")) or dt.date(2000, 1, 1)) < today - dt.timedelta(days=30)), key=lambda e: e.get("start") or "9999"); head("13. 확인한 지 30일이 넘은 대회(다시 확인)", len(old)); [print(f" - {e['id']} {e.get('start') or '날짜 미정'} · {e.get('checked', '')}") for e in cut(old, 10)]; rest(old, 10)
    L = [p for p in src.get("pages", []) if not p["ok"] or (not p["n"] and p["how"] != "posts")]; head("14. 읽지 못한 자료처(사흘 넘게 안 되면 sources.json 을 고친다)", len(L))
    for p in cut(L, 20): print(f" - {p['id']} · {p.get('why', '')} · 마지막으로 읽힌 날 {p.get('lastOk') or '없음'} · {p['u']}")
    rest(L, 20)
    L = [c for c in cand.get("doubt", []) if not M.verdict(c, C.load("decisions.json", {}) or {})]; head("15. 이미 있는 대회로 보고 넘겼지만 이름이 다른 것(다른 대회면 새로 넣고, 같으면 decide.py dup)", len(L))
    for c in cut(L, 12): print(f" - {c['key']}\n   {c['start']}~{c['end']} {c['country']} {c['title'][:90]} · {','.join(c['sources'])} · {' '.join(c['links'][:1])} · 우리: {', '.join(c['ours'])}")
    rest(L, 12)

try: main()
except BrokenPipeError: sys.stderr.close()                       # 앞부분만 보려고 head 로 자른 경우
