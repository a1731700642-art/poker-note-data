#!/usr/bin/env python3
"""대회 일정 목록(db_list 로 저장한 파일)을 앱이 읽는 events.json 으로 바꾼다.
쓰기: python3 build.py <db_list 파일> <갱신 날짜 YYYY-MM-DD> <한 줄 메모>
이상하면(일정이 너무 적거나 절반 넘게 줄거나 형식이 틀리면) 아무것도 쓰지 않고 끝난다."""
import json, os, re, sys

# 공개해도 되는 필드만 옮긴다
FIELDS = ["name","tour","organizer","venue","city","country","start","end","buyin","prize","entry","url","source","sourceName",
          "checked","korea","note","links","satFee","prizeType","prizeNote","mainName","mainBuyin","mainGtd","cur","mainNet",
          "scope","bizVerified","bizName","noCashout","heldCount","heldNote","payout"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "events.json")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

def https(u): return isinstance(u, str) and u.startswith("https://")

def main():
    src, updated, note = sys.argv[1], sys.argv[2], sys.argv[3]
    if not DATE.fullmatch(updated): sys.exit("날짜 형식이 틀렸습니다: " + updated)
    evs, skipped = [], set()
    for line in open(src, encoding="utf-8"):
        i = line.find("{")
        if i < 0: continue
        try: o = json.loads(line[i:])
        except ValueError: continue
        if not isinstance(o, dict) or not isinstance(o.get("data"), dict) or not re.fullmatch(r"[a-z0-9-]+", str(o.get("id", ""))): continue
        d = o["data"]
        e = {k: d[k] for k in FIELDS if k in d}
        skipped |= set(d) - set(FIELDS)
        if not e.get("name"): sys.exit("이름 없는 대회: " + o["id"])
        for k in ("start", "end"):
            if e.get(k) and not DATE.fullmatch(str(e[k])): sys.exit("날짜 형식이 틀린 대회: " + o["id"])
        for k in ("url", "source"):
            if e.get(k) and not https(e[k]): e[k] = ""
        if "links" in e:
            e["links"] = [{"t": str(l.get("t", ""))[:60], "u": l["u"]} for l in (e["links"] or []) if isinstance(l, dict) and https(l.get("u"))][:4]
        e["id"] = o["id"]
        evs.append(e)
    if len({e["id"] for e in evs}) != len(evs): sys.exit("같은 id 가 두 번 나왔습니다")
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"events": []}
    if len(evs) < max(10, len(old["events"]) / 2): sys.exit(f"일정이 너무 적습니다: {len(evs)}건 (전에는 {len(old['events'])}건)")
    evs.sort(key=lambda e: (e.get("start") or "9999", e["id"]))
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"updated": updated, "note": note[:200], "events": evs}, f, ensure_ascii=False, indent=1); f.write("\n")
    os.replace(tmp, OUT)
    print(f"events.json: {len(evs)}건, {updated}" + (f" · 옮기지 않은 필드: {sorted(skipped)}" if skipped else ""))

main()
