#!/usr/bin/env python3
"""확실한 것은 사람을 기다리지 않고 싣는다. 찾기(watch.py)가 모은 후보 가운데 아래를 모두 만족하는 것만 state/auto.json 에 적고, 관문이 확인을 마친 목록(incoming/)에 보태서 올린다.
- 새 대회: 그 시리즈를 여는 주최사의 공식 사이트에 적혀 있고, 이틀에 걸쳐 같은 날짜로 읽혔거나 다른 자료처의 날짜와 맞는다. 국내 대회는 전에 주최사를 확인해 둔 시리즈만
- 날짜: 날짜 미정이던 우리 대회의 날짜가 공식 일정에 나왔거나, 공식 일정의 날짜가 바뀌고 옛 날짜는 사라졌다
- 취소: 공식 일정에 취소 표시가 이틀째 붙어 있다. 이레 넘게 공식 일정에서 안 보이는 대회에는 '확인하세요'라고 덧붙인다
애매하면 싣지 않고 후보로 남긴다. 확인을 마친 목록에 같은 대회가 들어오면 그쪽을 쓰고, 공식 일정에서 사흘 동안 안 보이면 도로 뺀다."""
import datetime as dt
import re
import unicodedata
from collections import Counter

import common as C
import detail
import match as M
import names as N
import places as P

DAY_MAX, SRC_MAX = 12, 6                                             # 하루에 새로 싣는 수. 한 곳에서 한꺼번에 쏟아지면 사이트가 바뀐 것일 수 있어 멈춘다
NOTE = "주최사 공식 일정에서 찾아 자동으로 실은 대회입니다. 참가비와 상금은 아직 확인하지 못했습니다."
CASINO = "국내 카지노는 대부분 외국인 전용입니다. 한국 국적자는 참가 자격을 주최사에 먼저 확인하세요."
PRELIM = "공식 페이지에 적힌 기간을 그대로 옮긴 것이라 온라인 예선 기간이 함께 들어 있을 수 있습니다."
TRUST = ("scope", "bizVerified", "bizName", "noCashout", "heldCount", "payout")

def owners(S):
    """자료처마다 그곳이 직접 여는 시리즈: sources.json 에 적은 시리즈와, 공식 주소가 그 사이트인 시리즈"""
    out = {}
    for x in C.load("sources.json", []) or []:
        if x.get("role") != "official" or x.get("low"): continue
        d = {C.domain(w["u"]) for w in x.get("watch", [])}
        out[x["id"]] = ({x["series"]} if x.get("series") else set()) | {s["id"] for s in S.values() if d & ({C.domain(s[k]) for k in ("official", "schedule") if s.get(k)} | set(s.get("domains", [])))}
    return out

def whose(b, own, S):
    """이 줄이 그 주최사의 어느 시리즈인가. 같은 장소에서 열리는 남의 대회면 빈 글"""
    o = own.get(b["src"]) or set(); br = M.brand(b["t"]); hit = [i for i in br if i in o]
    if hit: return hit[0]
    i = b["ser"] if b["ser"] in o else next(iter(o)) if len(o) == 1 else ""
    return i if i and (not br or any(re.search(N.word(a), b["t"], re.I) for a in S[i].get("abbr", []))) else ""

def bare(t, ser):
    """시리즈 이름을 뺀 나머지. 'Battle of Malta Barcelona' 의 몰타처럼 이름에 든 지명에 속지 않게 한다"""
    for a in sorted({ser["name"], *ser.get("abbr", []), *ser.get("aliases", [])}, key=len, reverse=True): t = re.sub(N.word(a), " ", t, flags=re.I)
    return t

def official(c, own, S):
    """공식 사이트에서 읽은 줄만 추려 (시리즈, 시작, 끝, 줄들). 없거나 날짜가 엇갈리면 까닭을 글로 돌려준다"""
    L = [(whose(b, own, S), b) for b in c.get("by", []) if b["role"] == "official" and not b["low"] and not b.get("old")]; L = [x for x in L if x[0]]
    if not L: return "주최사 공식 일정에는 없음"
    sid = Counter(i for i, _ in L).most_common(1)[0][0]; L = [b for i, b in L if i == sid]; cnt = Counter((b["s"], b["e"]) for b in L).most_common()
    top = [k for k, n in cnt if n == cnt[0][1]]
    if len(top) > 1 and (len({s for s, _ in top}) > 1 or (M.d(max(e for _, e in top)) - M.d(min(e for _, e in top))).days > 1): return "공식 사이트 안에서도 날짜가 엇갈림"
    s, e = min(top, key=lambda k: k[1]); return sid, s, e, [b for b in L if b["s"] == s]

