"""合盘子模块：日主十神、天干五合、地支六合六冲刑害与三合三会。"""

from __future__ import annotations

import math
from typing import Any

from .. import bazi

STEM_COMBOS = {
    ("甲", "己"): "土",
    ("乙", "庚"): "金",
    ("丙", "辛"): "水",
    ("丁", "壬"): "木",
    ("戊", "癸"): "火",
}
STEM_CLASHES = {("甲", "庚"), ("乙", "辛"), ("丙", "壬"), ("丁", "癸")}

BRANCH_LIUHE = {
    ("子", "丑"): "土",
    ("寅", "亥"): "木",
    ("卯", "戌"): "火",
    ("辰", "酉"): "金",
    ("巳", "申"): "水",
    ("午", "未"): "土",
}
BRANCH_CHONG = {
    ("子", "午"), ("丑", "未"), ("寅", "申"),
    ("卯", "酉"), ("辰", "戌"), ("巳", "亥"),
}
BRANCH_HAI = {
    ("子", "未"), ("丑", "午"), ("寅", "巳"),
    ("卯", "辰"), ("申", "亥"), ("酉", "戌"),
}
BRANCH_XING = {
    ("寅", "巳"), ("巳", "申"), ("申", "寅"),
    ("丑", "戌"), ("戌", "未"), ("未", "丑"),
    ("子", "卯"), ("卯", "子"),
}
SELF_XING = {"辰", "午", "酉", "亥"}
WANG_BRANCHES = {"子", "午", "卯", "酉"}
SANHUI_WANG = {"木": "卯", "火": "午", "金": "酉", "水": "子"}

SANHE = {
    "水": ["申", "子", "辰"],
    "木": ["亥", "卯", "未"],
    "火": ["寅", "午", "戌"],
    "金": ["巳", "酉", "丑"],
}
SANHUI = {
    "木": ["寅", "卯", "辰"],
    "火": ["巳", "午", "未"],
    "金": ["申", "酉", "戌"],
    "水": ["亥", "子", "丑"],
}


def _clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(round(max(low, min(high, value))))


def _is_pair(x: str, y: str, pairs: set[tuple[str, str]] | dict[tuple[str, str], str]) -> bool:
    return (x, y) in pairs or (y, x) in pairs


def _map_pair(x: str, y: str, mapping: dict[tuple[str, str], str]) -> str:
    if (x, y) in mapping:
        return mapping[(x, y)]
    if (y, x) in mapping:
        return mapping[(y, x)]
    return ""


def _stem_relation(x: str, y: str) -> dict[str, Any]:
    el = _map_pair(x, y, STEM_COMBOS)
    if el:
        return {"kind": "天干五合", "element": el, "positive": True, "detail": f"{x}与{y}相合，合化方向为{el}"}
    if _is_pair(x, y, STEM_CLASHES):
        return {"kind": "天干相冲", "element": "", "positive": False, "detail": f"{x}与{y}相冲"}
    if x == y:
        return {"kind": "同气", "element": "", "positive": None, "detail": f"{x}与{y}同气"}
    return {"kind": "无合冲", "element": "", "positive": None, "detail": f"{x}与{y}无直接合冲"}


