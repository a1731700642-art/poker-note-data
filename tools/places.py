"""도시와 나라 이름표: 대회 이름과 장소에서 어디서 열리는지 알아내고, 두 대회가 다른 도시인지 가린다"""
import re

# (도시, 나라, 찾을 말)
CITY = [("서울", "한국", r"\bseoul\b|서울"), ("제주", "한국", r"\bjeju\b|제주|濟州|済州"), ("인천", "한국", r"\bincheon\b|인천|仁川"), ("부산", "한국", r"\bbusan\b|부산|釜山"),
 ("타이베이", "대만", r"\btaipei\b|타이베이|台北|臺北"), ("가오슝", "대만", r"\bkaohsiung\b|高雄"), ("타이중", "대만", r"\btaichung\b|台中"),
 ("도쿄", "일본", r"\btokyo\b|도쿄|東京"), ("오사카", "일본", r"\bosaka\b|오사카|大阪"), ("삿포로", "일본", r"\bsapporo\b|삿포로|札幌"), ("나고야", "일본", r"\bnagoya\b|나고야|名古屋"), ("후쿠오카", "일본", r"\bfukuoka\b|후쿠오카|福岡"), ("교토", "일본", r"\bkyoto\b|京都"), ("요코하마", "일본", r"\byokohama\b|横浜"), ("오키나와", "일본", r"\bokinawa\b|沖縄"), ("센다이", "일본", r"\bsendai\b|仙台"), ("히로시마", "일본", r"\bhiroshima\b|広島"), ("고베", "일본", r"\bkobe\b|神戸"), ("우쓰노미야", "일본", r"\butsunomiya\b|宇都宮"),
 ("마닐라", "필리핀", r"\bmanila\b|마닐라"), ("세부", "필리핀", r"\bcebu\b"), ("클락", "필리핀", r"\bclark\b"), ("하노이", "베트남", r"\bha ?noi\b|하노이"), ("호찌민", "베트남", r"ho chi minh|\bsaigon\b|\bhcmc\b|호치민|호찌민"), ("다낭", "베트남", r"\bda ?nang\b|다낭"), ("푸꾸옥", "베트남", r"phu quoc"), ("나트랑", "베트남", r"nha trang"), ("하롱", "베트남", r"\bha ?long\b"),
 ("프놈펜", "캄보디아", r"phnom penh"), ("겐팅", "말레이시아", r"\bgenting\b"), ("쿠알라룸푸르", "말레이시아", r"kuala lumpur"), ("방콕", "태국", r"\bbangkok\b"), ("푸켓", "태국", r"\bphuket\b"), ("파타야", "태국", r"\bpattaya\b"), ("콜롬보", "스리랑카", r"\bcolombo\b"), ("고아", "인도", r"\bgoa\b"), ("카트만두", "네팔", r"\bkathmandu\b"), ("울란바토르", "몽골", r"ulaanbaatar"), ("싼야", "중국", r"\bsanya\b"),
 ("시드니", "호주", r"\bsydney\b"), ("멜버른", "호주", r"\bmelbourne\b"), ("브리즈번", "호주", r"\bbrisbane\b"), ("골드코스트", "호주", r"\bgold coast\b"), ("퍼스", "호주", r"\bperth\b"), ("애들레이드", "호주", r"\badelaide\b"), ("캔버라", "호주", r"\bcanberra\b"), ("퀸즐랜드", "호주", r"\bqueensland\b"), ("오클랜드", "뉴질랜드", r"\bauckland\b"), ("크라이스트처치", "뉴질랜드", r"\bchristchurch\b"),
 ("라스베이거스", "미국", r"\blas vegas\b|\bvegas\b"), ("애틀랜틱시티", "미국", r"\batlantic city\b"), ("로스앤젤레스", "미국", r"\blos angeles\b"), ("뉴올리언스", "미국", r"\bnew orleans\b"), ("시카고", "미국", r"\bchicago\b"), ("탬파", "미국", r"\btampa\b"), ("튜니카", "미국", r"\btunica\b"), ("체로키", "미국", r"\bcherokee\b"), ("볼티모어", "미국", r"\bbaltimore\b"), ("세인트루이스", "미국", r"\bst\.? louis\b"), ("휴스턴", "미국", r"\bhouston\b"),
 ("몬트리올", "캐나다", r"\bmontr[eé]al\b"), ("토론토", "캐나다", r"\btoronto\b"), ("캘거리", "캐나다", r"\bcalgary\b"), ("나이아가라", "캐나다", r"\bniagara\b"), ("밴쿠버", "캐나다", r"\bvancouver\b"), ("나소", "바하마", r"\bnassau\b"), ("칸쿤", "멕시코", r"\bcancun\b|\bcancún\b"), ("푼타카나", "도미니카공화국", r"\bpunta cana\b"),
 ("상파울루", "브라질", r"\bs[aã]o paulo\b"), ("리우데자네이루", "브라질", r"\brio de janeiro\b"), ("부에노스아이레스", "아르헨티나", r"\bbuenos aires\b"), ("산티아고", "칠레", r"\bsantiago\b"), ("푼타델에스테", "우루과이", r"\bpunta del este\b"),
 ("런던", "영국", r"\blondon\b"), ("맨체스터", "영국", r"\bmanchester\b"), ("노팅엄", "영국", r"\bnottingham\b"), ("버밍엄", "영국", r"\bbirmingham\b"), ("더블린", "아일랜드", r"\bdublin\b"), ("파리", "프랑스", r"\bparis\b"), ("리옹", "프랑스", r"\blyon\b"), ("도빌", "프랑스", r"\bdeauville\b"), ("칸", "프랑스", r"\bcannes\b"), ("몬테카를로", "모나코", r"\bmonte[- ]?carlo\b"),
 ("바르셀로나", "스페인", r"\bbarcelona\b"), ("마드리드", "스페인", r"\bmadrid\b"), ("말라가", "스페인", r"\bm[aá]laga\b"), ("마르베야", "스페인", r"\bmarbella\b"), ("발렌시아", "스페인", r"\bvalencia\b"), ("리스본", "포르투갈", r"\blisbon\b"), ("빌라모라", "포르투갈", r"\bvilamoura\b"), ("캄피오네", "이탈리아", r"\bcampione\b"), ("산레모", "이탈리아", r"\bsan ?remo\b"), ("베네치아", "이탈리아", r"\bvenice\b"),
 ("베를린", "독일", r"\bberlin\b"), ("함부르크", "독일", r"\bhamburg\b"), ("빈", "오스트리아", r"\bvienna\b|\bwien\b"), ("취리히", "스위스", r"\bz[uü]rich\b"), ("프라하", "체코", r"\bprague\b"), ("로즈바도프", "체코", r"\brozvadov\b"), ("브르노", "체코", r"\bbrno\b"), ("브라티슬라바", "슬로바키아", r"\bbratislava\b"), ("노바고리차", "슬로베니아", r"\bnova gorica\b"), ("부다페스트", "헝가리", r"\bbudapest\b"), ("바르샤바", "폴란드", r"\bwarsaw\b"), ("자그레브", "크로아티아", r"\bzagreb\b"),
 ("나뮈르", "벨기에", r"\bnamur\b"), ("브뤼셀", "벨기에", r"\bbrussels\b"), ("암스테르담", "네덜란드", r"\bamsterdam\b"), ("로테르담", "네덜란드", r"\brotterdam\b"), ("코펜하겐", "덴마크", r"\bcopenhagen\b"), ("오슬로", "노르웨이", r"\boslo\b"), ("스톡홀름", "스웨덴", r"\bstockholm\b"), ("말뫼", "스웨덴", r"\bmalm[oö]\b"), ("헬싱키", "핀란드", r"\bhelsinki\b"), ("탈린", "에스토니아", r"\btallinn\b"), ("리가", "라트비아", r"\briga\b"), ("빌뉴스", "리투아니아", r"\bvilnius\b"),
 ("소피아", "불가리아", r"\bsofia\b"), ("부쿠레슈티", "루마니아", r"\bbucharest\b"), ("베오그라드", "세르비아", r"\bbelgrade\b"), ("부드바", "몬테네그로", r"\bbudva\b"), ("테살로니키", "그리스", r"\bthessaloniki\b"), ("아테네", "그리스", r"\bathens\b"), ("루트라키", "그리스", r"\bloutraki\b"), ("키레니아", "키프로스", r"\bkyrenia\b|\bgirne\b"), ("리마솔", "키프로스", r"\blimassol\b"), ("이스탄불", "튀르키예", r"\bistanbul\b"), ("바투미", "조지아", r"\bbatumi\b"), ("트빌리시", "조지아", r"\btbilisi\b"), ("예레반", "아르메니아", r"\byerevan\b"), ("알마티", "카자흐스탄", r"\balmaty\b"),
 ("마라케시", "모로코", r"\bmarrake(?:ch|sh)\b"), ("케이프타운", "남아프리카공화국", r"\bcape town\b"), ("요하네스버그", "남아프리카공화국", r"\bjohannesburg\b"), ("두바이", "아랍에미리트", r"\bdubai\b"), ("아부다비", "아랍에미리트", r"\babu dhabi\b")]
