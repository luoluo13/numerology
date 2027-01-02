"""先定位指定底本和行号，再用分词、概念及原句覆盖率排序候选。"""
from __future__ import annotations

import re

from .concepts import concepts, pairs
from .corpus import EDITIONS, _key, _VARIANTS, corpus

SCOPES = {
    "bazi": ("滴天髓", "穷通宝鉴", "三命通会", "千里命稿"),
    "ziwei": ("紫微斗数全书",),
    "qimen": ("奇门遁甲统宗", "遁甲演义"),
    "daliuren": ("六壬大全",),
    "meihua": ("梅花易数", "周易", "皇极经世书"),
    "liuyao": ("增删卜易", "周易"),
    "xingming": ("康熙字典选字",),
}
SCOPES["hepan"] = SCOPES["bazi"]
SIGNALS = {
    "xingming": r"康熙字典|姓名五格",
    "ziwei": r"紫微|斗数|四化|化禄|化权|化忌|化科|官禄宫|三方四正|生年忌|命宫主星",
    "qimen": r"奇门|遁甲|九星八门|[值直][符使]|阴遁|阳遁",
    "daliuren": r"六壬|三传|发用|课体|昴星|涉害|月将",
    "meihua": r"梅花易数|体卦|用卦|体用生克",
    "liuyao": r"六爻|纳甲|世爻|应爻|世应|伏神|回头[生克]",
    "bazi": r"八字|日主|日干|调候|格局用神|用神取舍|喜用神",
}
LINE = re.compile(r"第?\s*(\d{1,7})\s*(?:[-至到–]\s*(\d{1,7}))?\s*行")
_QUOTE = re.compile(r'[“「"‘](.+?)[”」"’]')
_STEM = r"[甲乙丙丁戊己庚辛壬癸]"
_ANCHOR = re.compile(r"(?:正|十[一二]?|[二三四五六七八九])月" + _STEM + r"[金木水火土]?|"
                     + _STEM + r"[子丑寅卯辰巳午未申酉戌亥木火土金水]|"
                     r"化[忌禄权科]|[\u3400-\u9fff]{2}宫|三方四正|调候|用神|身弱|身强")
_STOP = re.compile(r"请问|请查|查一下|查阅|原文|古籍|典籍|书中|书里|为什么|为何|反而|是什么意思|"
                   r"怎么|如何|解释|分析|对比|有什么|根据|结合|解读|这个|我的|命主|里的|说的|[吗呢的了在里与和及]")


def scope(query: str, technique: str = "", book: str | None = None) -> list[str]:
    query = query.translate(_VARIANTS)
    if book and book != "全部":
        return [book] if book in corpus.books else []
    if "康熙字典" in query:
        return ["康熙字典选字"]
    named = [b for b in corpus.books if b in query]
    if named:
        return named
    if any(t not in corpus.books for t in re.findall("《([^》]+)》", query)):
        return []
    techniques = [tech for tech, pat in SIGNALS.items() if re.search(pat, query)]
    if not techniques:
        techniques = [technique] if technique in SCOPES else []
    if not techniques:
        return list(corpus.books)
    return list(dict.fromkeys(b for tech in techniques for b in SCOPES[tech] if b in corpus.books))


def _hit(row):
    item = dict(row)
    name, n = item["book"], item["line"]
    snippet = item.pop("raw").strip()
    return dict(**item, id=f"{name}:{n}", snippet=snippet, position=0)


def by_line(name: str, start: int, end: int):
    if start < 1 or end < start or end - start > 60:
        return []
    try:
        part = corpus.passage(name, start, end)
    except ValueError:
        return []
    return [_hit(dict(book=name, line=r["line"], kind=r["kind"], raw=r["text"],
                      title=r["title"], heading_line=r["heading_line"], digest=part["digest"]))
            for r in part["lines"]]


