#!/usr/bin/env python3
"""들여다보기: explore.txt 에 적힌 주소를 열어 어떤 페이지인지, 대회가 읽히는지, 일정으로 가는 링크가 어디 있는지 적는다.
새 자료처를 등록하기 전에 쓴다. 페이지의 글은 옮기지 않고 이름, 날짜, 링크만 남긴다.
explore.txt 한 줄: 주소 [js|rss|sitemap] [find=찾을 말|찾을 말]   # 뒤는 설명. find 를 적으면 그 말 둘레의 짧은 토막도 적는다"""
import re
import common as C
import extract as X
from watch import HINT, Reader

def main():
    L = [l.split("#")[0].split() for l in open(C.path("explore.txt"), encoding="utf-8")] if __import__("os").path.exists(C.path("explore.txt")) else []; L = [l for l in L if l]; out = []
    with C.Browser() as br:
        R = Reader(br)
        for l in L[:120]:
            fd = next((x[5:] for x in l[1:] if x.startswith("find=")), ""); l = [x for x in l if not x.startswith("find=")]; u, how = l[0], l[1] if len(l) > 1 else "auto"; st = {"ok": False}
            if how in ("rss", "sitemap"):
                o = C.fetch(u) if C.allowed(u) else {"err": "로봇 금지"}; b = o.get("body") or ""; x = {"u": u, "st": o.get("st"), "why": o.get("err", ""), "final": o.get("final", "")}
                if how == "rss": r = X.from_rss(b); x["n"] = len(r); x["items"] = [i["title"][:80] for i in r[:6]]
                else: a, c = X.from_sitemap(b); x["n"] = len(c); x["subs"] = a[:30]; x["items"] = [i[0] for i in c[:8]]
                out.append(x); print(x["st"], x["n"], u, flush=True); continue
            try: items, (html, fin) = R.page(u, st, how, need=lambda i: len(i) >= 1)
            except Exception as e: out.append({"u": u, "why": f"프로그램 오류 {type(e).__name__}", "hit": [], "n": 0, "items": []}); continue
            A = X.anchors(html, fin) if html else []; ext = sorted({C.host(v) for _, v in A if C.domain(v) != C.domain(u)} - {""})
            tx = C.page_text(html)[1] if html and len(items) < 3 else ""; bits = [tx[max(0, m.start() - 45):m.end() + 35] for m in list(X.QUICK.finditer(tx))[:400:max(1, len(X.QUICK.findall(tx)) // 14 or 1)]][:14]
            hit = []
            if fd and html:
                t2 = C.page_text(html)[1]; last = -200
                for m in re.finditer(fd.replace("_", " "), t2, re.I):
                    if m.start() - last < 110: continue
                    last = m.start(); hit.append(t2[max(0, m.start() - 60):m.end() + 90])
                    if len(hit) >= 9: break
            out.append({"u": u, "hit": hit, "bits": bits, "st": st.get("st"), "ok": st["ok"], "why": st.get("why", ""), "by": st.get("by"), "final": fin, "title": st.get("title", ""), "text": st.get("text"), "n": len(items), "items": [[i["title"][:70], i["start"], i["end"], i["country"], i["link"][:140]] for i in items[:25]],
                        "hints": [[t[:50], v[:150]] for t, v in A if HINT.search(t + " " + v) and C.domain(v) == C.domain(u)][:25], "ext": ext[:25]}); print(st.get("st"), len(items), u, st.get("why", ""), flush=True)
    C.save("reports/explore.json", {"at": str(C.now()), "pages": out})

if __name__ == "__main__": main()
