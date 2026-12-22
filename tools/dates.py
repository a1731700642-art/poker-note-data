"""글에서 대회 기간(시작일~끝나는 날)을 찾는다. 영어, 한국어, 일본어·중국어 표기를 모두 읽는다.
find_ranges(글, 오늘) -> [(시작, 끝, 글에서의 위치, 끝 위치), ...]  날짜는 datetime.date"""
import datetime as dt
import re

MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
M = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
WD = r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+"
ORD = r"(?:st|nd|rd|th)?"
DOW = r"(?:\s*[\(（\[]\s*[^\)）\]]{1,9}[\)）\]]|\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?(?![a-z]))?"                     # (목), (Thu), Fri
CONN = r"\s*(?:-|–|—|―|−|~|〜|～|∼|to|through|thru|until|till|부터|에서|から|至|到)\s*"
Y = r"(?P<{0}>20[2-4]\d)"

def n(p, i):  # 이름 있는 묶음을 번호로 구분한다
    return p.replace("<d>", f"<d{i}>").replace("<m>", f"<m{i}>").replace("<y>", f"<y{i}>")

YY = r"20[2-4]\d|['’]2\d(?!\d)"                                                         # 2027, '27
MD = rf"(?:{WD})?(?P<m>{M})\s*(?P<d>\d{{1,2}}){ORD}(?:\s*,?\s*(?P<y>{YY}))?"                 # Jan 22, 2027
DM = rf"(?:{WD})?(?P<d>\d{{1,2}}){ORD}\s*(?:of\s+)?(?P<m>{M})(?:\s*,?\s*(?P<y>{YY}))?"                       # 22 Jan 2027
YMD = r"(?P<y>20[2-4]\d)\s?(?:[.\-/]|[年년])\s?(?P<m>\d{1,2})\s?(?:[.\-/]|[月월])\s?(?P<d>\d{1,2})\s?[日일.]?"
yMD = r"(?<!\d)(?P<y>2\d)\.\s?(?P<m>\d{1,2})\.\s?(?P<d>\d{1,2})\.?"                        # 26. 12. 7
KMD = r"(?P<m>\d{1,2})\s?[月월]\s?(?P<d>\d{1,2})\s?[日일]"
SMD = r"(?<![\d.:/])(?P<m>\d{1,2})\s?[./]\s?(?P<d>\d{1,2})(?![\d:%]|[./]\d)"                # 1.28, 1/28
DMY = r"(?<![\d.])(?P<d>\d{1,2})\.\s?(?P<m>\d{1,2})\.\s?(?P<y>20[2-4]\d)"                      # 11. 1. 2027 (유럽식)
FULL = [MD, DM, YMD, yMD, KMD, SMD]

PATS = []
for a in FULL:                                                   # 날짜 ~ 날짜
    for b in FULL:
        if a is SMD and b not in (SMD, KMD): continue
        if a is yMD and b not in (yMD, SMD): continue
        PATS.append(re.compile(n(a, 1) + DOW + CONN + n(b, 2), re.I))
PATS.append(re.compile(n(DMY, 1) + DOW + CONN + n(DMY, 2), re.I))
PATS.append(re.compile(rf"(?<![\d.])(?P<d1>\d{{1,2}})\.\s?(?P<m1>\d{{1,2}})\.{DOW}{CONN}(?P<d2>\d{{1,2}})\.\s?(?P<m2>\d{{1,2}})\.\s?(?P<y2>20[2-4]\d)", re.I))      # 1. 1. - 11. 1. 2027
PATS.append(re.compile(rf"(?P<m1>{M})\s*(?P<d1>\d{{1,2}}){ORD}{DOW}{CONN}(?P<d2>\d{{1,2}}){ORD}(?!\s*(?:{M}|:|\d|%))(?:\s*,?\s*(?P<y2>20[2-4]\d))?", re.I))   # Jan 22-31, 2027
PATS.append(re.compile(rf"(?<![\d.])(?P<d1>\d{{1,2}}){ORD}{CONN}(?P<d2>\d{{1,2}}){ORD}\s*(?:of\s+)?(?P<m2>{M})(?:\s*,?\s*(?P<y2>20[2-4]\d))?", re.I))              # 22-31 Jan 2027
PATS.append(re.compile(rf"(?:(?P<y1>20[2-4]\d)\s?[年년.\-/]\s?)?(?P<m1>\d{{1,2}})\s?[月월]\s?(?P<d1>\d{{1,2}})\s?[日일]?{DOW}{CONN}(?P<d2>\d{{1,2}})\s?[日일]", re.I))       # 2027년 1월 28일~31일
PATS.append(re.compile(rf"(?P<y1>20[2-4]\d)\.\s?(?P<m1>\d{{1,2}})\.\s?(?P<d1>\d{{1,2}})\.?{DOW}{CONN}(?P<m2>\d{{1,2}})\.\s?(?P<d2>\d{{1,2}})(?![\d.])", re.I))   # 2027.01.28 ~ 01.31
PATS.append(re.compile(rf"(?P<m1>{M})\s*(?P<d1>\d{{1,2}})\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+\d+\s+days?\s+(?P<m2>{M})\s*(?P<d2>\d{{1,2}})", re.I))              # Feb 12 Fri 11 days Feb 22

