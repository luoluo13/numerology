"""合盘子模块：五行互补与喜忌冲突分析。"""

from __future__ import annotations

from typing import Any

ELEMENTS = ["木", "火", "土", "金", "水"]


def _clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(round(max(low, min(high, value))))


def _support(pct_other: dict[str, float], needed: list[str]) -> float:
    if not needed:
        return 50.0
    values = [min(100.0, float(pct_other.get(el, 0)) * 3.0) for el in needed]
    return sum(values) / len(values)


def _conflict(pct_other: dict[str, float], avoid: list[str]) -> float:
    if not avoid:
        return 0.0
    values = [min(100.0, float(pct_other.get(el, 0)) * 3.0) for el in avoid]
    return sum(values) / len(values)


def analyze(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    pct_a = a.get("element_pct", {})
    pct_b = b.get("element_pct", {})
    fav_a = list(a.get("favorable", {}).get("elements") or [])
    fav_b = list(b.get("favorable", {}).get("elements") or [])
    avoid_a = list(a.get("favorable", {}).get("avoid") or [])
    avoid_b = list(b.get("favorable", {}).get("avoid") or [])

    # 保留既有逐元素等权平均，拆出每项在互补分中的实际贡献。
    details = []
    for role, person, pct, needed in (("甲方", a, pct_b, fav_a), ("乙方", b, pct_a, fav_b)):
        for el in needed:
            details.append(dict(role=role, element=el,
                                use="主用" if el in person["favorable"]["primary"] else "次用",
                                pct=pct.get(el, 0), contribution=_support(pct, [el]) / (2 * len(needed))))
    support_a = _support(pct_b, fav_a)
    support_b = _support(pct_a, fav_b)
    mutual_support = (support_a + support_b) / 2
    conflict_a = _conflict(pct_b, avoid_a)
    conflict_b = _conflict(pct_a, avoid_b)
    conflict = (conflict_a + conflict_b) / 2

    diff = sum(abs(float(pct_a.get(el, 0)) - float(pct_b.get(el, 0))) for el in ELEMENTS)
    similarity = max(0.0, 100.0 - diff / 2.0)

    score = _clamp(0.65 * mutual_support + 0.15 * similarity + 0.20 * (100 - conflict))

    shared_favorable = [el for el in fav_a if el in fav_b]
    shared_avoid = [el for el in avoid_a if el in avoid_b]
    conflicts: list[dict[str, Any]] = []
    for el in avoid_a:
        pct = float(pct_b.get(el, 0))
        if pct >= 20:
            conflicts.append({
                "element": el,
                "side": b.get("name", "对方"),
                "against": a.get("name", "命主"),
                "pct": round(pct, 1),
                "note": f"{el}为{a.get('name', '命主')}所忌，而在{b.get('name', '对方')}命局中占{pct:.0f}%",
            })
    for el in avoid_b:
        pct = float(pct_a.get(el, 0))
        if pct >= 20:
            conflicts.append({
                "element": el,
                "side": a.get("name", "对方"),
                "against": b.get("name", "命主"),
                "pct": round(pct, 1),
                "note": f"{el}为{b.get('name', '命主')}所忌，而在{a.get('name', '对方')}命局中占{pct:.0f}%",
            })

    highlights: list[str] = []
    cautions: list[str] = []
    if mutual_support >= 65:
        highlights.append("双方五行喜用互补度较高，彼此命局能补足对方所需")
    elif mutual_support >= 50:
        highlights.append("双方五行有一定互补，日常相处能彼此照应")
    else:
        cautions.append("双方喜用互补偏弱，生活节奏与情绪需求需要更多主动协调")
    if shared_favorable:
        highlights.append(f"共同喜用为{'、'.join(shared_favorable)}，价值取向与生活偏好较易一致")
    if similarity >= 78:
        highlights.append("双方五行分布相近，处事节奏与理解方式容易同频")
    elif similarity <= 45:
        cautions.append("双方五行分布差异较大，思维方式与做事节奏可能需要磨合")
    if conflicts:
        cautions.append("；".join(c["note"] for c in conflicts[:2]) + "，相关议题宜多沟通")
    elif conflict < 15:
        highlights.append("双方忌神叠加较少，相处中较少出现明显的五行掣肘")

    fav_text_a = "、".join(fav_a) or "五行平和"
    fav_text_b = "、".join(fav_b) or "五行平和"
    avoid_text_a = "、".join(avoid_a) or "无显著所忌"
    avoid_text_b = "、".join(avoid_b) or "无显著所忌"
    summary = (
        f"{a.get('name', '甲')}喜用偏向{fav_text_a}，{b.get('name', '乙')}命局中这些五行提供的补益度约{support_a:.0f}%；"
        f"反向看，{b.get('name', '乙')}喜用{fav_text_b}，{a.get('name', '甲')}命局提供的补益度约{support_b:.0f}%。"
        f"双方五行分布相近度约{similarity:.0f}%，忌神叠加影响约{conflict:.0f}%。"
        f"{a.get('name', '甲')}所忌为{avoid_text_a}，{b.get('name', '乙')}所忌为{avoid_text_b}。"
    )

    return {
        "score": score,
        "summary": summary,
        "support_a": _clamp(support_a),
        "support_b": _clamp(support_b),
        "mutual_support": _clamp(mutual_support),
        "similarity": _clamp(similarity),
        "conflict": _clamp(conflict),
        "fav_a": fav_a,
        "fav_b": fav_b,
        "avoid_a": avoid_a,
        "avoid_b": avoid_b,
        "support_details": details,
        "shared_favorable": shared_favorable,
        "shared_avoid": shared_avoid,
        "conflicts": conflicts,
        "pct_a": pct_a,
        "pct_b": pct_b,
        "highlights": highlights,
        "cautions": cautions,
    }
