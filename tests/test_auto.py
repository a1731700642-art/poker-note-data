"""자동 등록 시험: 확실한 대회만 스스로 싣고, 애매한 것은 남겨 두는지 가짜 자료로 확인한다(인터넷을 쓰지 않는다)"""
import datetime as dt, os, shutil, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, os.path.join(R, "tools"))
import common as C
REAL = C.load("series.json")
tmp = tempfile.mkdtemp(); C.ROOT = tmp; bad = 0; T = C.today(); D = lambda n: str(T + dt.timedelta(days=n)); TD, YD = D(0), D(-1); Y = lambda n: D(n)[:4]
C.save("series.json", REAL)
C.save("sources.json", [{"id": "apt", "role": "official", "series": "apt", "watch": [{"u": "https://www.theasianpokertour.com/series"}]}, {"id": "jopt", "role": "official", "series": "jopt", "where": "Japan", "watch": [{"u": "https://japanopenpoker.com/events/"}]}, {"id": "merit", "role": "official", "series": "merit", "where": "Cyprus", "watch": [{"u": "https://meritpoker.com/tournament-calendar/"}]},
  {"id": "wpl", "role": "official", "series": "wpl", "where": "Seoul, Korea", "watch": [{"u": "https://wpl.winjoygame.com/News"}]}, {"id": "kpc", "role": "official", "series": "kpc", "where": "Jeju, Korea", "watch": [{"u": "https://www.kpcpoker.com/"}]}, {"id": "wsop", "role": "official", "series": "wsop", "watch": [{"u": "https://www.wsop.com/schedule/"}]}, {"id": "list", "role": "list", "watch": [{"u": "https://list.example.com/"}]}])
C.save("domains.json", {"ok": {"wsop.com": "", "winjoygame.com": ""}, "no": {}})
import auto as A
import links as L
import match as M
import publish as P
import watch as W
def chk(n, c, x=""):
    global bad
    if not c: bad += 1; print("틀림:", n, x)
def row(src, t, a, b, c, u, role="official", ser=None): return {"src": src, "role": role, "ser": ser if ser is not None else (src if role == "official" else ""), "low": False, "title": t, "start": D(a), "end": D(b), "country": c, "region": "KR" if c == "한국" else "AS", "link": u}
def go(rows, ours=(), first=YD, A0=None, dec=None, ok=("apt", "jopt", "merit", "wpl", "kpc", "wsop", "list"), listed=None, lost=()):
    class S(dict):
        def get(self, k, d=None): return first
        def setdefault(self, k, d=None): return first
    li = listed if listed is not None else {}; r = W.sift(rows, list(ours), dec or {}, S(), li, T); r["lost"] = [*lost, *r["gone"]]
    return A.update(r, A0 or {}, list(ours), dec or {}, set(ok), li, T), r
