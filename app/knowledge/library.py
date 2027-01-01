from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from ..config import BOOK_FILES, BOOK_META

_PUNCT_END = "。！？；：，、）)】》”’…"
_HEADING_RE = re.compile(
    r"^(?:三[春夏秋冬][甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"(?:正|二|三|四|五|六|七|八|九|十|十一|十二)月[甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"论[木火土金水]|论[甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"三[春夏秋冬][甲乙丙丁戊己庚辛壬癸][木火土金水]总论)[：:]?$"
)


@lru_cache(maxsize=1)
def load_books() -> dict[str, str]:
    books: dict[str, str] = {}
    for name, path in BOOK_FILES.items():
        if path.exists():
            text = path.read_text(encoding="utf-8-sig", errors="ignore")
            text = text.replace("\u3000", " ").replace("\ufeff", "")
            books[name] = text
    return books


_FOUR_STEMS_RE = re.compile(r"^[甲乙丙丁戊己庚辛壬癸]{4}$")
_FOUR_BRANCHES_RE = re.compile(r"^[子丑寅卯辰巳午未申酉戌亥]{4}$")


def _is_heading(line: str) -> bool:
    if not line or len(line) > 18:
        return False
    if line[-1] in _PUNCT_END:
        return False
    if line.startswith(("〈", "（", "(", "http", "原文", "阐微", "录文")):
        return False
    if "时日月年" in line or _FOUR_STEMS_RE.match(line) or _FOUR_BRANCHES_RE.match(line):
        return False
    return True


@lru_cache(maxsize=1)
def _chunks() -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for book, text in load_books().items():
        title = book
        buf: list[str] = []
        buf_len = 0

        numbers = []
        title_line = 0

        def flush() -> None:
            nonlocal buf, buf_len
            if not buf:
                return
            content = "\n".join(buf).strip()
            chunks.append({"book": book, "title": title, "content": content,
                           "numbers": numbers.copy(), "title_line": title_line})
            numbers.clear()
            buf = []
            buf_len = 0

        skip_table = False
        for number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line:
                continue
            if "时日月年" in line:
                skip_table = True
                continue
            if skip_table:
                if _FOUR_STEMS_RE.match(line) or _FOUR_BRANCHES_RE.match(line):
                    continue
                skip_table = False
            if _is_heading(line) and buf_len > 0:
                # 若当前缓冲已经很长，或者该短行明显是新标题，则开新段
                if buf_len > 120 or len(line) <= 14:
                    flush()
                    title, title_line = line, number
                    continue
            if _is_heading(line) and buf_len == 0:
                title, title_line = line, number
                continue
            numbers.append(number)
            buf.append(line)
            buf_len += len(line)
            if buf_len > 1200:
                flush()
        flush()
    return chunks


def list_books() -> list[dict[str, Any]]:
    books = load_books()
    result = []
    for name, meta in BOOK_META.items():
        text = books.get(name, "")
        result.append({
            "name": name,
            **meta,
            "chars": len(text),
            "sections": sum(1 for c in _chunks() if c["book"] == name),
        })
    return result


def search(query: str, book: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
    query = (query or "").strip()
    if not query:
        return []
    results: list[dict[str, Any]] = []
    for idx, chunk in enumerate(_chunks()):
        if book and book != "全部" and chunk["book"] != book:
            continue
        content = chunk["content"]
        title = chunk["title"]
        pos = content.find(query)
        if pos < 0 and query not in title:
            continue
        offset = content.count("\n", 0, max(0, pos))
        number = chunk["numbers"][offset]
        snippet = content.splitlines()[offset]
        if pos < 0:
            snippet = title + "\n" + snippet
            number = chunk["title_line"] or number
        results.append({
            "id": idx,
            "book": chunk["book"],
            "title": title,
            "snippet": snippet,
            "position": max(0, pos), "line": number,
        })
        if len(results) >= limit:
            break
    return results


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
    "癸": "1241:1246 1248:1260 1262:1279 1281:1283 1284:1288 1289:1297 1299:1310 1312:1320 1322:1333 1335:1347 1349:1354 1356:1370",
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
def _qiongtong_index():
    rows = {}
    heading, head_line = "", 0
    for n, raw in enumerate(load_books().get("穷通宝鉴", "").splitlines(), 1):
        line = raw.strip()
        if _HEADING_RE.match(line) or n in (471, 536, 656):
            heading, head_line = line.rstrip("：:"), n
        elif line and "时日月年" not in line and not (_FOUR_STEMS_RE.match(line) or _FOUR_BRANCHES_RE.match(line)):
            rows[n] = (heading, head_line, line)
    return rows


def qiongtong_lookup(day_stem: str, month_name: str) -> dict[str, Any]:
    month = _MONTH_NAMES.index(month_name) + 1
    rows = _qiongtong_index()
    passages = []
    for span in _MONTH_SPANS[day_stem].split()[month - 1].split(","):
        bounds = [int(n) for n in span.split(":")]
        for n in range(bounds[0], bounds[-1] + 1):
            if n not in rows:
                continue
            heading, line_no, line = rows[n]
            for text in _month_parts(n, line, month):
                passages.append(dict(line=n, title=heading, heading_line=line_no, text=text))
    return {"title": passages[0]["title"] if passages else "", "source": "穷通宝鉴",
            "month": month_name, "day_stem": day_stem, "passages": passages,
            "lines": sorted({p["line"] for p in passages}), "paragraphs": [p["text"] for p in passages]}
