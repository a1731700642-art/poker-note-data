"""참가비·보장 상금 읽기 시험: 일정표의 여러 통화 표기를 바르게 읽고, 확실히 맞는 대회에만 채우는지 본다(인터넷을 쓰지 않는다)"""
import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import detail as X
bad = 0; D = dt.date.fromisoformat
def chk(n, c, x=""):
    global bad
    if not c: bad += 1; print("틀림:", n, x)
def top(t, a, b): L = X.rows(t, D(a), D(b)); return len(L), max((r for r in L if r["usd"]), key=lambda r: r["usd"], default={})
n, t = top("$800 No-Limit Hold'em Deep Stack $1 Million GTD * Jan 6 6 $800 $600 Chainsaw's H.O.R.S.E. Jan 6 1 $600 $600 Dealer's Choice Game Mix Jan 15 1 $600 $3,500 No-Limit Hold'em $1.5 Million GTD * Jan 16 5 $3,500 $450 No-Limit Hold'em Jan 16 1 $450", "2027-01-06", "2027-01-21"); chk("달러", n == 5 and (t["buy"], t["gtd"], t["cur"], t["day"]) == (3500, 1500000, "USD", "2027-01-16"), (n, t))
n, t = top("KRW 900,000 No-Limit Hold'em KRW 100 Million GTD Jan 2 2 $683 KRW 2,000,000 No-Limit Hold'em Jan 2 1 $1,518 KRW 1,500,000 No-Limit Hold'em KRW 900 Million GTD * Jan 5 6 $1,139", "2027-01-02", "2027-01-13"); chk("원", n == 3 and (t["buy"], t["gtd"], t["cur"]) == (1500000, 900000000, "KRW") and 600000 < t["usd"] < 750000, (n, t))
n, t = top("€200/€330/€300 No-Limit Hold'em Mystery Bounty €100K GTD * Jan 21 4 $218 €350/€550/€500 No-Limit Hold'em €300K GTD * Jan 24 9 $381 €165 No-Limit Hold'em Progressive Bounty - €15K GTD Jan 31 1 $180", "2027-01-22", "2027-02-01"); chk("유로, 참가비가 여러 단계", n == 3 and (t["buy"], t["gtd"], t["cur"]) == (350, 300000, "EUR"), (n, t))
n, t = top("A$2,500 No-Limit Hold'em A$1 Million GTD * Jan 23 18 $1,654 C$250 Pot-Limit Omaha/No-Limit Hold'em Mix C$10K GTD Feb 1 1 $173", "2027-01-20", "2027-02-09"); chk("호주·캐나다 달러", n == 2 and t["cur"] == "AUD" and t["gtd"] == 1000000, (n, t))
n, t = top("$500 No-Limit Hold'em $50K GTD Feb 15 1 $500", "2027-01-20", "2027-02-01"); chk("대회 기간 밖의 날짜는 버린다", n == 0, (n, t)); chk("금액 쓰기", [X.won(*z) for z in ((1500000, "USD"), (3500, "USD"), (2200000000, "KRW"), (30000000, "TWD"), (120000000, "USD"), (1250, "EUR"))] == ["$150만", "$3,500", "KRW 22억", "TWD 3,000만", "$1억 2,000만", "€1,250"])
chk("장소", X.place("2027 Wynn Millions 2027 Wynn Millions Feb 15, '27 – Mar 21, '27 Wynn Las Vegas (Las Vegas, NV) Complete Schedule of Events") == ("Wynn Las Vegas", "Las Vegas, NV") and X.place("Jan 6, '27 – Jan 21, '27 Borgata Hotel Casino - Spa (Atlantic City, NJ) Complete Schedule") == ("Borgata Hotel Casino & Spa", "Atlantic City, NJ") and X.place("no place") == ("", ""))
DB = {"u": {"title": "2027 KPC February Poker Series", "start": "2027-02-02", "end": "2027-02-13", "country": "한국", "series": "kpc", "at": "2026-12-23", "top": {"name": "No-Limit Hold'em", "cur": "KRW", "buy": 1500000, "gtd": 900000000, "usd": 683000, "day": "2027-02-05", "days": 6}}}
e = {"id": "k", "name": "KPC Poker Series 제주 2027 February", "series": "kpc", "country": "한국", "city": "제주", "start": "2027-02-02", "end": "2027-02-13", "note": "주최사 공식 일정에서 찾아 자동으로 실은 대회입니다. 참가비와 상금은 아직 확인하지 못했습니다."}
r = X.fill([e], DB)[0]; chk("비어 있으면 채운다", r.get("buyin") == "보장 상금이 가장 큰 이벤트 KRW 150만 · 2/5 시작" and r.get("prize") == "가장 큰 이벤트 KRW 9억 개런티" and r["prizeType"] == "gtd" and r["auto"] == "info" and "확인하지 못했습니다" not in r["note"] and "Card Player" in r["note"], r)
chk("이미 적은 것은 건드리지 않는다", X.fill([{**e, "buyin": "메인 100만"}], DB)[0]["buyin"] == "메인 100만"); chk("다른 대회에는 채우지 않는다", "buyin" not in X.fill([{**e, "name": "APT Jeju", "series": "apt"}], DB)[0]); chk("날짜가 다르면 채우지 않는다", "buyin" not in X.fill([{**e, "start": "2027-05-02", "end": "2027-05-13"}], DB)[0])
print("참가비 시험:", "모두 통과" if not bad else f"{bad}건 틀림"); sys.exit(1 if bad else 0)
