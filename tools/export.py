#!/usr/bin/env python3
"""대회 목록(db_list 로 저장한 파일)을 incoming/events.json 으로 옮긴다. 여기서는 옮기기만 하고, 검사와 올리기는 관문(publish.py)이 한다.
쓰기: python3 tools/export.py <db_list 파일> <갱신 날짜 YYYY-MM-DD> "<한 줄 메모>" """
import json
import re
import sys

import common as C
from publish import FIELDS

def main():
    src, updated, note = sys.argv[1], sys.argv[2], sys.argv[3]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated): sys.exit("날짜 형식이 틀렸습니다: " + updated)
    evs, extra = {}, set()
    for line in open(src, encoding="utf-8"):
        i = line.find("{")
        if i < 0: continue
        try: o = json.loads(line[i:])
        except ValueError: continue
        if not isinstance(o, dict) or not isinstance(o.get("data"), dict) or not re.fullmatch(r"[a-z0-9-]+", str(o.get("id", ""))): continue
        d = o["data"]; e = {k: d[k] for k in FIELDS if k in d and d[k] not in (None,)}; extra |= set(d) - set(FIELDS)
        for k in ("url", "source"):
            if e.get(k) and not str(e[k]).startswith("https://"): e[k] = ""
        if "links" in e: e["links"] = [{"t": str(l.get("t", ""))[:60], "u": l["u"]} for l in (e["links"] or []) if isinstance(l, dict) and str(l.get("u", "")).startswith("https://")][:4]
        e["id"] = o["id"]; evs[o["id"]] = e
    old = C.load("incoming/events.json", {"events": []})
    if len(evs) < max(10, len(old["events"]) / 2): sys.exit(f"일정이 너무 적습니다: {len(evs)}건 (전에는 {len(old['events'])}건). 파일을 전부 읽었는지 확인하세요")
    out = sorted(evs.values(), key=lambda e: (e.get("start") or "9999", e["id"])); C.save("incoming/events.json", {"updated": updated, "note": note[:200], "stamp": C.now().strftime("%Y%m%d%H%M%S"), "events": out})
    print(f"incoming/events.json: {len(out)}건" + (f" · 공개하지 않는 필드는 뺌: {sorted(extra)}" if extra else ""))

main()