def twice(c, s, e, L, today):
    """이틀에 걸쳐 보였거나, 다른 자료처도 같은 날짜로 적었나"""
    if (M.d(c.get("first")) or today) < today: return True
    mine = {b["src"] for b in L}; return any(b["src"] not in mine and not b.get("old") and abs((M.d(b["s"]) - M.d(s)).days) <= 1 and abs((M.d(b["e"]) - M.d(e)).days) <= 2 for b in c["by"])

def link(L, bad):
    V = [b["u"] for b in L if str(b["u"]).startswith("https://") and not bad(b["u"]) and not re.search(r"\.(?:pdf|jpe?g|png|webp)(?:$|\?)", b["u"], re.I)]
    return min(V, key=lambda u: ({"event": 0, "schedule": 1, "home": 2}[C.kind(u)], len(u))) if V else ""

def record(c, own, S, ours, today, bad):
    """실어도 되는 후보면 대회 내용을, 아니면 까닭(글)을 돌려준다"""
    o = official(c, own, S)
    if isinstance(o, str): return o
    sid, s, e, L = o; ser = S[sid]; a, z = M.d(s), M.d(e)
    if not 1 <= (z - a).days <= 44: return "하루짜리이거나 기간이 너무 김"
    if z <= today: return "곧 끝남"
    if not twice(c, s, e, L, today): return "오늘 처음 보임. 내일 한 번 더 보고 싣는다"
    best = []; site = {x["id"]: P.where(x.get("where", "")) for x in C.load("sources.json", []) or []}
    for t, b in [(b["t"], b) for b in L] + [(N.from_slug(b["u"], ser), b) for b in L]:
        w = P.where(bare(t, ser)); w = w if w[0] else P.where(t) if P.where(t)[0] else site.get(b["src"], P.NUL) if site.get(b["src"], P.NUL)[1] in ("", b["c"], c.get("country")) else P.NUL
        nm, en, sl = N.make(t, ser, s, w[0], b["c"]) if t else ("", "", "")
        if nm: best.append((bool(P.where(t)[0]), t == b["t"], sum(x["t"] == b["t"] for x in L), -len(nm), nm, en, sl, w, t))
    if not best: return "공식 사이트의 글에서 대회 이름을 가려내지 못함"
    *_, nm, en, sl, spot, raw = max(best, key=lambda x: x[:4]); city = spot[0]; country = spot[1] or P.land(bare(raw, ser)) or next((k for k, _ in Counter(b["c"] for b in L if b["c"]).most_common()), "") or c.get("country", "")
    if not country: return "어느 나라인지 알 수 없음"
    u = link(L, bad)
    if not u: return "연결할 공식 주소가 없음"
    past = sorted((x for x in ours if x.get("series") == sid or sid in M.brand(M.names(x))), key=lambda x: x.get("start") or ""); home = ser.get("tour") == "KR" and country == "한국"; trust = {}
    if home:
        ok = [x for x in past if x.get("scope") == "kr" and x.get("bizVerified") is True]
        if not ok: return "국내 대회: 주최사를 먼저 확인해야 함"
        trust = {k: ok[-1][k] for k in TRUST if k in ok[-1]}
    out = {"name": nm, "en": en if en and en != nm else "", "series": sid, "tour": ser.get("tour", "ETC") if home or ser.get("tour") != "KR" else "ETC", "organizer": next((x["organizer"] for x in reversed(past) if x.get("organizer")), ser["name"]), "venue": "", "city": city, "country": country,
           "start": s, "end": e, "buyin": "", "prize": "", "entry": "", "url": u, "source": u, "sourceName": (ser.get("label") or ser["name"]) + " 공식", "checked": str(today), "korea": country == "한국", "note": NOTE + (" " + PRELIM if home else " " + CASINO if country == "한국" else ""), **trust}
    return {k: v for k, v in out.items() if v != "" or k in ("buyin", "prize", "entry")} | {"slug": sl}