def _branch_relations(x: str, y: str) -> list[dict[str, Any]]:
    """返回两支之间全部成立的关系，合中带刑与冲刑并见需同时保留。"""
    if not x or not y:
        return []
    out: list[dict[str, Any]] = []
    el = _map_pair(x, y, BRANCH_LIUHE)
    if el:
        out.append({"kind": "六合", "element": el, "positive": True, "detail": f"{x}与{y}相合，合化方向为{el}"})
    if _is_pair(x, y, BRANCH_CHONG):
        out.append({"kind": "六冲", "element": "", "positive": False, "detail": f"{x}与{y}相冲"})
    if _is_pair(x, y, BRANCH_XING):
        out.append({"kind": "相刑", "element": "", "positive": False, "detail": f"{x}与{y}相刑"})
    if x == y and x in SELF_XING:
        out.append({"kind": "自刑", "element": "", "positive": False, "detail": f"{x}与{y}同支自刑"})
    if _is_pair(x, y, BRANCH_HAI):
        out.append({"kind": "相害", "element": "", "positive": False, "detail": f"{x}与{y}相害"})
    if x == y and not out:
        out.append({"kind": "同支", "element": "", "positive": None, "detail": f"{x}与{y}同支"})
    if x != y:
        for group_el, group in SANHE.items():
            if x in group and y in group:
                if x in WANG_BRANCHES or y in WANG_BRANCHES:
                    out.append({"kind": "半合", "element": group_el, "positive": True, "detail": f"{x}与{y}半合{group_el}局"})
                else:
                    out.append({"kind": "拱合", "element": group_el, "positive": None, "detail": f"{x}与{y}拱合{group_el}局"})
        for group_el, group in SANHUI.items():
            if x in group and y in group:
                if SANHUI_WANG.get(group_el) in (x, y):
                    out.append({"kind": "半会", "element": group_el, "positive": True, "detail": f"{x}与{y}半会{group_el}方"})
                else:
                    out.append({"kind": "拱会", "element": group_el, "positive": None, "detail": f"{x}与{y}拱会{group_el}方"})
    return out


def _day_branch_summary(relations: list[dict[str, Any]], x: str, y: str) -> dict[str, Any]:
    if not relations:
        return {
            "kind": "无合冲",
            "kinds": [],
            "positive": None,
            "element": "",
            "detail": f"{x}与{y}无直接合冲",
        }
    kinds = [r["kind"] for r in relations]
    if "六冲" in kinds and "相刑" in kinds:
        label = "冲刑"
    elif "六合" in kinds and "相刑" in kinds:
        label = "合中带刑"
    elif "相刑" in kinds and "相害" in kinds:
        label = "刑害"
    elif "相害" in kinds and "半会" in kinds:
        label = "害会"
    else:
        label = kinds[0]
    positives = [r["positive"] for r in relations]
    if any(p is True for p in positives) and any(p is False for p in positives):
        positive: bool | None = None
    elif any(p is True for p in positives):
        positive = True
    elif any(p is False for p in positives):
        positive = False
    else:
        positive = None
    element = next((r["element"] for r in relations if r.get("element")), "")
    detail = "；".join(r["detail"] for r in relations)
    return {"kind": label, "kinds": kinds, "positive": positive, "element": element, "detail": detail}


def _day_element_sentence(a: dict[str, Any], b: dict[str, Any]) -> str:
    a_el = a["day_master"]["element"]
    b_el = b["day_master"]["element"]
    a_name = a["name"]
    b_name = b["name"]
    if a_el == b_el:
        return f"两位日主同属{a_el}，同气相求，容易理解彼此的节奏与坚持。"
    if bazi.ELEMENT_GENERATES[a_el] == b_el:
        return f"{a_name}日主{a_el}生{b_name}日主{b_el}，前者对后者多有生扶与付出。"
    if bazi.ELEMENT_GENERATES[b_el] == a_el:
        return f"{b_name}日主{b_el}生{a_name}日主{a_el}，前者对后者多有生扶与付出。"
    if bazi.ELEMENT_CONTROLS[a_el] == b_el:
        return f"{a_name}日主{a_el}克{b_name}日主{b_el}，前者对后者多有约束与引导。"
    return f"{b_name}日主{b_el}克{a_name}日主{a_el}，前者对后者多有约束与引导。"


