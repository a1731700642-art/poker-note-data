#!/usr/bin/env python3
"""빠뜨림 시험: 우리 일정에서 대회를 하나씩 지워 보고, 오늘 읽은 자료만으로 프로그램이 그 대회를 새 후보로 다시 찾아내는지 센다.
다시 찾지 못한 것이 있으면 같은 처지의 새 대회도 놓친다는 뜻이다. 어느 자료처에도 안 보이는 대회는 자료처를 더해야 할 곳이다. 결과는 reports/recall.json"""
import common as C
import match as M
from watch import sift

def main():
    today = C.today(); info = {s["id"]: s for s in C.load("sources.json", []) or []}; raw = []
    for i, t, a, b, co, u in C.load("state/items.json", []) or []:
        s = info.get(i, {}); raw.append({"title": t, "start": a, "end": b, "country": co, "region": next((g for n, g, _ in C.PLACES if n == co), ""), "link": u, "src": i, "role": s.get("role", ""), "ser": s.get("series", ""), "low": bool(s.get("low"))})
    ours = [e for e in (C.load("incoming/events.json") or {"events": []})["events"] if e.get("start") and e["end"] >= str(today)]; P = [M.prep({**x, "series": x["ser"] or None}) for x in raw]; base = {c["key"] for k in ("new", "moved", "local") for c in sift(raw, ours, {}, {}, {}, today)[k]}
    found, none, lost = 0, [], []
    for e in ours:
        k = M.prep(e)
        if not any(M.compare(p, k) == "known" for p in P): none.append(e["id"]); continue
        r = sift(raw, [x for x in ours if x["id"] != e["id"]], {}, {}, {}, today)
        if any(M.compare(M.prep({"title": b["t"], "start": b["s"], "end": b["e"], "country": b["c"], "link": b["u"], "series": b["ser"] or None}), k) == "known" for q in ("new", "moved", "local", "doubt") for c in r[q] if c["key"] not in base for b in c.get("by") or [{"t": c["title"], "s": c["start"], "e": c["end"], "c": c["country"], "u": (c.get("links") or [""])[0], "ser": ""}]): found += 1
        else: lost.append(e["id"])
    C.save("reports/recall.json", {"at": str(C.now()), "tested": found + len(lost), "found": found, "lost": lost, "unseen": none}); print(f"빠뜨림 시험: {found + len(lost)}건 가운데 {found}건을 다시 찾음 · 놓침 {len(lost)} {lost[:8]} · 어느 자료처에도 안 보임 {len(none)}")

if __name__ == "__main__": main()
