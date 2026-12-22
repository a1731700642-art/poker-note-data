import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import extract as X
from extract import from_html, from_rss, from_sitemap
T = dt.date(2026, 12, 23); bad = 0
def chk(n, c, x=""):
    global bad
    if not c: bad += 1; print("틀림:", n, x)
A = """<html><body><h1>179 Festivals: 2027</h1><table>
<tr><td>2 - 13 Jan 2027</td><td><img alt="South Korea"></td><td>KPC</td><td><a href="/event.php?a=r&n=1">KPC Poker Series January 2027, Jeju</a></td></tr>
<tr><td>21 Jan - 1 Feb 2027</td><td><img alt="North Macedonia"></td><td></td><td><a href="/event.php?a=r&n=2">Balkan Poker Championship, Gevgelija</a></td></tr>
<tr><td>22 - 31 Jan 2027</td><td><img alt="South Korea"></td><td></td><td><a href="/event.php?a=r&n=3">Asia Series Poker Tour - ASPT Korea 2027, Incheon</a></td></tr></table></body></html>"""
r = from_html(A, "https://db.example.com/festival.php", T)
chk("표 세 줄", len(r) == 3, r); chk("표 첫 줄", r and r[0]["title"].startswith("KPC Poker Series") and r[0]["start"] == "2027-01-02" and r[0]["end"] == "2027-01-13" and r[0]["country"] == "한국" and r[0]["link"].endswith("n=1"), r[:1])
chk("표 둘째 줄 나라", len(r) > 1 and r[1]["country"] == "북마케도니아", r[1:2])
B = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"Event","name":"Poker Dream 29 Taiwan 2027","startDate":"2027-02-19","endDate":"2027-03-01","url":"/e/29","location":{"@type":"Place","name":"Win Win Poker","address":{"addressLocality":"Taipei"}}}]}</script></head><body></body></html>"""
r = from_html(B, "https://x.example.com/a", T); chk("행사 정보", len(r) == 1 and r[0]["start"] == "2027-02-19" and r[0]["country"] == "대만" and r[0]["link"] == "https://x.example.com/e/29", r)
C = """<html><body><div class="cards"><a href="/ept/paris/"><div><h3>EPT Paris</h3><p>Festival Dates: February 9-20, 2027</p></div></a><a href="/irishopen/"><div><h3>Irish Open</h3><p>Festival Dates: March 18-29, 2027</p></div></a></div>
<ul><li><div class="d">2027.01.28(목) ~ 01.31(일)</div><div class="t">제7회 HPT 본선 · 서울 종로구</div><a href="/more">자세히 보기</a></li></ul>
<h2>APT Jeju Classic</h2><p>January 22nd to 31st, 2027</p><p>Prize $10,400 - $1,100</p></body></html>"""
r = from_html(C, "https://www.y.example.com/", T); t = {x["title"]: x for x in r}
chk("카드 둘", "EPT Paris" in t and t["EPT Paris"]["end"] == "2027-02-20" and t["EPT Paris"]["link"].endswith("/ept/paris/") and "Irish Open" in t, r)
chk("한국어 목록", any("HPT" in k and v["start"] == "2027-01-28" and v["country"] == "한국" for k, v in t.items()), r)
chk("제목 아래 글", "APT Jeju Classic" in t and t["APT Jeju Classic"]["start"] == "2027-01-22", r)
D = """<html><body><script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"festivals":[{"title":{"en":"RDPT Taiwan 2027","ko":"RDPT 대만"},"start_date":"2027-02-27","end_date":"2027-03-07","venue":{"name":"Asia Poker Arena","city":"Taipei City","country":"Taiwan"},"slug":"rdpt"}]}}}</script></body></html>"""
r = from_html(D, "https://z.example.com/ko/tournaments", T); chk("자료 덩어리", len(r) == 1 and r[0]["title"] == "RDPT Taiwan 2027" and r[0]["country"] == "대만", r)
r = from_rss("""<?xml version="1.0"?><rss><channel><item><title>제3회 부산 홀덤 페스티벌 개최</title><link>https://n.example.com/1</link><pubDate>Mon, 21 Dec 2026 09:00:00 +0900</pubDate><description>2027년 2월 5일부터 7일까지 열린다</description></item></channel></rss>"""); chk("새 소식", len(r) == 1 and r[0]["link"].endswith("/1"), r)
a, b = from_sitemap("""<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://a.example.com/series/x</loc><lastmod>2026-12-01</lastmod></url></urlset>"""); chk("사이트맵", b == [("https://a.example.com/series/x", "2026-12-01")], b)
E = """<html><body><ul><li><a href="/series/apt-jeju-2024/events"><h3>Jeju, South Korea 2024</h3><span>April 26 - May 5</span></a></li><li><a href="/series/apt-incheon-2027"><h3>Incheon, South Korea 2027</h3><span>August 11 - 22</span></a></li></ul>
<div><h3>Infinity Poker Manila 2027</h3><p>August 20-29</p></div><p>Upcoming</p><div class="c"><b>Ongoing QPC Winter 2026 Hanoi</b> 2026.12.12 - 2026.12.23</div></body></html>"""
r = from_html(E, "https://q.example.com/", T, None, "Incheon, Korea"); t = {x["title"]: x for x in r}
chk("지난 대회의 해", t.get("Jeju, South Korea 2024", {}).get("start") == "2024-04-26", r); chk("올해 대회의 해", t.get("Incheon, South Korea 2027", {}).get("start") == "2027-08-11", r)
chk("기본 장소보다 제목의 장소", t.get("Infinity Poker Manila 2027", {}).get("country") == "필리핀", r); chk("앞말 떼기", "QPC Winter 2026 Hanoi" in t, list(t))
F = """<html><body><h3>JOPT 2027 Grand Final</h3><ul><li><strong>開催場所</strong>: 東京</li><li><strong>開催日程</strong>：2027.04.28(水)～05.09(日)</li><li>公式サイト: <a href="https://o.example.com/">公式サイトはこちら▷</a></li></ul>
<div class="ev"><p>Feb 25, 2027</p><p>- Mar 7, 2027</p><p>Triton ONE Jeju</p></div></body></html>"""
r = from_html(F, "https://g.example.com/", T); t = {x["title"]: x for x in r}
chk("이름표 줄은 위 제목이 이름", t.get("JOPT 2027 Grand Final", {}).get("end") == "2027-05-09", r); chk("날짜만 있는 글은 이름이 아님", t.get("Triton ONE Jeju", {}).get("start") == "2027-02-25", r)
G = """<html><body><h2>마지막 갱신</h2><p>12월 21일 ~ 12월 27일</p><h3>12월 셋째 주부터, 구로·시흥·광진</h3><p>12월 23일 ~ 27일</p><p>1월 28일~31일 에 있다.</p><h3>제7회 HPT 본선</h3><p>2027년 1월 28일~31일</p></body></html>"""
r = from_html(G, "https://p.example.com/", T); chk("안내 말은 이름이 아님", [x["title"] for x in r] == ["제7회 HPT 본선"], r)
H = """<html><body><h3>【12.27】 FINAL CUP 釜山・ソウル</h3><p>開催地 釜山</p><h3>【2027.01.02～01.13】 KPC Jeju 2027</h3><p>開催日程 2027.01.02(土)～01.13(水)</p><h3>まとめ｜大会を選ぶときは</h3><p>2027.02.25～03.20</p></body></html>"""
X.HEADS[0] = True; r = from_html(H, "https://l.example.com/", T); X.HEADS[0] = False; t = {x["title"]: x for x in r}
chk("소제목의 하루 날짜", t.get("FINAL CUP 釜山・ソウル", {}).get("start") == "2026-12-27" and t["FINAL CUP 釜山・ソウル"]["end"] == "2026-12-27", r); chk("소제목의 기간", t.get("KPC Jeju 2027", {}).get("end") == "2027-01-13" and len(t) == 2, r)
import common as C
chk("짝이 맞지 않는 글자", C.page_text("<html><title>제목\ud835</title><body>본문 \ud835 글</body></html>")[1].startswith("제목") and C.safe("\ud83d\ude00") == "😀")
print("뽑기 시험:", "모두 통과" if not bad else f"{bad}건 틀림"); sys.exit(1 if bad else 0)
