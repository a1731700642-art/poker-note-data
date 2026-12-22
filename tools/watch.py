#!/usr/bin/env python3
"""대회 찾기: 감시 목록(sources.json)의 사이트를 돌며 우리 일정에 없는 대회와 날짜가 달라진 대회를 찾아 reports/ 에 적는다.
여기서 찾은 것은 '후보'일 뿐이다. 앱에 올리는 것은 주최사 자료로 하나씩 확인한 뒤에만 한다.

읽는 방법(watch 의 how)
  auto    글로 읽고, 대회가 안 나오면 진짜 화면으로 한 번 더 읽는다(기본)
  js      처음부터 진짜 화면으로 읽는다
  rss     새 소식 목록
  sitemap 사이트가 스스로 공개하는 주소 목록. 처음 보는 주소를 알려 주고, open 에 맞는 주소는 열어서 날짜를 읽는다
  pages   사이트맵에서 고른 모음 페이지(open)를 며칠에 나눠 돌아가며 읽는다. 시리즈마다 지난 대회와 다음 대회가 함께 적힌 페이지에 쓴다
  months  달마다 페이지가 따로 있는 달력. 주소의 {Y}/{M} 을 이번 달부터 next 달까지 바꿔 가며, 하루에 몇 장씩(max) 돌아가며 읽는다
  links   목록 페이지에서 대회 페이지로 가는 링크(only)를 모아 하나씩 열어 이름과 날짜를 읽는다. 주최사 사이트에 가장 정확하다
  posts   공지 게시판. 처음 보는 글 제목을 알려 준다
  probe   주소 끝 번호를 하나씩 올려 보며 새 대회 페이지가 생겼는지 본다
주소와 only, open 에는 {y}(올해)와 {y1}(내년)을 쓸 수 있다.
쓰기: python3 tools/watch.py [자료처 이름 일부 ...]"""
import datetime as dt
import re
import sys
from collections import Counter
from email.utils import parsedate_to_datetime

import common as C
import extract as X
import match as M
import names as N

NEWS_OK = re.compile(r"202[6-9]|schedule|dates?\b|announc|reveal|unveil|return|festival|series|championship|circuit|open\b|debut|launch|calendar|guarantee|일정|개최|대회|총상금|시즌|토너먼트|챔피언십|페스티벌|발표", re.I)
NEWS_POKER = re.compile(r"poker|hold'?em|wsop|wpt|\bept\b|\bapt\b|triton|홀덤|포커|바둑이|ポーカー|撲克|扑克", re.I)
NEWS_NO = re.compile(r"\bwins?\b|\bwon\b|takes down|crowned|final table|bad beat|hand of|strategy|bonus|free ?roll|promo|rake|우승|준우승|징역|검거|구속|불법 도박|단속", re.I)
POST_KW = re.compile(r"대회|시즌|시리즈|토너먼트|챔피언십|총상금|본선|개막|일정|마스터스|리그|투어|festival|tournament|series|championship|season|schedule|cup", re.I)
NOTPOKER = re.compile(r"backgammon|blackjack|baccarat|slot|바카라|블랙잭|バカラ|雀魂|麻雀", re.I)
HINT = re.compile(r"schedule|calendar|event|tournament|festival|series|tour|일정|대회|토너먼트|스케줄|スケジュール|大会", re.I)
SITE = re.compile(r"\s*[|\-–—:·]\s*(?:wsop\.com|world poker tour|asian poker tour|pokerstars[^|]*|european poker tour|official[^|]*|home)\s*$", re.I)

SOCIAL = {"facebook.com", "instagram.com", "x.com", "twitter.com", "youtube.com", "t.me", "tiktok.com"}

def next_year(z):
    try: return z.replace(year=z.year + 1)
    except ValueError: return z + dt.timedelta(days=365)      # 2월 29일

