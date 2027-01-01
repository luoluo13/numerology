"""合盘子模块：分项权重、综合评分、等级与要点提炼。"""

from __future__ import annotations

from typing import Any

RELATION_WEIGHTS = {
    "情侣": {"wuxing": 30, "relations": 30, "palace": 25, "fortune": 15},
    "婚姻": {"wuxing": 30, "relations": 30, "palace": 25, "fortune": 15},
    "合作": {"wuxing": 35, "relations": 30, "palace": 15, "fortune": 20},
    "亲子": {"wuxing": 30, "relations": 30, "palace": 20, "fortune": 20},
    "朋友": {"wuxing": 30, "relations": 35, "palace": 15, "fortune": 20},
    "通用": {"wuxing": 30, "relations": 30, "palace": 20, "fortune": 20},
}

RELATION_TITLES = {
    "情侣": "情侣合盘",
    "婚姻": "婚姻合盘",
    "合作": "合作合盘",
    "亲子": "亲子合盘",
    "朋友": "朋友合盘",
    "通用": "双人合盘",
}


def _level(score: int) -> str:
    if score >= 85:
        return "上佳"
    if score >= 75:
        return "良好"
    if score >= 65:
        return "平稳"
    if score >= 55:
        return "需磨合"
    return "需谨慎"


def _dedupe(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text)
    return out


def build(
    a: dict[str, Any],
    b: dict[str, Any],
    wuxing: dict[str, Any],
    relations: dict[str, Any],
    palace: dict[str, Any],
    fortune: dict[str, Any],
    relation_type: str,
) -> dict[str, Any]:
    weights = RELATION_WEIGHTS.get(relation_type, RELATION_WEIGHTS["通用"])
    pos_items = sum(1 for it in relations.get("items", []) if it.get("positive") is True)
    neg_items = sum(1 for it in relations.get("items", []) if it.get("positive") is False)

    dims = [
        {
            "key": "wuxing",
            "title": "五行互补",
            "score": int(wuxing.get("score", 0)),
            "weight": weights["wuxing"],
            "summary": (
                f"喜用互补{wuxing.get('mutual_support', 0)}分，"
                f"分布相近{wuxing.get('similarity', 0)}%，"
                f"忌神叠加影响{wuxing.get('conflict', 0)}%"
            ),
        },
        {
            "key": "relations",
            "title": "日主与四柱关系",
            "score": int(relations.get("score", 0)),
            "weight": weights["relations"],
            "summary": (
                f"日干{relations.get('day_stem', {}).get('detail', '')}，"
                f"日支{relations.get('day_branch', {}).get('detail', '')}；"
                f"合象{pos_items}处，冲刑害{neg_items}处"
            ),
        },
        {
            "key": "palace",
            "title": palace.get("title") or "日支宫位",
            "score": int(palace.get("score", 0)),
            "weight": weights["palace"],
            "summary": (
                f"日支互动为{palace.get('day_branch_kind', '无合冲')}，"
                f"宫位与配偶星综合得分{palace.get('score', 0)}分"
            ),
        },
        {
            "key": "fortune",
            "title": "大运流年同步",
            "score": int(fortune.get("score", 0)),
            "weight": weights["fortune"],
            "summary": (
                f"当前大运与流年节奏综合得分{fortune.get('score', 0)}分，"
                f"近三年流年可作阶段参考"
            ),
        },
    ]

    for d in dims:
        d["contribution"] = d["weight"] * d["score"] / 100
    overall = int(round(sum(d["score"] * d["weight"] for d in dims) / 100.0))
    overall = max(0, min(100, overall))
    level = _level(overall)

    highlights = _dedupe(
        list(wuxing.get("highlights") or [])
        + list(relations.get("highlights") or [])
        + list(palace.get("highlights") or [])
        + list(fortune.get("highlights") or [])
    )[:5]
    cautions = _dedupe(
        list(wuxing.get("cautions") or [])
        + list(relations.get("cautions") or [])
        + list(palace.get("cautions") or [])
        + list(fortune.get("cautions") or [])
    )[:5]

    top = max(dims, key=lambda d: d["score"])
    low = min(dims, key=lambda d: d["score"])
    if low["score"] >= 75:
        balance_text = "四个维度整体较为均衡。"
    else:
        balance_text = f"{top['title']}表现相对较好，得分{top['score']}分；{low['title']}相对需要留意，得分{low['score']}分。"
    summary = (
        f"{a['name']}与{b['name']}的{RELATION_TITLES.get(relation_type, '双人合盘')}综合得分{overall}分，评为{level}。"
        + balance_text
    )

    return {
        "score": overall,
        "level": level,
        "summary": summary,
        "dimensions": dims,
        "highlights": highlights,
        "cautions": cautions,
    }