# 포르투갈어·스페인어: 18 a 24 de março de 2027, 27 de febrero al 7 de marzo de 2027
LM = r"(?:janeiro|fevereiro|mar[cç]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|enero|febrero|marzo|mayo|junio|julio|septiembre|setiembre|octubre|noviembre|diciembre)"
LMON = {k: i + 1 for i, ks in enumerate(("jan ene", "fev feb", "mar", "abr", "mai may", "jun", "jul", "ago", "set sep", "out oct", "nov", "dez dic")) for k in ks.split()}
PATS.append(re.compile(rf"(?<![\d.])(?P<d1>\d{{1,2}})\s+(?:de\s+(?P<m1>{LM})\s+(?:de\s+(?P<y1>20[2-4]\d)\s+)?)?(?:a|al|e|y|até|hasta|-|–)\s+(?P<d2>\d{{1,2}})\s+de\s+(?P<m2>{LM})(?:\s+(?:de|del)\s+(?P<y2>20[2-4]\d))?", re.I))

def _mon(s):
    if s is None: return None
    return int(s) if s.isdigit() else MON.get(s[:3].lower()) or LMON.get(s[:3].lower())

def _yr(s):
    if s is None: return None
    s = s.lstrip("'’"); return int(s) + 2000 if len(s) == 2 else int(s)

def _mk(y, m, d):
    try: return dt.date(y, m, d)
    except (ValueError, TypeError): return None

def find_ranges(text, today=None, year=None, max_days=100):
    """year: 글에 해가 없을 때 쓸 해(제목 등에서 얻은 것). 없으면 오늘에서 가장 가까운 앞날로 본다"""
    today = today or dt.date.today(); hits = []
    for p in PATS:
        for m in p.finditer(text):
            g = m.groupdict()
            m1, m2 = _mon(g.get("m1")), _mon(g.get("m2")); d1, d2 = int(g["d1"]), int(g["d2"]); y1, y2 = _yr(g.get("y1")), _yr(g.get("y2"))
            m1, m2 = m1 or m2, m2 or m1
            if not (1 <= m1 <= 12 and 1 <= m2 <= 12 and 1 <= d1 <= 31 and 1 <= d2 <= 31): continue
            if y1 is None and y2 is None:
                y = year
                if y is None:
                    y = today.year; e = _mk(y + (1 if m2 < m1 else 0), m2, d2)
                    if e and e < today - dt.timedelta(days=75): y += 1
                y1 = y; y2 = y + (1 if m2 < m1 else 0)
            elif y1 is None: y1 = y2 - (1 if m1 > m2 else 0)
            elif y2 is None: y2 = y1 + (1 if m2 < m1 else 0)
            s, e = _mk(y1, m1, d1), _mk(y2, m2, d2)
            if not s or not e or e < s or (e - s).days > max_days: continue
            hits.append((m.start(), m.end(), s, e, bool(g.get("y1") or g.get("y2"))))
    # 겹치는 결과는 해가 적힌 것, 더 긴 것을 남긴다
    hits.sort(key=lambda h: (-h[4], -(h[1] - h[0]), h[0])); out = []
    for h in hits:
        if all(h[1] <= o[0] or h[0] >= o[1] for o in out): out.append(h)
    out.sort(); return [(h[2], h[3], h[0], h[1]) for h in out]

def find_days(text, today=None, year=None):
    """하루짜리 날짜까지 모두 찾는다(연결 검수에서 '이 날짜가 페이지에 적혀 있나'를 볼 때 쓴다)"""
    today = today or dt.date.today(); out = set()
    for p in (MD, DM, YMD, yMD, DMY, KMD, SMD):
        for m in re.finditer(p, text, re.I):
            g = m.groupdict(); mo, d, y = _mon(g["m"]), int(g["d"]), _yr(g.get("y"))
            if not (1 <= mo <= 12 and 1 <= d <= 31): continue
            for yy in ([y] if y else [year] if year else [today.year, today.year + 1]):
                v = _mk(yy, mo, d)
                if v: out.add(v)
    return out
