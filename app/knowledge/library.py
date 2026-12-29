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
def _chunks() -> list[dict[str, str]]:
    chunks: list[dict[str, str]] = []
    for book, text in load_books().items():
        title = book
        buf: list[str] = []
        buf_len = 0

        def flush() -> None:
            nonlocal buf, buf_len
            if not buf:
                return
            content = "\n".join(buf).strip()
            if content:
                # 超长段落再按句切分，便于展示与检索
                if len(content) > 1400:
                    parts = re.split(r"(?<=[。！？])", content)
                    piece = ""
                    for part in parts:
                        if len(piece) + len(part) > 900 and piece:
                            chunks.append({"book": book, "title": title, "content": piece.strip()})
                            piece = part
                        else:
                            piece += part
                    if piece.strip():
                        chunks.append({"book": book, "title": title, "content": piece.strip()})
                else:
                    chunks.append({"book": book, "title": title, "content": content})
            buf = []
            buf_len = 0

        skip_table = False
        for raw in text.splitlines():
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
                    title = line
                    continue
            if _is_heading(line) and buf_len == 0:
                title = line
                continue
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
        if pos < 0:
            if query in title:
                snippet = f"{title}：{content[:180]}" + ("…" if len(content) > 180 else "")
                results.append({
                    "id": idx,
                    "book": chunk["book"],
                    "title": title,
                    "snippet": snippet,
                    "position": 0,
                })
                if len(results) >= limit:
                    break
            continue
        # 内容命中时保留上下文片段
        start = max(0, pos - 70)
        end = min(len(content), pos + len(query) + 110)
        snippet = ("…" if start > 0 else "") + content[start:end] + ("…" if end < len(content) else "")
        results.append({
            "id": idx,
            "book": chunk["book"],
            "title": title,
            "snippet": snippet,
            "position": pos,
        })
        if len(results) >= limit:
            break
    return results


# ---------- 穷通宝鉴调候条目 ----------

@lru_cache(maxsize=1)
def _qiongtong_entries() -> dict[str, list[str]]:
    text = load_books().get("穷通宝鉴", "")
    entries: dict[str, list[str]] = {}
    current = ""
    skip_table = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "穷通宝鉴":
            continue
        if "时日月年" in line:
            skip_table = True
            continue
        if skip_table:
            if _FOUR_STEMS_RE.match(line) or _FOUR_BRANCHES_RE.match(line):
                continue
            skip_table = False
        if _HEADING_RE.match(line):
            current = _HEADING_RE.sub(lambda m: m.group(0).rstrip("：:"), line)
            entries.setdefault(current, [])
            continue
        if current:
            entries.setdefault(current, []).append(line)
    return entries


_MONTH_NAMES = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]
_SHARED_RANGES = [
    ("正二月", ("正月", "二月")),
    ("一二月", ("正月", "二月")),
    ("五六月", ("五月", "六月")),
    ("八九月", ("八月", "九月")),
    ("十一二月", ("十一月", "十二月")),
]


def _shared_month_paragraphs(paras: list[str], month_name: str) -> list[str]:
    """收集 正二月、五六月、八九月、十一二月 这类合论段落。

    若合论标记本身只是短标题，则继续带入其后紧随的分述段，
    直到遇到明确属于其他月份的段落。
    """
    result: list[str] = []
    for label, months in _SHARED_RANGES:
        if month_name not in months:
            continue
        for idx, para in enumerate(paras):
            if label not in para or "时日月年" in para:
                continue
            result.append(para)
            if len(para) <= 14 or para.rstrip().endswith(("：", ":")):
                for nxt in paras[idx + 1: idx + 4]:
                    if any(nxt.startswith(m) for m in _MONTH_NAMES if m not in months):
                        break
                    result.append(nxt)
    seen = set()
    unique = []
    for para in result:
        if para not in seen:
            seen.add(para)
            unique.append(para)
    return unique


def qiongtong_lookup(day_stem: str, month_name: str) -> dict[str, Any]:
    """按日干与月令从穷通宝鉴提取调候原文。

    只返回与所问月令直接对应的段落；若原书该月条目缺失，宁可不取，
    也不把相邻月份的条文误标为本月条文。
    """
    entries = _qiongtong_entries()
    element_map = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
    element = element_map.get(day_stem, "")
    display_title = f"{month_name}{day_stem}{element}"

    # 一、标题直接对应月令，如 正月丁火、八月辛金
    for key, paras in entries.items():
        if key.startswith(month_name + day_stem) and paras:
            return {"title": key, "paragraphs": paras[:4], "source": "穷通宝鉴"}

    month_num = _MONTH_NAMES.index(month_name) + 1
    season = "春" if month_num <= 3 else "夏" if month_num <= 6 else "秋" if month_num <= 9 else "冬"

    def _collect(paras: list[str]) -> list[str]:
        exact = [p for p in paras if (month_name + day_stem) in p]
        shared = _shared_month_paragraphs(paras, month_name)
        combined: list[str] = []
        for para in exact + shared:
            if para not in combined:
                combined.append(para)
        return combined

    # 二、季节合论，如 三春甲木、三冬乙木，段内按月分述
    season_entries = [
        (key, paras) for key, paras in entries.items()
        if key.startswith(f"三{season}{day_stem}{element}") and "总论" not in key and paras
    ]
    other_months = [m for m in _MONTH_NAMES if m != month_name]
    for key, paras in season_entries:
        combined = _collect(paras)
        if combined:
            return {"title": display_title, "paragraphs": combined[:4], "source": "穷通宝鉴"}
        generic = [
            p for p in paras
            if ("三" + season in p or (season + "月") in p)
            and not any(m in p for m in other_months)
        ]
        if generic:
            return {"title": key, "paragraphs": generic[:3], "source": "穷通宝鉴"}

    # 三、其他标题下的按月段落或合论段，如 七月丁火 下的 八九月丁火、十月戊土 下的 十一二月
    for key, paras in entries.items():
        if day_stem not in key:
            continue
        combined = _collect(paras)
        if combined:
            return {"title": display_title, "paragraphs": combined[:4], "source": "穷通宝鉴"}

    # 四、该月独立条文缺失时，回退到同季同干总结句，如「三冬丁火，甲木为尊…」
    summary_prefix = f"三{season}{day_stem}"
    summary_paras: list[str] = []
    for key, paras in entries.items():
        if day_stem not in key:
            continue
        for para in paras:
            if para.startswith(summary_prefix) and para not in summary_paras:
                summary_paras.append(para)
    if summary_paras:
        concise = [p for p in summary_paras if len(p) <= 40]
        return {"title": f"{summary_prefix}总论", "paragraphs": (concise or summary_paras)[:2], "source": "穷通宝鉴"}

    # 五、没有对应条文则留空，交由扶抑参考与其余依据处理
    return {"title": "", "paragraphs": [], "source": "穷通宝鉴"}
