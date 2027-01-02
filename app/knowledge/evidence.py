"""原行与评注的关联。保留不同说话人、不同命例的边界。"""
from __future__ import annotations

import re
from functools import lru_cache

from .corpus import corpus, source_text

_PAIR = r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]"
_CHART = re.compile(_PAIR)
_FOURTH = re.compile(_PAIR * 2)
_SECTION = re.compile(r"^[一二三四五六七八九十百]+、.{1,10}$")
# 只建立有原文锚点的对照边。两端都必须匹配，避免底本换版后串例。
_CONTRASTS = (
    (416, "逆其气势", 2782, "幸而水不通根", "同见壬戌、水不通根，须分别辨喜忌"),
    (1594, "以壬水沩药", 1606, "只换一寅字", "申金同为用，核实病药是否齐备"),
    (2830, "以辛金为用", 2842, "只换一辛字", "用神相同，原局与行运分论"),
)


@lru_cache(maxsize=1)
def _cases(text):
    rows = [""] + text.splitlines()
    groups = {}
    heading = 0
    for i in range(1, len(rows)-4):
        if _SECTION.fullmatch(rows[i].strip()):
            heading = i
        if not _CHART.fullmatch(rows[i]) or not _FOURTH.fullmatch(rows[i+3]):
            continue
        if not all(_CHART.fullmatch(r) for r in rows[i+1:i+3]):
            continue
        j = i + 4
        while j < len(rows) and (not rows[j].strip() or _CHART.fullmatch(rows[j])):
            j += 1
        if j == len(rows) or j - i > 16 or len(rows[j]) < 12:
            continue
        for n in range(i, j+1):
            groups[n] = (heading, i, j)
    return rows, groups


def _passage(name, start, end, role, digest):
    part = corpus.passage(name, start, end)
    if part["digest"] != digest:
        raise ValueError("底本已更换，请重新检索")
    return {"role": role, "start": start, "end": part["lines"][-1]["line"],
            "text": "\n".join(r["text"] for r in part["lines"])}


def related(hit):
    name, n, digest = hit["book"], hit["line"], hit["digest"]
    if hit["kind"] == "monthly":
        # 共段月令必须使用已拆出的连续原句，整行回填会把他月用神带入。
        return []
    links = []

    def add(start, end, role):
        links.append(_passage(name, start, end, role, digest))

    if name == "滴天髓":
        rows, groups = _cases(source_text(name))
        if n in groups:
            heading, start, end = groups[n]
            if n == end:
                add(start, end-1, "本例四柱及运序，第四行后两字起为运")
            else:
                add(start, end, "本例四柱、运序及整段评语")
            if heading and heading + 1 < start:
                add(heading, heading+1, "本节总论")
            if end == 416 and "逆其气势" in rows[end] and len(rows) > 430 and "若思按" in rows[429]:
                add(429, 430, "后人按语，另论交节异说")
            for a, left, b, right, why in _CONTRASTS:
                if end in (a, b) and b < len(rows) and left in rows[a] and right in rows[b]:
                    other = b if end == a else a
                    if other in groups:
                        add(groups[other][1], other, "另造对照，" + why)
            if heading and heading+3 < start and rows[heading+2].startswith("原注"):
                add(heading+2, heading+3, "原注与任氏评注")
            # 表中次序为年、月、日、时。只给同月调候的出处，不把月令常法改写为本例用神。
            if not rows[end].startswith("若思按"):
                from .library import qiongtong_lookup, _MONTH_NAMES
                branch = rows[start+1][1]
                month = _MONTH_NAMES["寅卯辰巳午未申酉戌亥子丑".index(branch)]
                doc = qiongtong_lookup(rows[start+2][0], month)
                other_book = "穷通宝鉴"
                version = corpus.catalog()[other_book]["digest"]
                for p in doc["passages"][:2]:
                    links.append(dict(book=other_book, digest=version,
                                      role=f"{month}{rows[start+2][0]}调候参照，另核全局",
                                      start=p["line"], end=p["line"], text=p["text"]))
            return links
    before, after = max(1, n-3), n+3
    part = corpus.passage(name, before, after)
    if part["digest"] != digest:
        raise ValueError("底本已更换，请重新检索")
    lines = part["lines"]
    center = lines[n-before]
    if name == "穷通宝鉴" and (center["kind"] == "chart" or "时日月年" in center["text"]):
        heads = [r["line"] for r in lines if r["line"] <= n and "时日月年" in r["text"]]
        if heads:
            first = heads[-1]
            add(first, first+2, "表头与干支行，同行下一表头另起一造")
            return links
    # 正文按原小节阅读。表格和后续小节均另起，不能当作本例的断语。
    for direction in (-1, 1):
        if direction < 0 and center["kind"] == "heading":
            continue
        pos = n - before + direction
        while 0 <= pos < len(lines):
            row = lines[pos]
            if (row["heading_line"] != center["heading_line"] or
                    row["kind"] in ("heading", "chart", "source", "blank") or "时日月年" in row["text"]):
                break
            line = row["text"].strip()
            role = "前文" if direction < 0 else "后文"
            if re.match(r"^(?:若|倘|如|或|凡|须|假如)", line):
                role += "条件"
            elif re.match(r"^(?:然|但|惟|独|反|却|不宜|切忌)", line):
                role += "转折"
            links.append(dict(role=role, start=row["line"], end=row["line"], text=row["text"]))
            pos += direction
    return sorted(links, key=lambda r: r["start"])


def format_hits(hits, budget=6000):
    """仅整段加入提示。过长材料仅给出书名、行号供按需回读。"""
    blocks, used = [], set()
    for hit in hits:
        name, n = hit["book"], hit["line"]
        key = (name, n, hit["snippet"])
        if key in used:
            continue
        used.add(key)
        digest = hit.get("digest", "")
        head = f"《{name}》{hit.get('title', '')} 第{n}行"
        if digest:
            head += f"〔版本 {digest[:12]}〕"
        groups = [(head, hit["snippet"])]
        if digest:
            for item in related(hit):
                start, end = item["start"], item["end"]
                source = item.get("book", name)
                mark = (source, start, end, item["text"])
                if mark in used:
                    continue
                used.add(mark)
                ref = str(start) if start == end else f"{start}至{end}"
                label = f"  {item['role']} 《{source}》第{ref}行"
                if "digest" in item:
                    label += f"〔版本 {item['digest'][:12]}〕"
                groups.append((label, item["text"]))
        for label, text in groups:
            line = label + " " + text
            if len(line) > budget:
                line = label + "（需回读）"
            if len(line) > budget:
                break
            blocks.append(line)
            budget -= len(line)+1
    return "\n".join(blocks)