def new_id(e, used):
    """확인을 마친 목록과 같은 꼴의 id: apt-taipei-2027, jopt-2027-tokyo-02"""
    t = unicodedata.normalize("NFKD", e.pop("slug")).encode("ascii", "ignore").decode().lower(); t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(re.sub(r"[\d-]", "", t)) < 4 and not t.startswith(e["series"]): t = e["series"] + ("-" + t if t else "")
    if not re.search(r"20\d\d", t): t += "-" + e["start"][:4]
    t = ("kr-" if e.get("scope") == "kr" and not t.startswith("kr-") else "") + t[:60].strip("-")
    return next((i for i in (t, t + "-" + e["start"][5:7]) if i not in used), t + "-" + e["start"][5:].replace("-", ""))

def update(R, A, ours, decided, src_ok, listed, today, bad=lambda u: False):
    """오늘의 후보 R 과 전에 실어 둔 것 A 로 새 자동 목록을 만든다 → {add, fix, held}"""
    S = {s["id"]: s for s in M.series()}; own = owners(S); td = str(today); add, fix, held, new = {}, {}, [], []; old = {i: (a, M.prep(a["e"])) for i, a in (A.get("add") or {}).items()}; by = {e["id"]: e for e in ours}; used = set(by) | set(old); names = {e["name"] for e in ours}
    for c in R.get("new", []) + [c for c in R.get("local", []) if c["days"] > 1]:
        if M.closed(c, decided, td): continue
        e = record(c, own, S, ours, today, bad)
        if isinstance(e, str):
            if c.get("tier", 3) < 3: held.append({"key": c["key"], "why": e})
            continue
        p = M.prep({k: v for k, v in e.items() if k != "slug"}); i = next((i for i, (a, q) in old.items() if i not in add and (M.compare(p, q) in ("known", "moved"))), None); src = next(b["src"] for b in c["by"] if b["role"] == "official")
        if i is None: new.append((c, e, src)); continue
        e.pop("slug"); add[i] = {**old[i][0], "e": {**e, "id": i, "name": old[i][0]["e"]["name"]}, "seen": td, "key": c["key"]}
    cnt = Counter(s for *_, s in new); new.sort(key=lambda x: x[1]["start"])
    for c, e, s in new:
        if cnt[s] > SRC_MAX or len(new) > DAY_MAX: held.append({"key": c["key"], "why": f"한꺼번에 너무 많이 나와 싣지 않음({s} {cnt[s]}건, 모두 {len(new)}건)"}); continue
        if any(M.compare(M.prep(e), M.prep(a["e"])) == "known" for a in add.values()): continue
        i = new_id(e, used); used.add(i)
        if e["name"] in names or any(a["e"]["name"] == e["name"] for a in add.values()): e["name"] += f" ({int(e['start'][5:7])}월)"
        add[i] = {"e": {**e, "id": i}, "key": c["key"], "src": s, "first": td, "seen": td}
    for i, (a, p) in old.items():                                       # 오늘 안 보인 것: 그 사이트가 안 읽혔으면 두고, 잘 읽혔는데 사흘째 없으면 뺀다
        if i in add or i in by or a["e"]["end"] < td or M.closed({"key": a["key"], "title": a["e"].get("en") or a["e"]["name"], "start": a["e"]["start"]}, decided, td) or any(M.compare(p, M.prep(k)) == "known" for k in ours): continue
        if not (a["src"] in src_ok and a["seen"] <= str(today - dt.timedelta(days=3))): add[i] = a
    for c in R.get("moved", []):
        o = official(c, own, S)
        if isinstance(o, str) or len(c.get("ours", [])) != 1 or M.closed(c, decided, td): continue
        i = c["ours"][0]; e = by.get(i); sid, s, z, L = o
        if not e or (e.get("series") or sid) != sid or not twice(c, s, z, L, today) or not 1 <= (M.d(z) - M.d(s)).days <= 44: held.append({"key": c["key"], "why": "날짜가 바뀐 듯하나 확실하지 않음"}); continue
        li = listed.get(i) or {}
        if e.get("start") and any(li.get(b["src"]) == td for b in L): continue                # 옛 날짜도 그대로 적혀 있으면 다른 회차다
        if e.get("start") and not (M.pages(e) & set().union(*(M.pages({"url": b["u"]}) for b in L)) or any(b["src"] in li for b in L)): held.append({"key": c["key"], "why": "옛 날짜를 이 사이트에서 본 적이 없어 바뀐 것인지 확실하지 않음"}); continue
        hint = re.search(r"(\d{1,2})월 예정", e["name"])
        if not e.get("start") and not (hint and abs((int(s[5:7]) - int(hint[1]) + 6) % 12 - 6) <= 1): held.append({"key": c["key"], "why": "날짜 미정이던 대회의 날짜로 보이나 확실하지 않음"}); continue      # 이름에 'N월 예정'이 있고 그 달과 맞을 때만
        want = P.where(bare(L[0]["t"], S[sid]))[0]
        if want and e.get("city") and want not in e["city"]: held.append({"key": c["key"], "why": "도시가 달라 다른 대회로 보임"}); continue
        u = link(L, bad); was = [e.get("start", ""), e.get("end", "")]
        fix[i] = {"was": was, "set": {"start": s, "end": z, "name": re.sub(r"\s*\(\d{1,2}월 예정\)", "", e["name"]), "checked": td, **({"source": u, "sourceName": (S[sid].get("label") or S[sid]["name"]) + " 공식"} if u else {}), **({"url": u} if u and not e.get("url") else {})}, "why": "날짜가 나옴" if not was[0] else f"날짜가 바뀜({was[0]}~{was[1]})", "seen": td}
    for x in R.get("lost", []):
        e = by.get(x["id"])
        if not e or x["id"] in fix or "취소" in e["name"]: continue
        was = [e.get("start", ""), e.get("end", "")]; note = e.get("note", "")
        if x.get("why") and x.get("official") and (M.d(x.get("first")) or today) < today: fix[x["id"]] = {"was": was, "set": {"name": "[취소] " + e["name"], "note": f"주최사 일정에 취소로 표시되어 있습니다({td} 확인)."}, "why": "취소 표시", "seen": td}
        elif not x.get("why") and x["last"] <= str(today - dt.timedelta(days=7)) and x["src"] in own and (e.get("series") or "") in own[x["src"]] | {""}:
            fix[x["id"]] = {"was": was, "set": {"note": (note + " " if note else "") + "요즘 주최사 일정 목록에서 이 대회가 보이지 않습니다. 참가 전에 주최사에 확인하세요."}, "why": f"{x['last']} 뒤로 공식 일정에서 안 보임", "seen": td}
    return {"add": dict(sorted(add.items(), key=lambda t: t[1]["e"]["start"])), "fix": fix, "held": held}

