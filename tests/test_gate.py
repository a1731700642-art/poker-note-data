"""관문 시험: 끊긴 주소, 금지한 사이트, 틀린 날짜가 앱으로 나가지 않는지 가짜 자료로 확인한다(인터넷을 쓰지 않는다)"""
import datetime as dt, json, os, shutil, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, os.path.join(R, "tools"))
import common as C
import links as L
import match as M
import publish as P
tmp = tempfile.mkdtemp(); C.ROOT = tmp; bad = 0; T = C.today(); D = lambda n: str(T + dt.timedelta(days=n))
def chk(n, c, x=""):
    global bad
    if not c: bad += 1; print("틀림:", n, x)
def ev(i, **k): return {"id": i, "name": k.pop("name", "시험 대회 " + i), "tour": "ETC", "city": i, "country": k.pop("country", "대만"), "start": D(30), "end": D(37), "checked": D(-1), **k}
C.save("series.json", [{"id": "gop", "name": "Gods of Poker", "aliases": ["gods of poker", "gop"], "official": "https://gop.example.com/", "schedule": "https://gop.example.com/series"}, {"id": "zzz", "name": "Zed Tour", "aliases": ["zed tour"], "official": "https://zed.example.org/"}, {"id": "lost", "name": "Lost Tour", "aliases": ["lost tour"], "official": "https://lost.example.net/", "schedule": "https://lost.example.net/series"}])
C.save("domains.json", {"ok": {"good.com": "", "example.com": "", "example.org": ""}, "no": {"casino.com": ""}}); M._AL = None
old = [ev("keep-old", url="https://good.com/old")] + [ev(f"o{i:03d}") for i in range(12)]; C.save("events.json", {"updated": D(-1), "events": old})
new = [ev("ok-1", url="https://good.com/a"), ev("ban-1", url="https://www.casino.com/x", links=[{"t": "가입", "u": "https://casino.com/join"}, {"t": "앱 받기", "u": "https://play.google.com/store/apps/details?id=a.b"}]), ev("unreg-1", url="https://unknown.net/x"),
       ev("gop-1", name="Gods of Poker Taipei", url="https://gop.example.com/series/gone"), ev("zed-1", name="Zed Tour Seoul", url="https://zed.example.org/gone"), ev("moved-1", url="https://good.com/from"), ev("fixing-1", url="https://good.com/fixing"), ev("down-1", url="https://good.com/down"), ev("down-9", url="https://good.com/down9"), ev("robots-1", url="https://good.com/robots"), ev("robots-9", url="https://good.com/robots", checked=D(-90)),
       ev("keep-old", start=D(40), end=D(30)), ev("noname", name=""), ev("tag-1", note="<script>x</script>"), ev("ok-1"), ev("gone-src", source="https://good.com/404"), ev("past-1", start=D(-100), end=D(-90)), ev("http-1", url="http://good.com/a"), ev("tba-1", start="", end=""),
       ev("away-1", url="https://good.com/away"), ev("away-2", url="https://good.com/series9"), ev("away-3", name="Lost Tour Hanoi", url="https://lost.example.net/series"), ev("near-1", url="https://good.com/http")]
C.save("incoming/events.json", {"updated": D(0), "note": "시험", "stamp": "1", "events": new})
S = lambda st, **k: {"state": st, "why": st, "at": str(C.now()), "lastOk": k.pop("lastOk", D(0) if st in ("ok", "moved") else ""), **k}
C.save("state/links.json", {"https://good.com/a": S("ok"), "https://gop.example.com/series": S("ok"), "https://gop.example.com/": S("ok"), "https://gop.example.com/series/gone": S("gone", bad=3), "https://zed.example.org/": S("ok"), "https://zed.example.org/gone": S("gone", bad=3), "https://good.com/from": S("moved", final="https://good.com/to"),
  "https://good.com/down": S("down", lastOk=D(-2)), "https://good.com/down9": S("down", lastOk=D(-9)), "https://good.com/robots": S("robots"), "https://good.com/404": S("gone", bad=5), "https://play.google.com/store/apps/details?id=a.b": S("robots"), "https://www.casino.com/x": S("ok"), "https://unknown.net/x": S("ok"),
  "https://good.com/away": S("moved", final="https://casino.com/"), "https://good.com/fixing": S("moved", final="https://good.com/maintenance/notice.html?sdate=12-29_07:00"), "https://good.com/series9": S("gone", bad=1, lastOk=D(-1), final="https://www.google.com/"), "https://lost.example.net/series": S("gone", bad=1, lastOk=D(-1), final="https://www.google.com/"), "https://lost.example.net/": S("moved", final="https://www.google.com/"), "https://good.com/http": S("moved", final="http://good.com/other")})
