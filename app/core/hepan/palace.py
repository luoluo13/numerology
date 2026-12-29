"""合盘子模块：日支宫位、配偶宫与配偶星互动。"""

from __future__ import annotations

import math
from typing import Any

from . import base

ELEMENT_GENERATES = base.ELEMENT_GENERATES
ELEMENT_CONTROLS = base.ELEMENT_CONTROLS

BRANCH_RELATION_SCORE = {
    "六合": 16,
    "三合": 12,
    "半合": 10,
    "三会": 12,
    "半会": 10,
    "拱合": 2,
    "拱会": 2,
    "同支": 4,
    "相害": -8,
    "相刑": -10,
    "自刑": -8,
    "六冲": -16,
    "无合冲": 0,
}


def _clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(round(max(low, min(high, value))))


def _palace_element_note(person: dict[str, Any], palace_label: str, romantic: bool) -> tuple[str, int]:
    palace = person.get("spouse_palace", {})
    el = palace.get("element", "")
    fav = set(person.get("favorable", {}).get("elements") or [])
    avoid = set(person.get("favorable", {}).get("avoid") or [])
    if el in fav:
        effect = "亲密关系对自身有滋养作用" if romantic else "日常相处与协作较易得到滋养"
        return f"{person['name']}{palace_label}坐{palace.get('branch', '')}{el}，为命局喜用，{effect}", 5
    if el in avoid:
        effect = "亲密关系中需留意情绪与空间边界" if romantic else "日常相处中需留意节奏与空间边界"
        return f"{person['name']}{palace_label}坐{palace.get('branch', '')}{el}，为命局所忌，{effect}", -5
    return f"{person['name']}{palace_label}坐{palace.get('branch', '')}{el}，与命局喜忌关系平和", 1


def _other_day_to_palace(owner: dict[str, Any], other: dict[str, Any], palace_label: str, romantic: bool) -> tuple[str, int]:
    palace_el = owner.get("spouse_palace", {}).get("element", "")
    other_el = other.get("day_master", {}).get("element", "")
    if not palace_el or not other_el:
        return "", 0
    branch = owner.get("spouse_palace", {}).get("branch", "")
    care = "情感需求" if romantic else "日常节奏"
    if other_el == palace_el:
        return f"{other['name']}日主{other_el}与{owner['name']}{palace_label}{branch}{palace_el}同气，互动直接而亲近", 2
    if ELEMENT_GENERATES.get(other_el) == palace_el:
        return f"{other['name']}日主{other_el}生{owner['name']}{palace_label}{branch}{palace_el}，对方对{owner['name']}的{care}多有照顾", 4
    if ELEMENT_GENERATES.get(palace_el) == other_el:
        return f"{owner['name']}{palace_label}{branch}{palace_el}生{other['name']}日主{other_el}，{owner['name']}在关系中多有付出", 0
    if ELEMENT_CONTROLS.get(other_el) == palace_el:
        return f"{other['name']}日主{other_el}克{owner['name']}{palace_label}{branch}{palace_el}，对方对{owner['name']}的节奏多有约束", -4
    if ELEMENT_CONTROLS.get(palace_el) == other_el:
        return f"{owner['name']}{palace_label}{branch}{palace_el}克{other['name']}日主{other_el}，{owner['name']}在关系中对对方多有要求", -1
    return "", 0