def merged(evs, A=None, T=None):
    """확인을 마친 목록에 자동으로 찾은 것과 비어 있는 참가비·상금(detail.py)을 보탠다. 보탠 대회와 고친 대회에는 auto 를 표시해 관문이 한 번 더 살핀다"""
    A = A if A is not None else C.load("state/auto.json", {}) or {}; out = []; known = []
    for e in evs:
        f = (A.get("fix") or {}).get(e.get("id")); e = dict(e)
        if f and f["was"] == [e.get("start") or "", e.get("end") or ""]: e = {**e, **f["set"], "auto": "date" if "start" in f["set"] else "note", "raw": dict(e)}
        out.append(e); known.append(M.prep(e))
    ids = {e.get("id") for e in evs}
    for i, a in (A.get("add") or {}).items():
        p = M.prep(a["e"])
        if i not in ids and not any(M.compare(p, k) in ("known", "moved") for k in known): out.append({**a["e"], "auto": "new"})
    return detail.fill(out, T)

def main():
    today = C.today(); R = C.load("reports/candidates.json", {}) or {}; A = C.load("state/auto.json", {}) or {}
    if str(R.get("at", ""))[:10] != str(today): print("오늘 찾기가 돌지 않아 자동 목록을 그대로 둠"); return
    from publish import registry
    OK, NO = registry(); bad = lambda u: C.domain(u) not in OK or C.domain(u) in NO or C.host(u) in NO
    ours = (C.load("incoming/events.json") or {"events": []})["events"]; ok = {p["id"] for p in (C.load("reports/sources.json", {}) or {}).get("pages", []) if p.get("ok") and p.get("n")}
    r = update(R, A, ours, C.load("decisions.json", {}) or {}, ok, C.load("state/listed.json", {}) or {}, today, bad)
    C.save("state/auto.json", {"at": str(C.now()), **r}); print(f"자동으로 실을 대회 {len(r['add'])} · 고칠 것 {len(r['fix'])} · 확인이 더 필요한 후보 {len(r['held'])}")
    for i, a in r["add"].items(): print("  +", i, a["e"]["name"], a["e"]["start"], a["e"]["end"], a["e"]["country"], a["e"]["url"])
    for i, f in r["fix"].items(): print("  ~", i, f["why"], f["set"].get("start", ""), f["set"].get("end", ""))
    for h in r["held"]: print("  ?", h["key"], h["why"])

if __name__ == "__main__": main()
