#!/usr/bin/env python3
"""대회 찾기: 감시 목록(sources.json)의 사이트를 돌며 우리 일정에 없는 대회와 날짜가 달라진 대회를 찾아 reports/ 에 적는다.
여기서 찾은 것은 '후보'일 뿐이다. 앱에 올리는 것은 주최사 자료로 하나씩 확인한 뒤에만 한다.
쓰기: python3 tools/watch.py [자료처 이름 일부 ...]"""
import datetime as dt
import re
import sys

import common as C
import extract as X
import match as M

BIG = {"wsop", "wpt", "ept", "apt", "triton"}
NEWS_OK = re.compile(r"202[6-9]|schedule|dates?\b|announc|reveal|unveil|return|festival|series|championship|circuit|open\b|debut|launch|calendar|guarantee|일정|개최|대회|총상금|시즌|토너먼트|챔피언십|페스티벌|발표", re.I)
NEWS_POKER = re.compile(r"poker|hold'?em|wsop|wpt|\bept\b|\bapt\b|triton|홀덤|포커|바둑이|ポーカー|撲克|扑克", re.I)
NEWS_NO = re.compile(r"\bwins?\b|\bwon\b|takes down|crowned|final table|bad beat|hand of|strategy|bonus|free ?roll|promo|rake|casino bonus|우승|준우승|징역|검거|구속|불법 도박|단속", re.I)

def read(src, w, br):
    """한 주소를 읽어 (항목들, 상태) 로"""
    u, how = w["u"], w.get("how", "auto"); st = {"u": u, "how": how, "ok": False, "n": 0}
    a = C.allowed(u)
    if a is False: st["why"] = "사이트가 로봇의 읽기를 막아 두어 읽지 않음"; return [], [], st
    if a is None: st["why"] = "robots.txt 를 읽을 수 없어 오늘은 건너뜀"; return [], [], st
    year, where, today = w.get("year"), w.get("where", src.get("where", "")), C.today()
    if how in ("rss", "sitemap", "json"):
        o = C.fetch(u); st["st"] = o.get("st"); b = o.get("body") or ""
        if o.get("err") or (o.get("st") or 0) >= 400 or not b: st["why"] = o.get("err") or f"응답 {o.get('st')}"; return [], [], st
        if how == "rss": r = X.from_rss(b); st.update(ok=bool(r), n=len(r), why="" if r else "새 소식이 하나도 읽히지 않음"); return [], r, st
        if how == "json":
            import json
            try: r = X.from_json(json.loads(b), w.get("base", u))
            except ValueError: st["why"] = "JSON 이 아님"; return [], [], st
            st.update(ok=True, n=len(r)); return r, [], st
        subs, urls = X.from_sitemap(b)
        for s in [s for s in subs if re.search(w.get("sub", "."), s)][:8]:
            if C.allowed(s): urls += X.from_sitemap((C.fetch(s).get("body") or ""))[1]
        urls = [x for x in urls if re.search(w.get("only", "."), x[0])]; st.update(ok=bool(urls), n=len(urls), why="" if urls else "주소가 하나도 읽히지 않음")
        return [], [{"map": True, "link": a, "date": b} for a, b in urls], st
    items, tried = [], []
    if how != "js":
        o = C.fetch(u); b = o.get("body") or ""; tried.append("글"); st["st"] = o.get("st"); st["why"] = o.get("err", "")
        if b and (o.get("st") or 0) < 400:
            title, text = C.page_text(b)
            if C.is_challenge(o, title, text): st["why"] = "사람 확인 화면이 나와 읽지 않음"
            else: items = X.from_html(b, o.get("final") or u, today, year, where); st.update(ok=len(text) > 300, title=title[:80], text=len(text))
        elif o.get("st"): st["why"] = f"응답 {o['st']}"
        if o.get("st") in (401, 403, 429) or "사람 확인" in st.get("why", ""): return [], [], st      # 막아 둔 곳을 다른 방법으로 뚫지 않는다
    if br is not None and (how == "js" or (how == "auto" and len(items) < w.get("min", 1))):
        o = br.get(u); b = o.get("body") or ""; tried.append("화면"); st["st"] = o.get("st") or st.get("st")
        if b and (o.get("st") or 0) < 400:
            title, text = C.page_text(b)
            if C.is_challenge(o, title, text): st["why"] = "사람 확인 화면이 나와 읽지 않음"
            else:
                got = X.from_html(b, o.get("final") or u, today, year, where)
                if len(got) > len(items): items = got
                st.update(ok=len(text) > 300, title=title[:80], text=len(text), why="")
        else: st["why"] = o.get("err") or f"응답 {o.get('st')}"
    st["by"] = "+".join(tried); st["n"] = len(items)
    if st["ok"] and not items: st["why"] = "열리지만 대회 날짜를 찾지 못함"
    return items, [], st