class Reader:
    def __init__(self, br): self.br, self.opened, self.hints = br, C.load("state/opened.json", {}) or {}, {}
    def page(self, u, st, how="auto", need=lambda items: bool(items), src=None, w=None):
        """한 페이지에서 대회를 뽑는다"""
        src, w = src or {}, w or {}; year, where, today = w.get("year"), w.get("where", src.get("where", "")), C.today(); items, tried, last = [], [], ("", u)
        a = C.allowed(u)
        if a is False: st["why"] = "사이트가 로봇의 읽기를 막아 두어 읽지 않음"; return items, last
        if a is None: st["why"] = "robots.txt 를 읽을 수 없어 오늘은 건너뜀"; return items, last
        def take(o, by):
            nonlocal items, last
            tried.append(by); b = o.get("body") or ""; st["st"] = o.get("st") or st.get("st")
            if o.get("err") or (o.get("st") or 0) >= 400 or not b: st["why"] = o.get("err") or f"응답 {o.get('st')}"; return
            title, text = C.page_text(b)
            if C.is_challenge(o, title, text): st["why"] = "사람 확인 화면이 나와 읽지 않음"; return
            yr = year if year != "title" else next((int(y) for y in re.findall(r"20[2-3]\d", title)), None)
            X.HEADS[0] = bool(w.get("heads")); got = X.from_html(b, o.get("final") or u, today, yr, where); X.HEADS[0] = False
            if len(got) >= len(items): items, last = got, (b, o.get("final") or u)
            st.update(ok=len(text) > 200, title=title[:80], text=max(len(text), st.get("text") or 0), why="")
        if how != "js": take(C.fetch(u), "글")
        if st.get("st") in (401, 403, 429) or "사람 확인" in st.get("why", ""): st["by"] = "+".join(tried); return items, last      # 막아 둔 곳을 다른 방법으로 뚫지 않는다
        if self.br is not None and (how == "js" or (how == "auto" and not need(items))): take(self.br.get(u), "화면")
        st["by"] = "+".join(tried); return items, last

    def event(self, u, src, w):
        """대회 하나만 다루는 공식 페이지: 이름은 제목에서, 기간은 페이지에서 가장 먼저 나오는(이틀 이상인) 기간으로"""
        st = {"ok": False}; items, (html, fin) = self.page(u, st, "js" if w.get("ojs") else "auto", need=lambda i: True, src=src, w=w); today = C.today()
        if not html: return None, st.get("why", "")
        s = X.soup(html); h = s.find("h1"); title, text = C.page_text(html); name = SITE.sub("", SITE.sub("", title)); h1 = C.clean(h.get_text(" ", strip=True), 120) if h else ""
        if len(name) < 6 and h1: name = h1
        ld = [i for i in items if M.toks(i["title"]) & M.toks(name) and (M.d(i["end"]) - M.d(i["start"])).days >= 2]
        yr = {int(y) for y in re.findall(r"(?<!\d)(20[2-3]\d)(?!\d)", name + " " + u)}; yr = yr.pop() if len(yr) == 1 else None
        rs = [r for r in X.find_ranges(text[:6000], today, None) if (r[1] - r[0]).days >= 2 and (yr is None or yr in (r[0].year, r[1].year))]
        if ld: a, b = M.d(ld[0]["start"]), M.d(ld[0]["end"])
        elif rs:
            at = [k for k in (text.lower().find(x[:40].lower()) for x in (h1, name) if len(x) > 5) if k >= 0]; at = min(at) if at else 0
            r = next((r for r in rs if r[2] >= at), rs[0]); a, b = r[0], r[1]
        else: return None, "날짜 없음"
        return X.item(name, a, b, fin, text[:300], "", w.get("where", src.get("where", ""))), ""

def by_slug(items, rx):
    """대회마다 고유한 주소가 있는 자료처: 주소 끝의 이름과 맞는 것만 남기고, 같은 주소는 하나로 합친다(장소·기사·통계 줄을 걸러 낸다)"""
    G = {}
    for i in items:
        m = re.match(rx, i["link"].split("#")[0].split("?")[0])
        if not m: continue
        want = {w for w in m[1].lower().split("-") if len(w) > 1 or w.isdigit()}; have = set(re.findall(r"[a-z0-9]+", i["title"].lower().replace("'", "")))
        if len(want & have) < max(1, 0.6 * len(want)): continue
        G.setdefault(m[0].rstrip("/"), []).append((len(have - want), len(i["title"]), i))
    out = []
    for u, L in G.items():
        L.sort(key=lambda x: x[:2]); i = dict(L[0][2]); i["title"] = re.sub(r"\s*\*[^*]*\*\s*", " ", i["title"]).strip(); i["link"] = u
        if not i["country"]: i["country"], i["region"] = next(((x["country"], x["region"]) for *_, x in L if x["country"]), ("", ""))
        out.append(i)
    return out

