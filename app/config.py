from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "numerology.db"
BOOKS_DIR = BASE_DIR / "docs" / "books"

BOOK_FILES = {
    "三命通会": BOOKS_DIR / "bazi" / "三命通会.txt",
    "滴天髓": BOOKS_DIR / "bazi" / "滴天髓.txt",
    "穷通宝鉴": BOOKS_DIR / "bazi" / "穷通宝鉴.txt",
    "千里命稿": BOOKS_DIR / "bazi" / "千里命稿（韦千里）.txt",
    "皇极经世书": BOOKS_DIR / "yixue" / "皇极经世书（邵雍）.txt",
    "六壬大全": BOOKS_DIR / "liuren" / "六壬大全.txt",
    "奇门遁甲统宗": BOOKS_DIR / "qimen" / "奇门遁甲统宗.txt",
    "遁甲演义": BOOKS_DIR / "qimen" / "遁甲演义.txt",
    "紫微斗数全书": BOOKS_DIR / "ziwei" / "紫微斗数全书.txt",
    "梅花易数": BOOKS_DIR / "yixue" / "梅花易数.txt",
    "增删卜易": BOOKS_DIR / "yixue" / "增删卜易.txt",
    "康熙字典选字": BOOKS_DIR / "xingming" / "康熙字典选字.txt",
    "周易": BOOKS_DIR / "yixue" / "周易.txt",
}

DEFAULT_SETTINGS = {
    "api_base": "",
    "api_key": "",
    "model": "",
    "temperature": 0.7,
    "max_tokens": 4096,
    "assistant_name": "玄枢",
}

TECHNIQUES = [
    {
        "id": "bazi",
        "name": "八字命盘",
        "short": "四柱推命",
        "desc": "以出生年月日时排四柱，观五行旺衰，取调候喜用，推大运流年。",
        "mode": "profile",
    },
    {
        "id": "meihua",
        "name": "梅花易数",
        "short": "观象起卦",
        "desc": "以数字或时间起卦，分明体用互变，察事机之吉凶趋向。",
        "mode": "question",
    },
    {
        "id": "liuyao",
        "name": "六爻问卦",
        "short": "纳甲断事",
        "desc": "三枚铜钱六次成卦，配六亲六神世应，观用神旺衰与动变。",
        "mode": "question",
    },
    {
        "id": "xingming",
        "name": "姓名五格",
        "short": "数理析名",
        "desc": "依康熙笔画定五格，合三才五行与八十一数理，察名义吉凶。",
        "mode": "name",
    },
    {
        "id": "hepan",
        "name": "合盘分析",
        "short": "双人合参",
        "desc": "任选两位命主档案，合参五行互补、日主十神、四柱合冲、日支宫位与运势节奏。",
        "mode": "pair",
    },
    {
        "id": "daliuren",
        "name": "大六壬问卦",
        "short": "月将加时",
        "desc": "以月将加时起天地盘，立四课取三传，布十二天将，依九宗门定课体，参本命行年、类神用神与外应断事。",
        "mode": "question",
        "tier": "advanced",
    },
    {
        "id": "ziwei",
        "name": "紫微斗数",
        "short": "星曜安盘",
        "desc": "以农历生月生日生时定命身十二宫，安十四主星与四化，布大限流年，参三方四正与格局。",
        "mode": "profile",
        "tier": "advanced",
    },
    {
        "id": "qimen",
        "name": "奇门遁甲",
        "short": "九宫排局",
        "desc": "以时家转盘奇门起局，依节气三元定阴阳遁局，布地盘三奇六仪、天盘九星、八门八神，参九宫格局、用神、本命年干与方位断事。",
        "mode": "question",
        "tier": "advanced",
    },
]

BOOK_META = {
    "三命通会": {
        "author": "明 万民英",
        "era": "明代",
        "intro": "四库全书本十二卷，总汇干支五行、神煞格局、日时断法，是传统命理学的百科式典籍。",
        "tag": "命理总汇",
    },
    "滴天髓": {
        "author": "题宋 京图撰 清 任铁樵注",
        "era": "明清",
        "intro": "原文简奥，任氏阐微分篇增注，以气机流通与中和之道论命，重在体用精神。",
        "tag": "理论纲领",
    },
    "穷通宝鉴": {
        "author": "佚名",
        "era": "清代",
        "intro": "按十天干配十二月令逐一论调候喜忌，是取用神最直接的实用手册。",
        "tag": "调候用神",
    },
    "千里命稿": {
        "author": "民国 韦千里",
        "era": "民国",
        "intro": "体例清晰的命学讲义，自干支六神格局至运限流年六亲，附评断程序与实例。",
        "tag": "入门教材",
    },
    "皇极经世书": {
        "author": "宋 邵雍",
        "era": "宋代",
        "intro": "以元会运世推演天地气运与历史兴替，观物内外篇阐发象数义理，为易学象数名著。",
        "tag": "象数易学",
    },
    "六壬大全": {
        "author": "题明 郭载騋辑",
        "era": "明清",
        "intro": "大六壬集大成之作，分入手法、神将释、课经集与毕法赋，九宗门取课、六十四课体与天将所主皆备。",
        "tag": "三式绝学",
    },
    "奇门遁甲统宗": {
        "author": "题三国蜀 诸葛亮",
        "era": "明清传本",
        "intro": "奇门遁甲总汇之书，起例、超神接气置闰、阴阳二遁、九星八门八神与奇门四十格俱备，为时家奇门排盘要典。",
        "tag": "奇门总汇",
    },
    "遁甲演义": {
        "author": "明 程道生",
        "era": "明代",
        "intro": "四卷本奇门典籍，详论超神接气置闰与九星八门旺相，载阴阳遁起例、吉凶格局及三奇克应。",
        "tag": "奇门正脉",
    },
    "紫微斗数全书": {
        "author": "旧题陈抟", "era": "传本", "tag": "紫微斗数",
        "intro": "维基文库三卷本，含太微赋、诸星问答、骨髓赋、安星与行限诸论。",
    },
    "梅花易数": {
        "author": "旧题邵雍", "era": "传本", "tag": "象数易学",
        "intro": "三卷本，收起卦、体用生克、互变、外应与分类占例。",
    },
    "增删卜易": {
        "author": "野鹤老人著 李文辉增删", "era": "清代", "tag": "六爻",
        "intro": "四卷本，论世应、动变、用神、月日、冲合、应期与各类占例。",
    },
    "康熙字典选字": {
        "author": "张玉书等奉敕编", "era": "清代", "tag": "文字训诂",
        "intro": "据姓名常用字表选入对应字头及异体，保留部首、卷页和释义。",
    },
    "周易": {
        "author": "历代传本", "era": "先秦", "tag": "易经",
        "intro": "上下经六十四卦，附彖、象、文言及系辞、说卦、序卦、杂卦。",
    },
}