apt = "https://www.theasianpokertour.com/series/"; one = lambda u: next(iter(u["add"].values()))["e"] if len(u["add"]) == 1 else {}
hanoi = row("apt", "Hanoi, Vietnam " + Y(60), 60, 70, "베트남", apt + "apt-hanoi")
u, _ = go([hanoi]); e = one(u); chk("공식 일정에 이틀째 있는 대회는 싣는다", e.get("name") == "APT Hanoi " + Y(60) and e.get("city") == "하노이" and e.get("country") == "베트남" and e.get("start") == D(60) and e.get("tour") == "APT" and e.get("url") == apt + "apt-hanoi" and e.get("id") == "apt-hanoi-" + Y(60), u)
u, _ = go([hanoi], first=TD); chk("오늘 처음 보인 것은 내일 싣는다", not u["add"] and "내일" in u["held"][0]["why"], u)
u, _ = go([hanoi, row("list", "APT Hanoi", 60, 70, "베트남", "https://list.example.com/a", "list")], first=TD); chk("다른 자료처와 날짜가 맞으면 바로 싣는다", len(u["add"]) == 1, u)
u, _ = go([row("list", "APT Hanoi", 60, 70, "베트남", "https://list.example.com/a", "list")]); chk("공식 일정에 없으면 싣지 않는다", not u["add"] and u["held"], u)
u, _ = go([row("jopt", Y(90) + " Osaka #02", 90, 93, "일본", "https://japanopenpoker.com/events/")]); e = one(u); chk("이름을 앱에서 쓰는 꼴로", e.get("name") == f"JOPT {Y(90)} 오사카 #02" and e.get("id") == f"jopt-{Y(90)}-osaka-02", e)
u, _ = go([row("merit", "WSOP", 90, 99, "키프로스", "https://meritpoker.com/tournament-calendar/")]); chk("같은 장소에서 열리는 남의 대회는 싣지 않는다", not u["add"], u)
for t in ("REMINDER. The APT Hanoi series was postponed", "APT Main Event", "$100,000 GUARANTEED Hanoi", "January", "Join us in Hanoi!"): u, _ = go([row("apt", t, 60, 70, "베트남", "https://www.theasianpokertour.com/series")]); chk("이름이 아닌 글: " + t, not u["add"], u["add"])
u, _ = go([row("apt", "Hanoi", 60, 60, "베트남", apt + "x")]); chk("하루짜리는 싣지 않는다", not u["add"], u)
wpl = row("wpl", "제12회 홀덤 마스터스", 30, 45, "한국", "https://wpl.winjoygame.com/holdem-masters-12"); past = {"id": "kr-wpl-11", "name": "제11회 WPL 홀덤 마스터스", "tour": "KR", "series": "wpl", "scope": "kr", "country": "한국", "city": "서울 광진구", "start": D(-40), "end": D(-20), "organizer": "잼팟(주)", "heldCount": 10}
u, _ = go([wpl]); chk("국내 대회: 주최사를 확인한 적이 없으면 싣지 않는다", not u["add"] and "주최사" in u["held"][0]["why"], u)
u, _ = go([wpl], [{**past, "bizVerified": True, "bizName": "잼팟(주)"}]); e = one(u); chk("국내 대회: 확인한 주최사면 싣고 확인한 내용을 옮긴다", e.get("name") == "제12회 WPL 홀덤 마스터스" and e.get("scope") == "kr" and e.get("bizVerified") is True and e.get("organizer") == "잼팟(주)" and e.get("id", "").startswith("kr-wpl-12") and "예선" in e.get("note", ""), e)
u, _ = go([row("kpc", "KPC Poker", 30, 40, "한국", "https://www.kpcpoker.com/x?leagueId=1")], [{**past, "id": "kr-kpc-1", "series": "kpc", "name": "KPC", "bizVerified": False}]); chk("국내 대회: 확인하지 못한 주최사", not u["add"], u)
u, _ = go([row("apt", f"City{i} {n}", 30 + i * 20, 36 + i * 20, "베트남", apt + n) for i, n in enumerate(("Hanoi", "Da Nang", "Phu Quoc", "Nha Trang", "Ha Long", "Ho Chi Minh", "Saigon"))]); chk("한꺼번에 쏟아지면 싣지 않는다", not u["add"] and any("한꺼번에" in h["why"] for h in u["held"]), u)
# 이어 싣기와 빼기
u1, _ = go([hanoi]); i1 = next(iter(u1["add"])); old = {"add": {i1: {**u1["add"][i1], "seen": D(-4)}}}
u, _ = go([], A0=old); chk("사흘 넘게 공식 일정에서 안 보이면 뺀다", not u["add"], u); u, _ = go([], A0=old, ok=("list",)); chk("그 사이트가 안 열렸으면 그대로 둔다", list(u["add"]) == [i1], u)
u, _ = go([{**hanoi, "start": D(62), "end": D(72)}], A0=u1); chk("날짜가 며칠 바뀌면 같은 id 로 고친다", list(u["add"]) == [i1] and u["add"][i1]["e"]["start"] == D(62), u)
u, _ = go([hanoi], A0=u1, dec={"k": {"do": "skip", "title": "Hanoi, Vietnam " + Y(60), "start": D(60)}}); chk("넣지 않기로 한 것은 뺀다", not u["add"], u)
mine = {"id": "apt-hanoi-x", "name": "APT Hanoi", "tour": "APT", "series": "apt", "city": "하노이", "country": "베트남", "start": D(60), "end": D(70), "url": apt + "apt-hanoi"}
u, _ = go([hanoi], [mine], A0=u1); chk("확인한 목록에 들어오면 자동으로 실은 것은 뺀다", not u["add"], u); chk("보탤 때도 겹치지 않는다", len(A.merged([mine], u1)) == 1); chk("보탠다", len(A.merged([], u1)) == 1 and A.merged([], u1)[0]["auto"] == "new")
# 날짜와 취소
new = {**hanoi, "start": D(80), "end": D(90)}; u, _ = go([new], [{**mine, "url": ""}]); chk("옛 날짜를 본 적이 없는 곳이면 고치지 않는다", not u["fix"] and not u["add"], u)
u, _ = go([new], [{**mine, "url": ""}], listed={"apt-hanoi-x": {"apt": YD}}); chk("공식 일정의 날짜가 바뀌면 고친다", u["fix"].get("apt-hanoi-x", {}).get("set", {}).get("start") == D(80), u)
u, r = go([new, hanoi], [{**mine, "url": ""}]); u2, _ = go([new], [mine]); chk("같은 페이지의 날짜가 바뀌면 고친다", u2["fix"].get("apt-hanoi-x", {}).get("set", {}).get("start") == D(80), u2); chk("옛 날짜도 그대로 있으면 다른 회차다", not u["fix"] and len(u["add"]) == 1, (u, r["moved"]))
m = int(D(60)[5:7]); tba = {"id": "apt-hanoi-t", "name": f"APT Hanoi {Y(60)} ({m}월 예정)", "tour": "APT", "series": "apt", "city": "하노이", "country": "베트남", "start": "", "end": ""}
u, _ = go([hanoi], [tba]); f = u["fix"].get("apt-hanoi-t", {}).get("set", {}); chk("날짜 미정이던 대회의 날짜가 나오면 채운다", f.get("start") == D(60) and f.get("name") == "APT Hanoi " + Y(60), u)
u, _ = go([hanoi], [{**tba, "name": f"APT Hanoi {Y(60)} ({(m + 5) % 12 + 1}월 예정)"}]); chk("예정한 달과 다르면 고치지 않는다", not u["fix"], u)
ws = {"id": "wsop-t", "name": f"{Y(60)} World Series of Poker (라스베이거스)", "tour": "WSOP", "series": "wsop", "city": "라스베이거스", "country": "미국", "start": "", "end": ""}
u, _ = go([row("wsop", "WSOP Circuit - Planet Hollywood Las Vegas", 60, 71, "미국", "https://www.wsop.com/tournaments/wsop-circuit-planet-hollywood/")], [ws]); chk("서킷을 본 대회의 날짜로 착각하지 않는다", not u["fix"] and len(u["add"]) == 1, u)
can = {**hanoi, "title": "APT Hanoi (CANCELLED)"}; u, _ = go([can], [mine]); chk("취소 표시가 이틀째면 취소로", u["fix"].get("apt-hanoi-x", {}).get("set", {}).get("name") == "[취소] APT Hanoi", u); u, _ = go([can], [mine], first=TD); chk("취소 표시를 오늘 처음 봤으면 기다린다", not u["fix"], u)
u, _ = go([], [mine], lost=[{"id": "apt-hanoi-x", "src": "apt", "last": D(-8)}]); chk("오래 안 보이면 확인하라고 덧붙인다", "확인하세요" in u["fix"].get("apt-hanoi-x", {}).get("set", {}).get("note", ""), u); chk("고친 것은 원래 날짜가 그대로일 때만", A.merged([{**mine, "start": D(61)}], u)[0].get("auto") is None)
# 같은 시리즈의 다른 대회를 가린다
g = lambda t, a, b, u, c="미국", **k: M.prep({"title": t, "start": D(a), "end": D(b), "country": c, "link": u, "series": "wsop", **k}); w = "https://www.wsop.com/tournaments/"
chk("날짜가 같아도 페이지가 다르면 다른 대회", M.compare(g("WSOP Circuit - Thunder Valley", 20, 31, w + "a"), g("WSOP Circuit - Caesars Virginia", 20, 31, w + "b")) == ""); chk("한쪽에 주소가 없고 이름이 다르면 어렴풋한 일치", M.grade(g("WSOP Circuit Bratislava", 20, 31, ""), g("WSOP Circuit - Card Casino", 20, 31, w + "b", )) == ("known", 1))
chk("도시가 다르면 다른 대회", M.compare(g("WSOP Circuit Las Vegas", 20, 31, ""), g("WSOP Circuit New Orleans", 22, 33, "")) == ""); chk("같은 페이지의 날짜가 바뀜", M.compare(g("WSOP Circuit - Lyon", 60, 70, w + "lyon"), g("WSOP Circuit - Lyon", 20, 30, w + "lyon")) == "moved"); chk("낱말 하나가 우연히 같은 다른 시리즈", M.compare(M.prep({"title": "Triton ONE Jeju", "start": D(9), "end": D(19), "country": "한국"}), M.prep({"name": "R1 러너원 포커 시리즈 (RUNNER ONE)", "start": D(9), "end": D(19), "country": "한국"})) == "")
_, r = go([row("wsop", "WSOP Circuit - Thunder Valley", 20, 31, "미국", w + "a"), row("wsop", "WSOP Circuit - Caesars Virginia", 20, 31, "미국", w + "b")], [{"id": "v", "name": "WSOP Circuit - Caesars Virginia", "series": "wsop", "country": "미국", "city": "댄빌(버지니아)", "start": D(20), "end": D(31), "url": w + "b"}]); chk("이미 있는 대회와 같은 때 열리는 다른 대회를 놓치지 않는다", [c["title"] for c in r["new"]] == ["WSOP Circuit - Thunder Valley"], r["new"])
# 관문: 공식 페이지에서 날짜와 해를 본 것만 나간다
base = [{"id": f"o{i:03d}", "name": f"시험 {i}", "tour": "ETC", "country": "대만", "city": f"c{i}", "start": D(30), "end": D(37), "checked": YD} for i in range(12)]; C.save("events.json", {"updated": YD, "events": base})
def gate(state, au, inc=()):
    C.save("incoming/events.json", {"updated": TD, "stamp": "1", "events": [*base, *inc]}); C.save("state/links.json", state); C.save("state/auto.json", au); so = sys.stdout; sys.stdout = open(os.devnull, "w"); sys.argv = ["publish.py"]
    try: P.main()
    finally: sys.stdout = so
    return {e["id"]: e for e in C.load("events.json")["events"]}