def _double(left, right):
    """逐柱比对《三命通会》740 行，记录双合结构与干扰，不据此认定成化。"""
    def xun(p):
        return (bazi.cal.BRANCHES.index(p["branch"]) - bazi.cal.STEMS.index(p["stem"])) % 12

    results = []
    po = set(zip("子丑寅卯巳未", "酉辰亥午申戌"))
    for a in left:
        for b in right:
            if not (_is_pair(a["stem"], b["stem"], STEM_COMBOS)
                    and _is_pair(a["branch"], b["branch"], BRANCH_LIUHE)):
                continue
            same = xun(a) == xun(b)
            breaks = []
            if _is_pair(a["branch"], b["branch"], BRANCH_XING):
                breaks.append("合中带刑")
            for side, pillars in (("甲方", left), ("乙方", right)):
                for other in pillars:
                    if other is a or other is b:
                        continue
                    for target in (a, b):
                        for tag, pairs in (("冲", BRANCH_CHONG), ("破", po), ("刑", BRANCH_XING)):
                            if _is_pair(other["branch"], target["branch"], pairs):
                                breaks.append(side + other["label"] + other["gz"] + tag + target["gz"])
                        if other["stem"] == target["stem"]:
                            breaks.append(side + other["label"] + other["gz"] + "争合")
            results.append(dict(pair=f"甲方{a['label']}{a['gz']}与乙方{b['label']}{b['gz']}",
                                same_xun=same, xun=["甲" + bazi.cal.BRANCHES[xun(p)] for p in (a, b)],
                                breaks=breaks, extra_points=0))
    return results


