from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from ..config import BOOK_FILES, BOOK_META
from .corpus import _HEADING_RE, corpus, source_text
from .retrieval import LINE, monthly_hits, research


def load_books() -> dict[str, str]:
    return {name: source_text(name) for name, path in BOOK_FILES.items() if path.exists()}


_FOUR_STEMS_RE = re.compile(r"^[甲乙丙丁戊己庚辛壬癸]{4}$")
_FOUR_BRANCHES_RE = re.compile(r"^[子丑寅卯辰巳午未申酉戌亥]{4}$")


def list_books() -> list[dict[str, Any]]:
    catalog = corpus.catalog()
    return [dict(name=name, **BOOK_META[name], **catalog[name]) for name in BOOK_FILES]


def search(query: str, book: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
    query = (query or "").strip()
    if not query:
        return []
    if book == "康熙字典选字" or "康熙字典" in query or LINE.search(query) or any(ch in query for ch in "《“「？?"):
        return research(query, book=book, limit=limit)
    return corpus.search(query, book, limit) or research(query, book=book, limit=limit)


# ---------- 穷通宝鉴调候条目 ----------

_MONTH_NAMES = [n + "月" for n in "正 二 三 四 五 六 七 八 九 十 十一 十二".split()]

# 本库《穷通宝鉴》逐月校读索引。冒号两端均包含，空格分月，逗号连接跨标题的段落。
_MONTH_SPANS = {
    "甲": "22:27 28,23:27 29:35 38:41 42:50,52 42:52 62 63:69 70:80 82:85 86:89 90:92",
    "乙": "98:100 101:105 106:111 118:120,132 121:123,125:132 124:132 136:139 140:146 147:149 152:153 154:161 158:159",
    "丙": "168:191 193:206 208:211 217:234 236:248 250:263 265:275 277:290 292:306 308:322 324:339 341:360",
    "丁": "364:378 380:394 396:399 402:414 416:438 440:452 455:470 456,472 456,473 488:503,507 505:507 507",
    "戊": "535,537:540 535,537:540 542:560,535 562:575 577:581 583:596 598:610 612:616 618:639 641:655 657:672 657:672",
    "己": "675:681 683:695 697:709 711:728 711:728 711:728 730:734,736:746 730:746 730:734,736:746 748:760 748:760 748:760",
    "庚": "772:785 787:803 805:816 818:822 824:829 830:845 847:850 852:866 868:881 883:894 896:909 911:921",
    "辛": "924:934 936:958 960:964 966:975 977:986 988:997 999:1009 1011:1031 1033:1049 1051:1055 1057:1061 1063:1076",
    "壬": "1090:1101 1103:1108 1110:1120 1122:1137 1139:1149 1151:1154 1156:1169 1171:1187 1189:1201 1203:1214 1216:1229 1231:1238",
    "癸": "1241:1246 1248:1260 1262:1279 1281:1283 1284:1288 1289:1297 1299:1310 1312:1320 1322:1333 1335:1347 1349:1354 1356:1363",
}


def _month_parts(number, line, month):
    """只截取连续原句，跨月段不得拼成一条引文。"""
    if number == 42:
        return ([line[:line.index("六月三伏")], line[line.index("或五月"):]] if month == 5
                else [line[:line.index("五月先")], line[line.index("六月三伏"):line.index("或五月")]])
    if number == 45:
        return [line[:line.index("五月癸")], line[line.index("五月癸"):line.index("六月庚")] if month == 5
                else line[line.index("六月庚"):line.index("用神既")], line[line.index("用神既"):]]
    if number == 456:
        start = line.index({7: "七月甲", 8: "八月甲", 9: "九月端"}[month])
        end = line.index({7: "八月甲", 8: "七八月", 9: "大抵"}[month])
        return [line[start:end]] + ([line[line.index("七八月"):line.index("九月端")]] if month < 9 else [])
    if number == 535:
        return [line[:line.index("正二月")], line[line.index("正二月"):line.index("三月先")] if month < 3
                else line[line.index("三月先"):]]
    if number == 736 and month != 9:
        return [line[:line.index("九月土")]]
    return [line]


@lru_cache(maxsize=1)
def _qiongtong_index(text: str):
    rows = {}
    heading, head_line = "", 0
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if _HEADING_RE.match(line):
            heading, head_line = line.rstrip("：:"), n
        elif line and not line.startswith("录文来源") and "时日月年" not in line and not (_FOUR_STEMS_RE.match(line) or _FOUR_BRANCHES_RE.match(line)):
            rows[n] = (heading, head_line, line)
    return rows


def qiongtong_lookup(day_stem: str, month_name: str) -> dict[str, Any]:
    month = _MONTH_NAMES.index(month_name) + 1
    rows = _qiongtong_index(source_text("穷通宝鉴"))
    passages = []
    for span in _MONTH_SPANS[day_stem].split()[month - 1].split(","):
        bounds = [int(n) for n in span.split(":")]
        for n in range(bounds[0], bounds[-1] + 1):
            if n not in rows:
                continue
            heading, line_no, line = rows[n]
            for text in _month_parts(n, line, month):
                passages.append(dict(line=n, title=heading, heading_line=line_no, text=text))
    title = passages[0]["title"] if passages else ""
    if day_stem == "丁":
        if month in (8, 9):
            title = "八九月丁火"
        elif month == 12:
            title = "三冬丁火"
    return {"title": title, "source": "穷通宝鉴",
            "month": month_name, "day_stem": day_stem, "passages": passages,
            "lines": sorted({p["line"] for p in passages}), "paragraphs": [p["text"] for p in passages]}
