#!/usr/bin/env python3
"""후보마다 확인할 거리를 미리 모은다: 그 대회를 적은 페이지를 열어 기간·장소·참가비·보장 상금이 적힌 짧은 토막만 reports/facts.json 에 적는다.
사람(또는 매일 작업)이 후보를 확인할 때 쓰는 참고 자료이고, 그대로 올리지 않는다. 결정이 끝난 후보의 토막은 지운다.
쓰기: python3 tools/facts.py [후보 수=70]"""
import re
import sys

import common as C
import extract as X
import match as M

CUR = r"(?:KRW|USD|TWD|NT\$|NTD|US\$|HK\$|HKD|A\$|AUD|CA\$|CAD|EUR|GBP|JPY|PHP|VND|CNY|RMB|MYR|RM|LKR|INR|THB|DH|[$€£¥₩₱₫₹])"
NUM = r"\d[\d.,]*(?:\s?(?:million|billion|mil|bn|[MBK]\b|억|만))*"
MONEY = re.compile(rf"{CUR}\s?{NUM}|{NUM}\s?(?:{CUR}|원|円|元|달러|유로)|\d+(?:\.\d+)?\s?억(?:\s?\d+\s?만)?", re.I)
KEY = re.compile(r"main event|guarantee|\bgtd\b|buy[- ]?in|prize pool|메인|총상금|보장|개런티|참가비|바이인|상금|メイン|保証|参加費|エントリー|主賽|買入|保證|保底", re.I)
VEN = re.compile(r"(?:venue|location|장소|会場|場所|地點|地点)\s*[:：|]?\s*([^|:：]{4,70})", re.I)
VEN2 = re.compile(r"(?:\b[A-Z][\w'&.-]+\s){1,4}(?:Casino|Resort|Hotel|Arena|Club|Space|Center|Centre|Hall|Convention|World|Paradise City)\b(?:\s(?:&|and)\s[A-Z]\w+)?")
SKIP = re.compile(r"bonus|cookie|newsletter|promo code|rakeback|가입|쿠폰|deposit|sign[- ]?up", re.I)

def bits(text, name):
    """참가비·상금 토막: 돈 표시와 핵심 낱말이 가까이 있는 곳만, 110자씩"""
    out, used = [], []
    for m in MONEY.finditer(text):
        a, b = max(0, m.start() - 70), min(len(text), m.end() + 40); s = text[a:b]
        if not KEY.search(s) or SKIP.search(s) or any(not (b <= p or a >= q) for p, q in used): continue
        used.append((a, b)); out.append((("main event" in s.lower() or "메인" in s) * 2 + bool(re.search(r"guarante|gtd|총상금|보장|保証|保證", s, re.I)), a, C.clean(s, 112)))
    out.sort(key=lambda x: (-x[0], x[1])); return [s for *_, s in sorted(out[:7], key=lambda x: x[1])]

def main():
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 70; R = C.load("reports/candidates.json", {}) or {}; F = C.load("reports/facts.json", {}) or {}; F = F.get("facts", {}); L = [c for c in R.get("moved", []) + R.get("new", [])][:lim]; out = {}
    for c in L:
        old = F.get(c["key"]); links = [u for u in c["links"] if C.domain(u) not in ("go.link",)][:3]
        if old and old.get("links") == links and old.get("at", "") >= str(C.today() - __import__("datetime").timedelta(days=6)): out[c["key"]] = old; continue
        rows = []
        for u in links:
            if not C.allowed(u): continue
            o = C.fetch(u, tries=2)
            if o.get("err") or (o.get("st") or 0) >= 400 or not o.get("body"): continue
            sp = X.soup(o["body"]); [t.decompose() for t in sp(["header", "nav", "footer", "aside"])]; title, text = C.page_text(str(sp))      # 메뉴와 옆 목록은 빼고 본문만
            if C.is_challenge(o, title, text): continue
            i = text.lower().find(c["title"].lower()[:18]); body = text if len(text) < 9000 or i < 0 else text[max(0, i - 200):i + 9000]      # 모음 페이지면 그 대회가 적힌 곳만
            vs = [C.clean(v, 70) for v in VEN.findall(body)[:2]] + [C.clean(m.group(0), 60) for m in VEN2.finditer(body[:5000])]; seen = []
            for v in vs:
                if v and v.lower() not in [s.lower() for s in seen]: seen.append(v)
            rs = [f"{a}~{b}" for a, b, *_ in X.ranges(body[:6000], C.today(), None) if (b - a).days >= 1][:4]
            rows.append({"u": u, "title": title[:110], "when": rs, "venue": seen[:4], "money": bits(body, c["title"])})
        out[c["key"]] = {"at": str(C.today()), "links": links, "pages": rows}
    C.save("reports/facts.json", {"at": str(C.now()), "facts": out}); print(f"확인 거리: 후보 {len(out)}건")

if __name__ == "__main__": main()