def analyze(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    a_pillars = a.get("pillars", [])
    b_pillars = b.get("pillars", [])
    fav_a = set(a.get("favorable", {}).get("elements") or [])
    fav_b = set(b.get("favorable", {}).get("elements") or [])
    avoid_a = set(a.get("favorable", {}).get("avoid") or [])
    avoid_b = set(b.get("favorable", {}).get("avoid") or [])

    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str, str]] = set()

    def add_item(kind: str, positive: bool | None, pa: dict[str, Any], pb: dict[str, Any], relation: str, detail: str, weight: float, focus: str = "") -> None:
        key = (kind, pa.get("label", ""), pa.get("gz", ""), pb.get("label", ""), pb.get("gz", ""))
        if key in seen:
            return
        seen.add(key)
        items.append({
            "kind": kind,
            "positive": positive,
            "a_pillar": pa.get("label", ""),
            "a_char": pa.get("stem", "") if "stem" in kind or kind in ("天干五合", "天干相冲", "同气") else pa.get("branch", ""),
            "b_pillar": pb.get("label", ""),
            "b_char": pb.get("stem", "") if "stem" in kind or kind in ("天干五合", "天干相冲", "同气") else pb.get("branch", ""),
            "relation": relation,
            "detail": detail,
            "weight": weight,
            "focus": focus,
        })

    # 天干关系
    for pa in a_pillars:
        for pb in b_pillars:
            rel = _stem_relation(pa["stem"], pb["stem"])
            if rel["kind"] in ("无合冲",):
                continue
            is_day = pa.get("key") == "day" and pb.get("key") == "day"
            weight = 0.0
            if rel["kind"] == "天干五合":
                weight = 8 if is_day else 4
            elif rel["kind"] == "天干相冲":
                weight = -8 if is_day else -5
            elif rel["kind"] == "同气":
                weight = 2 if is_day else 1
            add_item(
                rel["kind"], rel["positive"], pa, pb, rel["kind"],
                f"{a['name']}{pa['label']}{pa['stem']}与{b['name']}{pb['label']}{pb['stem']}{rel['detail'][3:]}",
                weight, "日柱" if is_day else "",
            )

    a_branches = [(p.get("label", ""), p.get("branch", "")) for p in a_pillars]
    b_branches = [(p.get("label", ""), p.get("branch", "")) for p in b_pillars]
    a_branch_set = {br for _, br in a_branches}
    b_branch_set = {br for _, br in b_branches}
    combined = a_branch_set | b_branch_set

    def full_group_cross(group: list[str]) -> bool:
        present = [br for br in group if br in combined]
        if len(present) < 3:
            return False
        a_in = [br for br in present if br in a_branch_set]
        b_in = [br for br in present if br in b_branch_set]
        return bool(a_in and b_in and len(a_in) < 3 and len(b_in) < 3)

    # 地支关系，半合与半会统一放到后面的合局段落按组计算，避免同一局重复计数
    for pa in a_pillars:
        for pb in b_pillars:
            rels = _branch_relations(pa["branch"], pb["branch"])
            if not rels:
                continue
            is_day = pa.get("key") == "day" and pb.get("key") == "day"
            for rel in rels:
                if rel["kind"] in ("半合", "半会", "拱合", "拱会"):
                    continue
                weight = 0.0
                if rel["kind"] == "六合":
                    weight = 8 if is_day else 5
                elif rel["kind"] == "六冲":
                    weight = -10 if is_day else -7
                elif rel["kind"] == "相刑":
                    weight = -7 if is_day else -5
                elif rel["kind"] == "自刑":
                    weight = -5 if is_day else -3
                elif rel["kind"] == "相害":
                    weight = -6 if is_day else -4
                elif rel["kind"] == "同支":
                    weight = 3 if is_day else 1
                add_item(
                    rel["kind"], rel["positive"], pa, pb, rel["kind"],
                    f"{a['name']}{pa['label']}{pa['branch']}与{b['name']}{pb['label']}{pb['branch']}{rel['detail'][3:]}",
                    weight, "日柱" if is_day else "",
                )

    # 跨盘三合局与三会方：完整成局须双方分占三支，否则按跨盘两支取半合或拱合
    for group_el, group in SANHE.items():
        present = [br for br in group if br in combined]
        if len(present) < 2:
            continue
        a_in = [br for br in group if br in a_branch_set]
        b_in = [br for br in group if br in b_branch_set]
        cross_pairs = [(x, y) for x in a_in for y in b_in if x != y]
        if not cross_pairs:
            continue
        if len(present) == 3 and full_group_cross(group):
            kind, weight, label = "三合", 7.0, "、".join(present)
        else:
            chosen = next((p for p in cross_pairs if p[0] in WANG_BRANCHES or p[1] in WANG_BRANCHES), cross_pairs[0])
            if chosen[0] in WANG_BRANCHES or chosen[1] in WANG_BRANCHES:
                kind, weight = "半合", 3.0
            else:
                kind, weight = "拱合", 1.0
            label = "、".join(chosen)
        if group_el in fav_a or group_el in fav_b:
            weight += 1.0
        elif group_el in avoid_a and group_el in avoid_b:
            weight -= 3.0
        items.append({
            "kind": kind,
            "positive": kind in ("三合", "半合"),
            "a_pillar": "命局",
            "a_char": "",
            "b_pillar": "命局",
            "b_char": "",
            "relation": kind,
            "detail": f"双方命局跨盘合见{label}，构成{group_el}{kind}局",
            "weight": weight,
            "focus": "合局",
        })
    for group_el, group in SANHUI.items():
        present = [br for br in group if br in combined]
        if len(present) < 2:
            continue
        a_in = [br for br in group if br in a_branch_set]
        b_in = [br for br in group if br in b_branch_set]
        cross_pairs = [(x, y) for x in a_in for y in b_in if x != y]
        if not cross_pairs:
            continue
        if len(present) == 3 and full_group_cross(group):
            kind, weight, label = "三会", 7.0, "、".join(present)
        else:
            chosen = next((p for p in cross_pairs if SANHUI_WANG.get(group_el) in p), cross_pairs[0])
            if SANHUI_WANG.get(group_el) in chosen:
                kind, weight = "半会", 3.0
            else:
                kind, weight = "拱会", 1.0
            label = "、".join(chosen)
        if group_el in fav_a or group_el in fav_b:
            weight += 1.0
        elif group_el in avoid_a and group_el in avoid_b:
            weight -= 3.0
        items.append({
            "kind": kind,
            "positive": kind in ("三会", "半会"),
            "a_pillar": "命局",
            "a_char": "",
            "b_pillar": "命局",
            "b_char": "",
            "relation": kind,
            "detail": f"双方命局跨盘合见{label}，构成{group_el}{kind}方",
            "weight": weight,
            "focus": "合局",
        })

    # 日柱专论
    a_day = next((p for p in a_pillars if p.get("key") == "day"), {})
    b_day = next((p for p in b_pillars if p.get("key") == "day"), {})
    day_stem_rel = _stem_relation(a_day.get("stem", ""), b_day.get("stem", ""))
    day_branch_rels = _branch_relations(a_day.get("branch", ""), b_day.get("branch", ""))
    day_branch_rel = _day_branch_summary(day_branch_rels, a_day.get("branch", ""), b_day.get("branch", ""))
    a_sees_b = bazi.ten_god(a_day.get("stem", ""), b_day.get("stem", ""))
    b_sees_a = bazi.ten_god(b_day.get("stem", ""), a_day.get("stem", ""))

    day_summary = (
        f"{_day_element_sentence(a, b)}"
        f"以十神论，{a['name']}视{b['name']}为{a_sees_b}，{b['name']}视{a['name']}为{b_sees_a}。"
        f"日干层面，{day_stem_rel['detail']}；日支层面，{day_branch_rel['detail']}。"
    )

    net = sum(float(it.get("weight") or 0) for it in items)
    score = 62.0 + 36.0 * math.tanh(net / 30.0)

    relation_counts: dict[str, int] = {}
    for it in items:
        relation_counts[it["kind"]] = relation_counts.get(it["kind"], 0) + 1

    highlights: list[str] = []
    cautions: list[str] = []
    if day_stem_rel["kind"] == "天干五合":
        highlights.append("双方日干相合，日主亲近感较强，容易在相处中形成默契")
    elif day_stem_rel["kind"] == "天干相冲":
        cautions.append("双方日干相冲，核心观念与处事立场容易正面碰撞，需要给彼此留出缓冲空间")

    positive_items = [it for it in items if it.get("positive") is True]
    negative_items = [it for it in items if it.get("positive") is False]
    if positive_items:
        day_or_combo = [it for it in positive_items if it.get("focus") in ("日柱", "合局") or it["kind"] == "六合"]
        if day_or_combo:
            highlights.append("四柱多见合象，彼此吸引与协作的切入点较多")
    if negative_items:
        if len(negative_items) >= 4:
            cautions.append("双方四柱冲刑害较多，摩擦点相对集中，宜建立稳定的沟通与复盘习惯")
        elif not any(it.get("focus") == "日柱" for it in negative_items):
            cautions.append("四柱之间虽有少量冲刑害，但未直接落在日柱，多属日常磨合而非根本冲突")
    else:
        highlights.append("四柱之间未见明显冲刑害，关系基底较为平和")

    if not highlights and not cautions:
        highlights.append("双方日主与四柱关系平和，相处以自然磨合为主")
    if not cautions:
        cautions.append("合冲之象不重，仍宜在现实相处中保持坦诚与边界")

    return {
        "score": _clamp(score),
        "summary": day_summary,
        "items": items,
        "double": _double(a_pillars, b_pillars),
        "net": net,
        "relation_counts": relation_counts,
        "day_master_relation": {
            "a_sees_b": a_sees_b,
            "b_sees_a": b_sees_a,
            "stem_kind": day_stem_rel["kind"],
            "stem_detail": day_stem_rel["detail"],
            "branch_kind": day_branch_rel["kind"],
            "branch_detail": day_branch_rel["detail"],
            "element_relation": _day_element_sentence(a, b),
        },
        "day_stem": day_stem_rel,
        "day_branch": day_branch_rel,
        "highlights": highlights,
        "cautions": cautions,
    }