def _rank(query, names, limit):
    quoted = _QUOTE.findall(query)
    for name in names:
        query = query.replace(name, " ")
    if not quoted:
        query = re.sub(r"紫微斗数|梅花易数|奇门遁甲|大六壬|六爻|八字", " ", query)
    query = query.replace("《", "").replace("》", "")
    key = _key(" ".join(quoted) if quoted else query)
    if not key:
        return []
    terms = list(dict.fromkeys(pairs(_STOP.sub(" ", key))))[:36]
    tags = concepts(key)
    anchors = set(_ANCHOR.findall(key))
    if not terms and not tags:
        return [h for name in names for h in corpus.search(key, name, limit)][:limit] if len(key) == 1 else []
    match = "words : (" + " OR ".join(terms + ["义" + t for t in sorted(tags)]) + ")"
    # 书名只来自登记的配置，不允许将用户的 FTS 表达式传给数据库。
    match += " AND book : (" + " OR ".join('"' + n.replace('"', '""') + '"' for n in names) + ")"
    with corpus.connect() as db:
        rows = db.execute("""SELECT p.book,line,raw,folded,kind,title,heading_line,digest
            FROM terms JOIN passages p ON p.rowid=terms.rowid JOIN sources s ON s.book=p.book
            WHERE terms MATCH ? AND p.kind NOT IN ('blank','source')
            ORDER BY bm25(terms,1,0) LIMIT ?""", (match, max(180, limit * 8))).fetchall()
    ranked = []
    for i, row in enumerate(rows):
        item = dict(row)
        text = item.pop("folded")
        same = sum(term in text for term in terms)
        shared = sorted(concepts(text) & tags)
        literal = key in text
        if quoted and not any(_key(q) in text for q in quoted):
            continue
        if not literal and not shared and same < min(2, len(terms)):
            continue
        matched = sum(a in text for a in anchors)
        score = (100 * literal + 10 * matched + 5 * len(shared) + 3 * same +
                 2 * sum(a in row["title"] for a in anchors) + 3 / (1 + i))
        if "逆势" in shared and any(t in text for t in ("逆其气势", "逆其性", "逆势", "反凶")):
            score += 4
        if item["kind"] == "heading" and any(a in text for a in anchors):
            score += 4
        if text.startswith("问") and any(a in text for a in anchors):
            score += 8
        if item["kind"] == "text":
            score += 1
        ranked.append((score, dict(_hit(item), concepts=shared)))
    ranked.sort(key=lambda hit: -hit[0])
    if not ranked:
        return []
    # 跨典籍时先取各书有实质相关性的材料，随后按相关度补齐。
    seen, first, rest = set(), [], []
    for score, hit in ranked:
        if score < ranked[0][0] * .38:
            break
        if hit["book"] not in seen and score >= ranked[0][0] * .55:
            first.append(hit)
            seen.add(hit["book"])
        else:
            rest.append(hit)
    return (first + rest)[:limit]


def research(query: str, technique="", *, book=None, limit=6, allowed=None):
    query = query.strip()[:400].translate(_VARIANTS)
    names = scope(query, technique, book)
    if allowed is not None:
        names = [name for name in names if name in allowed]
    if not query or not names or limit <= 0:
        return []
    match = LINE.search(query)
    if match:
        if len(names) != 1:
            return []
        return by_line(names[0], int(match[1]), int(match[2] or match[1]))[:limit]
    if len(names) > 1 and "康熙字典选字" in names:
        names.remove("康熙字典选字")
    if names == ["康熙字典选字"]:
        word = re.sub(r"康熙字典选字|康熙字典|的含义|字义|字意|怎么解释|怎么说|如何解释|这个字|请查", "", query)
        word = re.sub(r"[《》“”「」？?\s]", "", word)
        if len(word) == 2 and word.endswith("字"):
            word = word[0]
        return entries(word)[:limit]
    month = re.search(r"(正|十[一二]?|[二三四五六七八九])月(" + _STEM + ")", query)
    if month and names == ["穷通宝鉴"] and not _QUOTE.search(query):
        from .library import qiongtong_lookup
        return monthly_hits(qiongtong_lookup(month[2], month[1] + "月"))[:limit]
    return _rank(query, names, limit)


def monthly_hits(doc):
    name = "穷通宝鉴"
    digest = corpus.catalog()[name]["digest"]
    return [dict(book=name, line=p["line"], title=p["title"], snippet=p["text"],
                 kind="monthly", digest=digest, position=0, id=f"{name}:{p['line']}:{i}")
            for i, p in enumerate(doc["passages"])]


def entries(word):
    name = "康熙字典选字"
    index = EDITIONS[name]["entries"]
    hits = []
    for char in dict.fromkeys(word[:6]):
        candidates = index.get(char.translate(_VARIANTS), [])
        rows = [h for n in candidates for h in by_line(name, n, n)]
        hits.extend([h for h in rows if h["title"] == char] or rows)
    return hits