def open_each(R, src, w, urls, st):
    """대회 페이지들을 열어 날짜까지 읽는다. 한 번 본 것은 며칠(again) 뒤에 다시 보고, 하루에 여는 수(max)를 넘지 않는다"""
    today = C.today(); td = str(today); again = str(today - dt.timedelta(days=w.get("again", 5))); near = str(today + dt.timedelta(days=45))
    def due(v):
        o = R.opened.get(v); 
        if not o: return True
        it = o.get("item")
        if it and it["end"] < td: return o["at"] <= str(today - dt.timedelta(days=30))            # 끝난 대회는 한 달에 한 번
        return o["at"] <= again or bool(it and it["start"] <= near and o["at"] < str(today - dt.timedelta(days=1)))   # 곧 열리는 대회는 이틀마다
    L = sorted((v for v in urls if due(v)), key=lambda v: R.opened.get(v, {}).get("at", "")); cap = w.get("max", 25)
    for v in L[:cap]:
        it, why = R.event(v, src, w); R.opened[v] = {"at": td, "item": it, "why": why, "src": src["id"]}
    st["opened"] = min(len(L), cap); st["wait"] = max(0, len(L) - cap)
    return [R.opened[v]["item"] for v in urls if R.opened.get(v, {}).get("item")]

def round_pages(R, src, w, urls, st):
    """시리즈 모음 페이지들을 며칠에 나눠 읽고, 읽어 둔 것을 함께 돌려준다"""
    today = C.today(); td = str(today); again = str(today - dt.timedelta(days=w.get("again", 5))); key = lambda v: "page:" + v
    L = sorted((v for v in urls if R.opened.get(key(v), {}).get("at", "") <= again), key=lambda v: R.opened.get(key(v), {}).get("at", "")); cap = w.get("first", 80) if not any(key(v) in R.opened for v in urls) else w.get("max", 16)
    for v in L[:cap]:
        s2 = {"ok": False}; items, _ = R.page(v, s2, need=lambda i: True, src=src, w=w)
        if s2["ok"] or key(v) not in R.opened: R.opened[key(v)] = {"at": td, "ok": s2["ok"], "why": s2.get("why", ""), "items": [{k: x for k, x in i.items() if k != "ctx"} for i in items]}
    st["opened"] = min(len(L), cap); st["wait"] = max(0, len(L) - cap)
    return [{**i, "ctx": ""} for v in urls for i in R.opened.get(key(v), {}).get("items", [])]

