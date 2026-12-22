#!/usr/bin/env python3
"""이상 알림: 찾기, 연결 검수, 관문 가운데 하나라도 제대로 돌지 않았으면 실패로 끝낸다. 실패하면 GitHub 가 저장소 주인에게 메일을 보낸다.
가벼운 일(자료처 몇 곳이 안 열림, 후보가 쌓임)로는 실패시키지 않고 요약에만 적는다."""
import datetime as dt
import os
import sys

import common as C
import match as M

def main():
    td = C.today(); cand, src, link, pub, auto, rec = (C.load(p, {}) or {} for p in ("reports/candidates.json", "reports/sources.json", "reports/links.json", "reports/publish.json", "state/auto.json", "reports/recall.json")); inc = C.load("incoming/events.json", {}) or {}; bad, note = [], []
    for n, r in (("새 대회 찾기", cand), ("연결 검수", link), ("올리기 관문", pub)):
        if str(r.get("at", ""))[:10] != str(td): bad.append(f"{n}가 오늘 돌지 않았습니다(마지막 {r.get('at', '없음')})")
    if pub and not pub.get("ok"): bad.append("관문이 막혀 앱의 일정이 갱신되지 않았습니다: " + "; ".join(pub.get("errors", [])[:3]))
    P = src.get("pages", []); down = [p for p in P if not p.get("ok")]; long = sorted({p["id"] for p in down if (p.get("lastOk") or "2000") < str(td - dt.timedelta(days=4))})
    if P and len(down) > len(P) * 0.4: bad.append(f"자료처 {len(P)}곳 가운데 {len(down)}곳이 읽히지 않았습니다")
    c = link.get("count", {}); n = sum(c.values()); broken = c.get("gone", 0) + c.get("down", 0)
    if n and broken > n * 0.25: bad.append(f"앱에 실린 주소 {n}곳 가운데 {broken}곳이 열리지 않습니다")
    upd = M.d(inc.get("updated")); age = (td - upd).days if upd else 999
    if age >= 5 and td.weekday() == 0: bad.append(f"확인을 마친 목록이 {age}일째 그대로입니다. 매일 04:43 확인 작업이 저장소에 올리는지 살펴보세요")      # 월요일에만 알린다
    note += [f"우리 일정 {pub.get('count', '?')}건 · 새 후보 {len(cand.get('new', []))} · 자동으로 실은 대회 {len(auto.get('add', {}))} · 자동으로 고친 대회 {len(auto.get('fix', {}))}", f"자료처 {len(P)}곳 가운데 {len(P) - len(down)}곳 읽음" + (f" · 나흘 넘게 안 읽히는 곳: {', '.join(long)}" if long else ""), f"주소 {n}곳 가운데 {n - broken}곳 정상 · 끊긴 것은 앱에서 주최사 첫 화면으로 바꾸거나 뺐습니다"]
    if rec: note.append(f"빠뜨림 시험: {rec.get('tested')}건 가운데 {rec.get('found')}건을 다시 찾음")
    C.save("reports/health.json", {"at": str(C.now()), "ok": not bad, "problems": bad, "summary": note}); txt = "\n".join(["## 오늘의 대회 일정", *("- " + x for x in note), *(["", "### 살펴봐야 할 것", *("- " + x for x in bad)] if bad else [])]); print(txt)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f: f.write(txt + "\n")
    if "--fail" in sys.argv and bad: sys.exit(1)

if __name__ == "__main__": main()
