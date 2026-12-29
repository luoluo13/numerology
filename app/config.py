from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "numerology.db"

HOST = "127.0.0.1"
PORT = 1234

BOOK_FILES = {
    "三命通会": BASE_DIR / "三命通会.txt",
    "滴天髓": BASE_DIR / "滴天髓.txt",
    "穷通宝鉴": BASE_DIR / "穷通宝鉴.txt",
    "千里命稿": BASE_DIR / "千里命稿（韦千里）.txt",
    "皇极经世书": BASE_DIR / "皇极经世书（邵雍）.txt",
    "六壬大全": BASE_DIR / "六壬大全.txt",
}

DEFAULT_SETTINGS = {
    "api_base": "",
    "api_key": "",
    "model": "",
    "temperature": 0.7,
    "max_tokens": 1600,
    "stream": True,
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
        "desc": "以月将加时起天地盘，立四课取三传，布十二天将，依九宗门定课体，断事之吉凶成败。",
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
}