def read(R, src, w):
    """감시 항목 하나 → (대회들, 새 소식, 주소·글 목록, 상태)"""
    u, how = w["u"], w.get("how", "auto"); st = {"u": u, "how": how, "ok": False, "n": 0}; today = C.today(); td = str(today)
    if how == "months":
        a = C.allowed(u)
        if not a: st["why"] = "사이트가 로봇의 읽기를 막아 둠" if a is False else "robots.txt 를 읽을 수 없음"; return [], [], [], st
        ym = [(today.year * 12 + today.month - 1 + n) for n in range(w.get("next", 14))]; urls = [u.replace("{Y}", str(m // 12)).replace("{M}", f"{m % 12 + 1:02d}") for m in ym]
        items = round_pages(R, src, {"again": 3, "max": 6, "first": 20, **w}, urls, st); st["n"] = len(items); st["ok"] = any(R.opened.get("page:" + v, {}).get("ok") for v in urls); st["why"] = "" if items else "달력이 읽히지 않음"; return items, [], [], st
    if how in ("rss", "sitemap", "pages"):
        a = C.allowed(u)
        if not a: st["why"] = "사이트가 로봇의 읽기를 막아 둠" if a is False else "robots.txt 를 읽을 수 없음"; return [], [], [], st
        o = C.fetch(u); st["st"] = o.get("st"); b = o.get("body") or ""
        if o.get("err") or (o.get("st") or 0) >= 400 or not b: st["why"] = o.get("err") or f"응답 {o.get('st')}"; return [], [], [], st
        if how == "rss": r = X.from_rss(b); st.update(ok=bool(r), n=len(r), why="" if r else "새 소식이 하나도 읽히지 않음"); return [], r, [], st
        subs, urls = X.from_sitemap(b)
        for s in [s for s in subs if re.search(w.get("sub", "."), s)][:w.get("subs", 8)]:
            if C.allowed(s): urls += X.from_sitemap((C.fetch(s).get("body") or ""))[1]
        urls = [x for x in urls if re.search(w.get("only", "."), x[0])]; st.update(ok=bool(urls), n=len(urls), why="" if urls else "주소가 하나도 읽히지 않음"); items = []
        if how == "pages": items = round_pages(R, src, w, sorted({x[0] for x in urls} | set(w.get("plus", []))), st); st["n"] = len(items); return items, [], [], st
        if w.get("open"):                                            # 대회 페이지로 보이는 주소는 열어서 날짜까지 읽는다. 한 번 본 것은 며칠 뒤에 다시 본다
            fresh = str(today - dt.timedelta(days=w.get("fresh", 45))); items = open_each(R, src, w, [x[0] for x in urls if re.search(w["open"], x[0]) or (w.get("byDate") and x[1] >= fresh)], st)
        return items, [], [{"link": a, "date": b, "t": ""} for a, b in urls], st
    if how == "links":
        _, (html, fin) = R.page(u, st, "js" if w.get("js") else "auto", need=(lambda i: False) if w.get("js") else (lambda i: True), src=src, w=w)
        V = []
        for t, v in (X.anchors(html, fin) if html else []):
            v = v.split("#")[0]
            if re.search(w["only"], v) and v not in V and not re.search(w.get("no", r"$^"), v): V.append(v)
        items = open_each(R, src, w, V[:w.get("top", 60)], st) if V else []; st["n"] = len(items); st["links"] = len(V); st["ok"] = bool(V)
        if not V: st["why"] = st.get("why") or "대회 페이지로 가는 링크를 찾지 못함"; st["hints"] = [[t[:60], v[:160]] for t, v in (X.anchors(html, fin) if html else []) if HINT.search(t + " " + v) and C.domain(v) == C.domain(u)][:14]
        elif not items: st["why"] = "대회 페이지는 있으나 날짜를 읽지 못함"
        return items, [], [], st
    if how == "probe":                                               # .../?series_id={n}
        k = u; mem = R.opened.setdefault("probe:" + k, {"n": w["from"]}); items, got = [], 0
        for n in range(max(w["from"], mem["n"] - w.get("back", 1)), mem["n"] + w.get("span", 4) + 1):
            v = u.replace("{n}", str(n)); it, why = R.event(v, src, w)
            if it: items.append(it); got = max(got, n)
        if got > mem["n"]: mem["n"] = got
        st.update(ok=bool(items), n=len(items), last=mem["n"], why="" if items else "번호를 바꿔 봐도 대회가 안 나옴"); return items, [], [], st
    items, (html, fin) = R.page(u, st, "auto" if how == "posts" else how, need=(lambda i: False) if how == "posts" and w.get("js") else (lambda i: True) if how == "posts" else lambda i: len(i) >= w.get("min", 1), src=src, w=w)
    if how == "posts":
        L = [(t, v) for t, v in (X.anchors(html, fin) if html else []) if (len(t) >= 6 or w.get("all")) and re.search(w.get("only", "."), v)]; st["n"] = len(L); st["ok"] = bool(L)
        if not L and not st.get("why"): st["why"] = "글 목록이 읽히지 않음"
        return [], [], [{"link": v, "t": t, "date": ""} for t, v in L if POST_KW.search(t) or (not t and POST_KW.search(v)) or w.get("all")], st
    st["n"] = len(items)
    if st["ok"] and not items:
        st["why"] = "열리지만 대회 날짜를 찾지 못함"
        if html: st["hints"] = [[t[:60], v[:160]] for t, v in X.anchors(html, fin) if HINT.search(t + " " + v) and C.domain(v) == C.domain(u)][:14]
    return items, [], [], st

def readied(raw):
    """견줄 모양으로 바꾼다. 여러 대회가 한 주소를 같이 쓰면 그 주소는 모음 페이지이므로 '같은 페이지면 같은 대회'라는 증거로 쓰지 않는다"""
    D = {}
    for x in raw: D.setdefault(C.norm(x["link"]) if x["link"] else "", set()).add(x["start"])
    many = {u for u, s in D.items() if len(s) > 2 or (len(s) == 2 and abs((M.d(max(s)) - M.d(min(s))).days) > 14)}; out = []
    for x in raw:
        p = M.prep({**x, "link": "" if not x["link"] or C.norm(x["link"]) in many else x["link"]})
        if x["ser"]: p["b"].add(x["ser"])
        out.append(p)
    return out

def sift(raw, ours, decided, seen, listed, today):
    """읽은 것을 같은 대회끼리 묶고 우리 일정과 견준다 → 새 후보(new), 날짜가 달라진 우리 대회(moved), 지역 대회(local), 취소 표시가 붙은 것(gone), 이미 있는 수(known), 읽은 것 전부(dump), 같은 대회로 보고 넘겼지만 이름이 다른 것(doubt)"""
    td = str(today); known = [M.prep(e) for e in ours]; big = {s["id"] for s in M.series() if s.get("big")}
    dup = {u for u, n in Counter(u for k in known for u in k["u"]).items() if n > 1}                           # 우리 대회 여럿이 같이 쓰는 주소는 모음 페이지다
    for k in known: k["u"] -= dup
    lim = today + dt.timedelta(days=560); groups = []; dump = []                                               # 앞으로 18개월 안의 것만
    L = []
    for x in raw:
        a, b = M.d(x["start"]), M.d(x["end"])
        if not a or not b: continue
        ty = {int(y) for y in re.findall(r"(?<!\d)(20[2-3]\d)(?!\d)", x["title"])}                             # 이름은 'JOPT 2028 #01' 인데 해가 안 적힌 12/30~1/10 을 올해로 읽은 경우
        if len(ty) == 1 and b.year + 1 in ty: a, b = next_year(a), next_year(b); x = {**x, "start": str(a), "end": str(b)}
        if b < today or a > lim or (b - a).days > 75: continue
        if C.domain(x["link"]) in SOCIAL and (len(x["title"]) > 60 or N.NOISE.search(x["title"])): continue       # 사이트에 붙어 나오는 SNS 글의 문장
        L.append(x)
    for x, p in zip(L, readied(L)):
        dump.append([x["src"], x["title"], x["start"], x["end"], x["country"], x["link"]]); hit = None
        for g in groups:                                                    # 가장 확실하게 맞는 묶음에 넣는다. 같은 나라에서 비슷한 때 열리는 같은 시리즈의 다른 대회와 섞이지 않게
            v, n = M.best(g["p"][:8], p)
            if v == "known" and n > (hit[0] if hit else 0) and (n == 2 or not any(M.clash(p, q) for q in g["p"][:8])): hit = (n, g)
            if n == 2 and hit: break
        hit = hit and hit[1]
        if hit: hit["p"].append(p); hit["x"].append(x)
        else: groups.append({"p": [p], "x": [x]})
    cand, moved, n_known, local, gone, doubt = [], [], 0, [], [], []
    rank = {"official": 0, "list": 1, "media": 2}
    still = {}                                                               # 우리 대회 → 지금 날짜 그대로 적어 둔 자료처들
    for g in groups:
        g["m"] = {k["id"]: r for k in known for r in [M.best(g["p"][:8], k)] if r[0]}
        for i, (v, _) in g["m"].items():
            if v == "known": still.setdefault(i, set()).update(q["src"] for q in g["x"] if not q.get("old"))
    for g in groups:
        xs = sorted(g["x"], key=lambda x: (rank.get(x["role"], 3), -len(M.toks(x["title"])), -len(x["title"]))); x = xs[0]
        res, sure = {}, 0
        for i, (v, n) in g["m"].items():
            if v == "moved" and still.get(i, set()) & {q["src"] for q in g["x"]}: continue                    # 옛 날짜도 그대로 적혀 있으면 날짜가 바뀐 것이 아니라 다른 회차다
            res[i] = v; sure = max(sure, n) if v == "known" else sure
        srcs = sorted({q["src"] for q in g["x"]}); links = []
        for q in xs:
            if q["link"] and q["link"] not in links: links.append(q["link"])
        for i, r in res.items():
            if r == "known":
                for q in g["x"]:
                    if not q.get("old"): listed.setdefault(i, {})[q["src"]] = td
        if any(re.search(r"cancel|취소", q["title"], re.I) for q in g["x"]):                                  # '취소' 표시가 붙은 것: 우리 일정에 있으면 알리고, 없으면 버린다
            of = any(q["role"] == "official" and re.search(r"cancel|취소", q["title"], re.I) for q in g["x"])
            gone += [{"id": i, "src": ", ".join(srcs), "last": td, "why": "취소 표시", "official": of, "first": seen.setdefault("gone:" + i, td)} for i, r in res.items() if r == "known"]; continue
        if NOTPOKER.search(x["title"]): continue
        c = {"key": C.key_of(x["title"], x["start"]), "title": x["title"], "start": x["start"], "end": x["end"], "country": next((q["country"] for q in xs if q["country"]), ""), "region": next((q["region"] for q in xs if q["region"]), ""),
             "series": sorted(set().union(*[p["b"] for p in g["p"]])), "sources": srcs, "links": links[:4], "official": any(q["role"] == "official" for q in xs), "days": (M.d(x["end"]) - M.d(x["start"])).days + 1}
        if "known" in res.values():
            n_known += 1; q = max(g["p"][:8], key=lambda p: len(p["x"]) + len(p["ci"]))
            if sure < 2 and (q["x"] or q["ci"]) and N.good(N.tidy(c["title"]), {}, []) and not M.verdict(c, decided): doubt.append({**{k: c[k] for k in ("key", "title", "start", "end", "country", "sources", "links")}, "ours": [i for i, r in res.items() if r == "known"][:3]})      # 시리즈와 날짜만 맞고 이름은 다르다
            continue
        ks = {C.key_of(q["title"], q["start"]) for q in xs}; c["first"] = min(seen.get(k) or td for k in ks)      # 자료처마다 이름이 달라도 처음 본 날은 하나로 센다
        for k in ks: seen[k] = c["first"]
        c["by"] = [{"src": q["src"], "role": q["role"], "ser": q["ser"], "low": q["low"], "t": q["title"], "s": q["start"], "e": q["end"], "c": q["country"], "u": q["link"], **({"old": True} if q.get("old") else {})} for q in xs[:10]]
        if M.closed(c, decided, td): continue
        if "moved" in res.values(): c["ours"] = [i for i, r in res.items() if r == "moved"][:3]; moved.append(c); continue
        # 0 한국, 1 아시아·태평양, 2 그 밖의 이름난 투어와 공식 사이트에서 본 아는 시리즈, 3 지역 대회. 3 이라도 보장 상금이 크면 detail.py 가 2 로 올린다
        c["tier"] = 0 if c["region"] == "KR" else 1 if c["region"] == "AS" else 2 if set(c["series"]) & big or (c["official"] and c["series"]) else 3
        if any(q.get("low") for q in xs) and c["region"] not in ("KR", "AS"): c["tier"] = 3                          # 지역 대회가 많은 곳에서만 보인 것
        if M.d(c["end"]) <= today + dt.timedelta(days=1): c["tier"] = 3                                              # 거의 끝난 대회
        if c["days"] == 1 and c["tier"] > 0: c["tier"] = 3                       # 해외의 하루짜리는 큰 대회 안의 한 경기인 경우가 대부분이다
        (local if c["tier"] == 3 else cand).append(c)
    cand.sort(key=lambda c: (c["tier"], -len(c["sources"]), c["start"])); local.sort(key=lambda c: (c["start"], c["title"]))
    return {"new": cand, "moved": moved, "local": local, "gone": gone, "known": n_known, "dump": dump, "doubt": doubt}

def main():
    only = [a.lower() for a in sys.argv[1:]]; today = C.today(); td = str(today); src = [s for s in C.load("sources.json", []) if not only or any(a in s["id"] for a in only)]
    ours = (C.load("incoming/events.json") or C.load("events.json") or {"events": []})["events"]
    seen, decided = C.load("state/seen.json", {}) or {}, C.load("decisions.json", {}) or {}
    health0 = {h["u"]: h for h in (C.load("reports/sources.json", {}) or {}).get("pages", [])}
    pages, raw, news, maps = [], [], [], []
    with C.Browser() as br:
        R = Reader(br)
        for s in src:
            for w in s.get("watch", []):
                w = {k: v.replace("{y1}", str(today.year + 1)).replace("{y}", str(today.year)) if isinstance(v, str) else v for k, v in w.items()}      # {y} 올해, {y1} 내년
                old = health0.get(w["u"], {})
                if w.get("off"): continue
                try:
                    items, ns, ms, st = read(R, s, w)
                    if w.get("slug"): items = by_slug(items, w["slug"]); st["n"] = len(items)
                except Exception as e: items, ns, ms, st = [], [], [], {"u": w["u"], "how": w.get("how", "auto"), "ok": False, "n": 0, "why": f"프로그램 오류 {type(e).__name__}: {str(e)[:80]}"}
                st.update(id=s["id"], role=s.get("role", ""), checked=td)
                st["lastOk"] = td if st["ok"] and st["n"] else old.get("lastOk", ""); st["best"] = max(st["n"], int(old.get("best", 0) * 0.98))
                if st["ok"] and old.get("best", 0) >= 5 and st["n"] == 0: st["why"] = "전에는 읽혔는데 이제 하나도 안 읽힘(사이트가 바뀐 듯)"; st["ok"] = False
                pages.append(st); print(("  " if st["ok"] else "! ") + s["id"], st["n"], st.get("why", ""), w["u"], flush=True)
                for x in items: raw.append({**x, "src": s["id"], "role": s.get("role", ""), "ser": s.get("series", ""), "low": bool(s.get("low"))})
                for x in ns: news.append({**x, "src": s["id"]})
                for x in ms: maps.append({**x, "src": s["id"], "kw": bool(w.get("tell", True))})
        C.save("state/opened.json", {k: v for k, v in R.opened.items() if k.startswith(("probe:", "page:")) or v.get("at", "") >= str(today - dt.timedelta(days=120))})
    # 오늘 안 열린 자료처: 지난번에 읽어 둔 것을 이레까지 이어서 쓴다. 하루 멈췄다고 후보가 사라지지 않게 하려는 것이고, '오늘 보였다'로 치지는 않는다
    bad = {p["id"] for p in pages if not p["ok"] and p.get("lastOk", "") >= str(today - dt.timedelta(days=7))}; have = {(x["src"], x["title"], x["start"]) for x in raw}; info = {s["id"]: s for s in src}
    for i, t, a, b, co, u in C.load("state/items.json", []) or []:
        if i in bad and (i, t, a) not in have: raw.append({"title": t, "start": a, "end": b, "country": co, "region": next((g for n, g, _ in C.PLACES if n == co), ""), "link": u, "src": i, "role": info[i].get("role", ""), "ser": info[i].get("series", ""), "low": bool(info[i].get("low")), "old": True})
    listed = C.load("state/listed.json", {}) or {}; r = sift(raw, ours, decided, seen, listed, today); cand, moved, local, gone, n_known, dump = (r[k] for k in ("new", "moved", "local", "gone", "known", "dump"))
    # 전에는 주최사 일정에 있었는데 사흘 넘게 안 보이는 우리 대회(취소·연기 의심). 그 자료처가 오늘 잘 읽힌 경우만
    good = {p["id"] for p in pages if p["ok"] and p["n"]}; off = {s["id"] for s in src if s.get("role") == "official"}; lost = [x for x in gone if "취소" not in next((e.get("name", "") + e.get("note", "") for e in ours if e["id"] == x["id"]), "")]
    for e in ours:
        if not e.get("end") or e["end"] < td: listed.pop(e["id"], None); continue
        for sid, day in (listed.get(e["id"]) or {}).items():
            if sid in off and sid in good and day <= str(today - dt.timedelta(days=3)): lost.append({"id": e["id"], "src": sid, "last": day})
    if only:
        for c in moved + cand + local[:80]: print(" ", c["start"], c["end"], c["country"], "|", c["title"], "|", ",".join(c["series"]), "|", ",".join(c["sources"]), c["links"][:1], c.get("ours", ""))
        return
    C.save("reports/candidates.json", {"at": str(C.now()), "known": n_known, "new": cand, "moved": moved, "lost": lost, "local": local, "doubt": r["doubt"]})
    C.save("reports/sources.json", {"at": str(C.now()), "pages": pages}); keep = {c["key"] for c in cand + moved + local}
    C.save("state/seen.json", {k: v for k, v in seen.items() if k in keep or v >= str(today - dt.timedelta(days=200))}); C.save("state/listed.json", listed); C.save("state/items.json", sorted(dump, key=lambda x: (x[2], x[1])))
    # 새 소식: 대회를 알리는 글만 14일치
    ns, fresh = C.load("state/news.json", {}) or {}, []; told = set()
    for x in news:
        tk = re.sub(r"\W+", "", x["title"].lower())[:60]
        if tk in told: continue
        told.add(tk)
        t = x["title"] + " " + x.get("desc", ""); k = C.norm(x["link"]) if x["link"] else x["title"]
        try:                                                                 # 두 달 넘은 글은 새 소식이 아니다
            if parsedate_to_datetime(x.get("date", "")).date() < today - dt.timedelta(days=60): continue
        except (TypeError, ValueError, IndexError): pass
        if not NEWS_POKER.search(t) or not NEWS_OK.search(x["title"]) or NEWS_NO.search(x["title"]): continue
        ns.setdefault(k, td); r = X.find_ranges(t, today)
        if ns[k] >= str(today - dt.timedelta(days=14)): fresh.append({"title": x["title"], "link": x["link"], "src": x["src"], "first": ns[k], "when": [str(r[0][0]), str(r[0][1])] if r else []})
    C.save("reports/news.json", {"at": str(C.now()), "items": sorted(fresh, key=lambda x: x["first"], reverse=True)[:150]}); C.save("state/news.json", {k: v for k, v in ns.items() if v >= str(today - dt.timedelta(days=60))})
    # 처음 보는 주소와 공지 글. 그 자료처를 처음 읽은 날의 것은 '새 것'으로 치지 않는다
    ms, nu = C.load("state/maps.json", {}) or {}, []; first = {x["src"] for x in maps if x["src"] not in ms}
    for x in maps:
        m = ms.setdefault(x["src"], {}); k = x["link"] + (" " + x["t"] if x["t"] else "")
        if k not in m: m[k] = "" if x["src"] in first else td
        if x["kw"] and m[k] and m[k] >= str(today - dt.timedelta(days=14)): nu.append({"link": x["link"], "title": x["t"], "src": x["src"], "first": m[k]})
    C.save("reports/pages.json", {"at": str(C.now()), "items": sorted(nu, key=lambda x: x["first"], reverse=True)[:200]}); C.save("state/maps.json", ms)
    print(f"후보 {len(cand)} · 날짜 바뀐 듯 {len(moved)} · 공식 일정에서 사라짐 {len(lost)} · 이미 있음 {n_known} · 지역 대회 {len(local)} · 새 소식 {len(fresh)} · 새 페이지 {len(nu)}")

if __name__ == "__main__": main()