ALSO = {"세부", "고아", "리가", "나소"}                                # 다른 뜻으로도 쓰는 한글이라 도시 칸에 적힌 것만 도시로 본다
CITY = [(k, c, re.compile(p if k in p or len(k) < 2 or k in ALSO else p + "|" + k, re.I)) for k, c, p in CITY]          # 우리 목록은 도시를 한글로 적는다
LAND = [("한국", r"south korea|korea|republic of korea"), ("대만", r"taiwan"), ("일본", r"japan"), ("마카오", r"macau|macao"), ("필리핀", r"philippines"), ("베트남", r"viet ?nam"), ("캄보디아", r"cambodia"), ("말레이시아", r"malaysia"), ("싱가포르", r"singapore"), ("태국", r"thailand"), ("스리랑카", r"sri lanka"), ("인도", r"india"), ("네팔", r"nepal"), ("몽골", r"mongolia"), ("중국", r"china"), ("호주", r"australia"), ("뉴질랜드", r"new zealand"), ("몰타", r"malta"), ("키프로스", r"cyprus"), ("몬테네그로", r"montenegro"), ("조지아", r"georgia"), ("바하마", r"bahamas"), ("체코", r"czech(?: republic|ia)?"), ("스페인", r"spain"), ("프랑스", r"france"), ("이탈리아", r"italy"), ("영국", r"uk|united kingdom|england"), ("미국", r"usa|united states"), ("캐나다", r"canada"), ("브라질", r"brazil"), ("슬로바키아", r"slovakia"), ("벨기에", r"belgium"), ("모나코", r"monaco"), ("모로코", r"morocco"), ("에스토니아", r"estonia"), ("불가리아", r"bulgaria"), ("크로아티아", r"croatia"), ("슬로베니아", r"slovenia"), ("헝가리", r"hungary")]
LAND = [(k, re.compile(r"\b(?:" + p + r")\b", re.I)) for k, p in LAND]
NUL = ("", "")

def where(text):
    """글에 나오는 (도시, 나라). 가장 먼저 나오는 도시를 고른다"""
    hit = [(m.start(), k, c) for k, c, p in CITY for m in [p.search(text or "")] if m]
    return min(hit)[1:] if hit else NUL

def land(text): return next((k for k, p in LAND if p.search(text or "")), "")

def cities(name, city=""):
    """이름과 도시 칸에 나오는 도시 모두"""
    ct = set(re.split(r"[^가-힣]+", city or "")); return {k for k, _, p in CITY if p.search(name or "") or k in ct}
