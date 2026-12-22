#!/usr/bin/env python3
"""후보를 어떻게 했는지 적어 둔다. 적어 둔 후보는 다음 날 다시 나오지 않는다.
python3 tools/decide.py add   <후보 key> --id <우리 대회 id>          일정에 넣음
python3 tools/decide.py dup   <후보 key> --id <우리 대회 id>          이미 있는 대회였음
python3 tools/decide.py skip  <후보 key> --why "<까닭>"               넣지 않음(범위 밖, 온라인 대회 등)
python3 tools/decide.py later <후보 key> --why "<까닭>" [--days 7]    아직 확인이 안 돼 며칠 뒤 다시 봄
python3 tools/decide.py gap   <빠짐 key> [--why "<본 것>"]            빠짐 점검 하나를 확인함
python3 tools/decide.py query <검색 id> [<검색 id> ...]              오늘 돌린 검색
까닭은 공개 저장소에 남으므로 사실만 짧게 적는다."""
import argparse
import datetime as dt

import common as C

def main():
    p = argparse.ArgumentParser(); p.add_argument("do", choices=["add", "dup", "skip", "later", "gap", "query"]); p.add_argument("key", nargs="+"); p.add_argument("--id", default=""); p.add_argument("--why", default=""); p.add_argument("--days", type=int, default=7); a = p.parse_args(); td = C.today()
    if a.do in ("gap", "query"):
        s = C.load("state/checked.json", {}) or {}; m = s.setdefault(a.do, {})
        for k in a.key: m[k] = str(td)
        if a.why:
            for k in a.key: s.setdefault("note", {})[k] = a.why[:120]
        C.save("state/checked.json", s); print("적음:", a.do, *a.key); return
    D = C.load("decisions.json", {}) or {}; R = C.load("reports/candidates.json", {}) or {}; cs = {c["key"]: c for c in R.get("new", []) + R.get("moved", []) + R.get("local", []) + R.get("doubt", [])}
    for k in a.key:
        c = cs.get(k)
        if not c and k not in D: print("그런 후보가 없습니다:", k); continue
        x = {"do": a.do, "on": str(td), "title": (c or D.get(k, {})).get("title", ""), "start": (c or D.get(k, {})).get("start", "")}
        if a.id: x["id"] = a.id
        if a.why: x["why"] = a.why[:160]
        if a.do == "later": x["until"] = str(td + dt.timedelta(days=max(1, a.days)))
        D[k] = x; print("적음:", a.do, k)
    old = str(td - dt.timedelta(days=30)); C.save("decisions.json", {k: v for k, v in sorted(D.items(), key=lambda t: t[1].get("start", "")) if v.get("start", "") >= old or v.get("on", "") >= old})

main()