S = lambda ab, **k: {apt + "apt-hanoi": {"state": "ok", "why": "", "at": str(C.now()), "lastOk": TD, "about": {i1: ab}, **k}}
E = gate(S([1.0, "match", True]), u1); chk("확인된 것은 나간다", E.get(i1, {}).get("auto") == "new" and E[i1]["url"] == apt + "apt-hanoi", E.get(i1))
for ab in ([1.0, "none", True], [1.0, "other", True], [1.0, "match", False], [1.0, "match"]): chk("확인되지 않은 것은 안 나간다 " + str(ab), i1 not in gate(S(ab), u1))
fx = {"fix": {"apt-hanoi-x": {"was": [D(60), D(70)], "set": {"start": D(80), "end": D(90), "source": apt + "apt-hanoi"}}}}; q = lambda ab: {apt + "apt-hanoi": {"state": "ok", "why": "", "at": str(C.now()), "lastOk": TD, "about": {"apt-hanoi-x": ab}}}
chk("바뀐 날짜도 확인된 것만", gate(q([1, "match", True]), fx, [mine])["apt-hanoi-x"]["start"] == D(80) and gate(q([1, "none", True]), fx, [mine])["apt-hanoi-x"]["start"] == D(60))
e = {"id": "x", "name": "APT Hanoi", "start": "2027-01-22", "end": "2027-01-31"}; chk("작년 페이지에 속지 않는다", L.about(e, "APT Hanoi 2026", "January 22 - January 31")[1:] == ("match", False) and L.about(e, "APT Hanoi 2027", "January 22 - January 31")[1:] == ("match", True), L.about(e, "APT Hanoi 2026", "January 22 - January 31"))
shutil.rmtree(tmp); print("자동 등록 시험:", "모두 통과" if not bad else f"{bad}건 틀림"); sys.exit(1 if bad else 0)