sys.argv = ["publish.py"]; so = sys.stdout; sys.stdout = open(os.devnull, "w")
try: P.main()
finally: sys.stdout = so
E = {e["id"]: e for e in C.load("events.json")["events"]}; R_ = C.load("reports/publish.json")
chk("통과", R_["ok"], R_); chk("열리는 주소는 그대로", E["ok-1"]["url"] == "https://good.com/a" and E["ok-1"]["linkAt"] == D(0), E["ok-1"])
chk("금지한 사이트는 빠지고 스토어는 남음", E["ban-1"]["url"] == "" and [l["u"] for l in E["ban-1"].get("links", [])] == ["https://play.google.com/store/apps/details?id=a.b"], E["ban-1"]); chk("등록 안 된 사이트는 빠짐", E["unreg-1"]["url"] == "")
chk("끊긴 대회 페이지는 주최사 일정으로", E["gop-1"]["url"] == "https://gop.example.com/series" and E["gop-1"]["urlKind"] == "schedule", E["gop-1"]); chk("일정 페이지가 없으면 첫 화면으로", E["zed-1"]["url"] == "https://zed.example.org/" and E["zed-1"]["urlKind"] == "home", E["zed-1"])
chk("점검 안내로 넘어간 주소는 그대로 둠", E["fixing-1"]["url"] == "https://good.com/fixing", E["fixing-1"]["url"]); chk("옮긴 주소는 새 주소로", E["moved-1"]["url"] == "https://good.com/to"); chk("잠깐 멈춘 곳은 사흘까지 둠", E["down-1"]["url"] == "https://good.com/down" and E["down-9"]["url"] == "", (E["down-1"]["url"], E["down-9"]["url"]))
chk("로봇을 막은 곳은 최근에 손으로 확인한 것만", E["robots-1"]["url"] and not E["robots-9"]["url"]); chk("틀린 날짜는 이전 내용 유지", E["keep-old"]["start"] == D(30), E["keep-old"]); chk("이름 없는 것·태그는 안 나감", "noname" not in E and "tag-1" not in E)
chk("새로 올라온 날을 적고, 전부터 있던 것에는 적지 않음", E["ok-1"].get("added") == D(0) and "added" not in E["keep-old"], (E["ok-1"].get("added"), E["keep-old"].get("added"))); chk("같은 id 는 하나만", sum(e["id"] == "ok-1" for e in C.load("events.json")["events"]) == 1); chk("끊긴 출처는 빠짐", E["gone-src"]["source"] == ""); chk("오래 지난 대회는 빠짐", "past-1" not in E); chk("https 가 아니면 빠짐", E["http-1"]["url"] == ""); chk("날짜 미정도 실림", "tba-1" in E)
chk("모르는 사이트로 넘어가는 주소는 바로 빠짐", E["away-1"]["url"] == "" and E["away-2"]["url"] == "", (E["away-1"]["url"], E["away-2"]["url"])); chk("주최사 첫 화면까지 딴 곳으로 넘어가면 그 첫 화면도 내보내지 않음", E["away-3"]["url"] == "" and any("google.com" in x for x in R_["dropped"]), (E["away-3"]["url"], R_["dropped"])); chk("같은 사이트 안에서 옮긴 것은 그대로", E["near-1"]["url"] == "https://good.com/http", E["near-1"]["url"])
before = open(C.path("events.json"), encoding="utf-8").read(); C.save("incoming/events.json", {"updated": D(0), "events": new[:3]}); sys.stdout = open(os.devnull, "w")
try: P.main(); stop = False
except SystemExit as e: stop = e.code == 1
finally: sys.stdout = so
chk("일정이 갑자기 줄면 올리지 않음", stop and open(C.path("events.json"), encoding="utf-8").read() == before)
# 연결 검수의 판정
pg = lambda t, b: f"<html><head><title>{t}</title></head><body>{b}</body></html>"; long = "대회 안내 " * 300
J = lambda u, **o: L.judge(u, {"st": 200, "final": u, **o})[0]
chk("열림", J("https://a.com/event/1", body=pg("GOP Taipei", long)) == "ok"); chk("404", J("https://a.com/event/1", st=404, body=pg("x", long)) == "gone"); chk("글로만 없는 페이지", J("https://a.com/event/1", body=pg("페이지를 찾을 수 없습니다", "없는 페이지입니다")) == "gone")
chk("첫 화면으로 넘어감", J("https://a.com/event/1", final="https://a.com/", body=pg("A", long)) == "gone"); chk("첫 화면이 원래 주소면 괜찮음", J("https://a.com/en", final="https://a.com/en", body=pg("A", long)) == "ok"); chk("사람 확인 화면", J("https://a.com/event/1", st=403, body=pg("Just a moment...", "x")) == "blocked"); chk("주인이 바뀐 주소", J("https://a.com/", body=pg("a.com", "This domain is for sale")) == "gone"); chk("언어 표시만 붙은 것은 같은 곳", J("https://a.com/event/1", final="https://a.com/en-US/event/1", body=pg("A", long)) == "ok"); chk("다른 주소로 옮김", J("https://a.com/event/1", final="https://b.com/e/1", body=pg("A", long)) == "moved"); chk("다른 사이트의 첫 화면으로 넘어감", L.judge("https://a.com/series", {"st": 200, "final": "https://www.google.com/", "body": pg("Google", long)})[:2] == ("gone", "다른 사이트로 넘어감(google.com)"))
e = {"id": "x", "name": "GOP Taipei 2027", "start": "2027-02-12", "end": "2027-02-22"}; chk("날짜 맞음", L.about(e, "GOP Taipei", "Feb 12 - Feb 22, 2027")[1] == "match"); chk("날짜 다름", L.about(e, "GOP Taipei", "March 12 - March 22, 2027")[1] == "other"); chk("하루씩 적힌 일정도 맞음", L.about(e, "GOP Taipei", "Friday February 12 Event 1")[1] == "match")
# 결정해 둔 후보: 이름이 조금 달라져도 알아보고, 같은 날 열리는 다른 대회와는 헷갈리지 않는다
V = {"k1": {"do": "skip", "title": "FST in KITAKYUSHU", "start": "2027-01-22"}, "k2": {"do": "later", "title": "WSOP Circuit - Choctaw Durant", "start": "2027-01-06", "until": "2027-01-01"}}
c = lambda t, s: {"key": "z", "title": t, "start": s}
chk("이름이 조금 달라진 후보", M.closed(c("FST KITAKYUSHU", "2027-01-22"), V, "2026-12-23")); chk("날짜가 다르면 다른 후보", not M.closed(c("FST KITAKYUSHU", "2027-03-22"), V, "2026-12-23")); chk("같은 날의 다른 대회", not M.closed(c("WSOP Circuit - Deerfoot Inn", "2027-01-06"), V, "2026-12-23"))
chk("나중에 보기로 한 날이 되면 다시 나옴", M.closed(c("WSOP Circuit Choctaw Durant", "2027-01-06"), V, "2026-12-23") and not M.closed(c("WSOP Circuit Choctaw Durant", "2027-01-06"), V, "2027-01-02"))
for a, b in [("대회 공지에서 참가하기", "대회 공지 보기"), ("피망 공지에서 참가 방법 보기", "피망 공지 보기"), ("지금 등록", "대회 안내 보기"), ("러너포커 앱 받기", "러너포커 앱 받기"), ("Google Play에서 쇼다운 홀덤 찾기", "Google Play에서 쇼다운 홀덤 찾기")]: chk("참가를 이끄는 말은 안내하는 말로: " + a, P.calm(a) == b, P.calm(a))
shutil.rmtree(tmp); print("관문 시험:", "모두 통과" if not bad else f"{bad}건 틀림"); sys.exit(1 if bad else 0)