def analyze(a: dict[str, Any], b: dict[str, Any], relations: dict[str, Any], relation_type: str) -> dict[str, Any]:
    romantic = relation_type in ("情侣", "婚姻", "通用")
    if relation_type in ("情侣", "婚姻"):
        title = "夫妻宫与配偶星"
    elif relation_type == "通用":
        title = "日支宫位与配偶星参考"
    else:
        title = "日支宫位与角色互补"

    day_branch = relations.get("day_branch", {})
    kind = day_branch.get("kind", "无合冲")
    day_kinds = day_branch.get("kinds") or ([kind] if kind and kind != "无合冲" else [])
    score = 62.0 + sum(BRANCH_RELATION_SCORE.get(k, 0) for k in day_kinds)
    palace_label = "配偶宫" if romantic else "日支宫位"

    points: list[str] = []
    highlights: list[str] = []
    cautions: list[str] = []

    palace_note_a, palace_score_a = _palace_element_note(a, palace_label, romantic)
    palace_note_b, palace_score_b = _palace_element_note(b, palace_label, romantic)
    points.extend([palace_note_a, palace_note_b])
    score += palace_score_a + palace_score_b
    for person, note, delta in ((a, palace_note_a, palace_score_a), (b, palace_note_b, palace_score_b)):
        if delta > 0:
            highlights.append(note)
        elif delta < 0:
            cautions.append(note)

    other_note_a, other_score_a = _other_day_to_palace(a, b, palace_label, romantic)
    other_note_b, other_score_b = _other_day_to_palace(b, a, palace_label, romantic)
    if other_note_a:
        points.append(other_note_a)
    if other_note_b:
        points.append(other_note_b)
    score += (other_score_a + other_score_b) / 2.0
    interaction = "情感互动中照顾与回应较自然" if romantic else "日常协作中照顾与回应较自然"
    if other_score_a + other_score_b >= 6:
        highlights.append(f"对方日主与自身{palace_label}相生相扶，{interaction}")
    elif other_score_a + other_score_b <= -6:
        cautions.append(f"对方日主与自身{palace_label}相克，相处节奏容易出现拉扯，需把需求说明白")

    star_info: dict[str, Any] = {
        "romantic": romantic,
        "a_star": a.get("spouse_star", {}),
        "b_star": b.get("spouse_star", {}),
        "a_star_in_b": False,
        "b_star_in_a": False,
        "a_star_pct_in_b": 0.0,
        "b_star_pct_in_a": 0.0,
    }
    if romantic:
        star_a = a.get("spouse_star", {})
        star_b = b.get("spouse_star", {})
        b_el = b.get("day_master", {}).get("element", "")
        a_el = a.get("day_master", {}).get("element", "")
        a_in_b = bool(star_a.get("element") and b_el == star_a.get("element"))
        b_in_a = bool(star_b.get("element") and a_el == star_b.get("element"))
        pct_a_in_b = float(b.get("element_pct", {}).get(star_a.get("element", ""), 0))
        pct_b_in_a = float(a.get("element_pct", {}).get(star_b.get("element", ""), 0))
        star_info.update({
            "a_star_in_b": a_in_b,
            "b_star_in_a": b_in_a,
            "a_star_pct_in_b": round(pct_a_in_b, 1),
            "b_star_pct_in_a": round(pct_b_in_a, 1),
        })
        star_scores: list[int] = []
        for owner, other, star, in_other, pct in (
            (a, b, star_a, a_in_b, pct_a_in_b),
            (b, a, star_b, b_in_a, pct_b_in_a),
        ):
            s = 0
            if in_other:
                s += 8
                highlights.append(f"{other['name']}日主正是{owner['name']}的{star.get('label', '配偶星')}，天然具备吸引力与角色契合")
                points.append(f"{other['name']}日主五行属{other['day_master'].get('element', '')}，正合{owner['name']}的{star.get('label', '配偶星')}")
            if pct >= 25:
                s += 4
                points.append(f"{other['name']}命局中{star.get('element', '')}气较旺，占{pct:.0f}%，对{owner['name']}的配偶星有支撑")
            elif pct >= 15:
                s += 2
                points.append(f"{other['name']}命局中{star.get('element', '')}气适中，占{pct:.0f}%，与配偶星气势相称")
            elif pct <= 6:
                s -= 3
                cautions.append(f"{owner['name']}的{star.get('label', '配偶星')}属{star.get('element', '')}，在{other['name']}命局中偏弱，关系中更需要主动表达与确认")
            star_scores.append(s)
            if float(star.get("own_weight") or 0) <= 0.5:
                cautions.append(f"{owner['name']}原局{star.get('label', '配偶星')}力量偏弱，亲密关系更依赖后天经营与沟通")
        score += sum(star_scores) / 2.0
    else:
        role_points = []
        rel = relations.get("day_master_relation", {})
        if rel.get("a_sees_b") and rel.get("b_sees_a"):
            role_points.append(f"{a['name']}视{b['name']}为{rel.get('a_sees_b')}，{b['name']}视{a['name']}为{rel.get('b_sees_a')}")
        if role_points:
            points.extend(role_points)

    if "六合" in day_kinds:
        highlights.append(f"双方日支六合，{palace_label}亲和，日常互动与共同事务较易形成默契")
    elif any(k in day_kinds for k in ("三合", "半合", "三会", "半会")):
        highlights.append(f"双方日支相合，{palace_label}有合局之象，关系粘性与共同目标较强")
    if "六冲" in day_kinds:
        if "相刑" in day_kinds:
            cautions.append(f"双方日支相冲又相刑，{palace_label}同时受冲刑，生活节奏与情绪边界容易反复拉扯")
        else:
            cautions.append(f"双方日支相冲，{palace_label}受冲，生活节奏与边界容易互相拉扯")
    if "相刑" in day_kinds:
        if "六合" in day_kinds:
            cautions.append("双方日支合中带刑，相处之中也需留意边界与情绪摩擦")
        elif "六冲" not in day_kinds:
            cautions.append("双方日支相刑，细节与情绪容易互相触动，遇事宜先安顿情绪")
    if "自刑" in day_kinds:
        cautions.append("双方日支同支自刑，容易在相似议题上反复较劲，需要给彼此留出缓冲空间")
    if "相害" in day_kinds and "六合" not in day_kinds:
        cautions.append("双方日支相害，日常容易因小事产生误会，需要把期待说清")
    if "同支" in day_kinds:
        highlights.append("双方日支同支，生活习惯与节奏相近，容易理解彼此的惯性")

    if not highlights and not cautions:
        highlights.append("双方宫位互动平和，关系质量更取决于后天沟通与共同经历")
    if not cautions:
        cautions.append("宫位层面未见明显冲突，仍宜尊重彼此独立空间")

    summary = (
        f"双方日支为{a.get('spouse_palace', {}).get('branch', '')}与{b.get('spouse_palace', {}).get('branch', '')}，"
        f"{day_branch.get('detail', '无直接合冲')}。"
        + "；".join(points[:4])
        + "。"
    )
    summary = summary.replace("。。", "。")

    score = 62.0 + 36.0 * math.tanh((score - 62.0) / 30.0)
    return {
        "title": title,
        "score": _clamp(score),
        "summary": summary,
        "day_branch_kind": kind,
        "points": points,
        "star": star_info,
        "highlights": highlights,
        "cautions": cautions,
    }