def main():
    only = [a.lower() for a in sys.argv[1:]]; today = C.today(); src = [s for s in C.load("sources.json", []) if not only or any(a in s["id"] for a in only)]
    known = [M.prep(e) for e in (C.load("incoming/events.json") or C.load("events.json") or {"events": []})["events"]]
    seen, decided = C.load("state/seen.json", {}) or {}, C.load("decisions.json", {}) or {}
    health0 = {h["u"]: h for h in (C.load("reports/sources.json", {}) or {}).get("pages", [])}
    pages, raw, news, maps = [], [], [], []
    with C.Browser() as br:
        for s in src:
            for w in s.get("watch", []):
                if w.get("off"): continue
                try: items, extra, st = read(s, w, br)
                except Exception as e: items, extra, st = [], [], {"u": w["u"], "how": w.get("how", "auto"), "ok": False, "n": 0, "why": f"프로그램 오류 {type(e).__name__}: {str(e)[:80]}"}
                st.update(id=s["id"], role=s.get("role", ""), checked=str(today)); old = health0.get(w["u"], {})
                st["lastOk"] = str(today) if st["ok"] and (st["n"] or w.get("how") in ("rss", "sitemap")) else old.get("lastOk", ""); st["best"] = max(st["n"], int(old.get("best", 0) * 0.98))
                if st["ok"] and old.get("best", 0) >= 5 and st["n"] == 0: st["why"] = "전에는 대회가 읽혔는데 이제 하나도 안 읽힘(사이트가 바뀐 듯)"; st["ok"] = False
                pages.append(st); print(("  " if st["ok"] else "! ") + s["id"], st["n"], st.get("why", ""), w["u"])
                for x in items: raw.append({**x, "src": s["id"], "role": s.get("role", "")})
                for x in extra: (maps if x.get("map") else news).append({**x, "src": s["id"]})
    # 앞으로 18개월 안의 것만, 같은 대회끼리 묶기
    lim = today + dt.timedelta(days=560); groups = []
    for x in raw:
        a, b = M.d(x["start"]), M.d(x["end"])
        if not a or not b or b < today or a > lim or (b - a).days > 75: continue
        p = M.prep(x); hit = None
        for g in groups:
            if any(M.compare(p, q) == "known" for q in g["p"][:6]): hit = g; break
        if hit: hit["p"].append(p); hit["x"].append(x)
        else: groups.append({"p": [p], "x": [x]})
    cand, moved, n_known, local = [], [], 0, []
    rank = {"official": 0, "list": 1, "media": 2}
    for g in groups:
        xs = sorted(g["x"], key=lambda x: (rank.get(x["role"], 3), -len(x["title"]))); x = xs[0]
        res = {k["id"]: M.compare(p, k) for k in known for p in g["p"][:6] if M.compare(p, k)}
        srcs = sorted({q["src"] for q in g["x"]}); links = []
        for q in xs:
            if q["link"] and q["link"] not in links: links.append(q["link"])
        c = {"key": C.key_of(x["title"], x["start"]), "title": x["title"], "start": x["start"], "end": x["end"], "country": next((q["country"] for q in xs if q["country"]), ""), "region": next((q["region"] for q in xs if q["region"]), ""),
             "series": sorted(set().union(*[p["b"] for p in g["p"]])), "sources": srcs, "links": links[:4], "official": any(q["role"] == "official" for q in xs), "days": (M.d(x["end"]) - M.d(x["start"])).days + 1}
        if "known" in res.values(): n_known += 1; continue
        c["first"] = seen.setdefault(c["key"], str(today)); dec = decided.get(c["key"])
        if dec and not (dec.get("do") == "later" and dec.get("until", "") <= str(today)): continue
        if "moved" in res.values(): c["ours"] = [i for i, r in res.items() if r == "moved"][:3]; moved.append(c); continue
        c["tier"] = 0 if c["region"] == "KR" else 1 if c["region"] == "AS" else 2 if set(c["series"]) else 3
        if c["days"] == 1 and c["tier"] > 0 and not c["official"]: c["tier"] = 3
        (local if c["tier"] == 3 else cand).append(c)
    cand.sort(key=lambda c: (c["tier"], -len(c["sources"]), c["start"])); local.sort(key=lambda c: (c["start"], c["title"]))
    if not only:
        C.save("reports/candidates.json", {"at": str(C.now()), "known": n_known, "new": cand, "moved": moved, "local": local})
        C.save("reports/sources.json", {"at": str(C.now()), "pages": pages}); keep = {c["key"] for c in cand + moved + local}
        C.save("state/seen.json", {k: v for k, v in seen.items() if k in keep or v >= str(today - dt.timedelta(days=200))})
        # 새 소식: 대회를 알리는 글만 14일치
        ns = C.load("state/news.json", {}) or {}; fresh = []
        for x in news:
            t = x["title"] + " " + x.get("desc", ""); k = C.norm(x["link"]) if x["link"] else x["title"]
            if not NEWS_POKER.search(t) or not NEWS_OK.search(x["title"]) or NEWS_NO.search(x["title"]): continue
            ns.setdefault(k, str(today)); r = X.find_ranges(t, today)
            if ns[k] >= str(today - dt.timedelta(days=14)): fresh.append({"title": x["title"], "link": x["link"], "src": x["src"], "first": ns[k], "when": [str(r[0][0]), str(r[0][1])] if r else []})
        C.save("reports/news.json", {"at": str(C.now()), "items": fresh[:120]}); C.save("state/news.json", {k: v for k, v in ns.items() if v >= str(today - dt.timedelta(days=60))})
        # 사이트맵에서 처음 보는 주소
        ms = C.load("state/maps.json", {}) or {}; first = {x["src"] for x in maps if x["src"] not in ms}; nu = []
        for x in maps:
            m = ms.setdefault(x["src"], {})
            if x["link"] not in m: m[x["link"]] = "" if x["src"] in first else str(today)
            if m[x["link"]] >= str(today - dt.timedelta(days=14)) and m[x["link"]]: nu.append({"link": x["link"], "src": x["src"], "first": m[x["link"]]})
        C.save("reports/pages.json", {"at": str(C.now()), "items": nu[:200]}); C.save("state/maps.json", ms)
    print(f"후보 {len(cand)} · 날짜 바뀐 듯 {len(moved)} · 이미 있음 {n_known} · 지역 대회 {len(local)} · 새 소식 {len(news)}")
    if only:
        for c in moved + cand + local[:60]: print(" ", c["start"], c["end"], c["country"], "|", c["title"], "|", ",".join(c["series"]), "|", ",".join(c["sources"]), c["links"][:1], c.get("ours", ""))

if __name__ == "__main__": main()
