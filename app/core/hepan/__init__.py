"""双人合盘功能块。

对外只暴露 calculate，内部按职责拆分为基础命局、五行互补、四柱关系、
日支宫位、运势同步、综合评分与报告生成七个子模块。
"""

from __future__ import annotations

from typing import Any

from . import base, fortune, palace, relations, report, scoring, wuxing

RELATION_TYPES = ["情侣", "婚姻", "合作", "亲子", "朋友", "通用"]


def normalize_relation_type(value: Any) -> str:
    text = str(value or "情侣").strip()
    return text if text in RELATION_TYPES else "通用"


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    profile_a = payload.get("profile_a") or {}
    profile_b = payload.get("profile_b") or {}
    if not profile_a or not profile_b:
        raise ValueError("请选择两位命主档案后再进行合盘")
    if profile_a.get("id") is not None and profile_b.get("id") is not None and profile_a.get("id") == profile_b.get("id"):
        raise ValueError("请选择两位不同命主进行合盘")
    if not profile_a.get("birth_datetime") or not profile_b.get("birth_datetime"):
        raise ValueError("两位命主都需要完整的出生时间")

    relation_type = normalize_relation_type(payload.get("relation_type"))
    if payload.get("as_of"):
        profile_a = dict(profile_a, as_of=payload["as_of"])
        profile_b = dict(profile_b, as_of=payload["as_of"])
    a = base.prepare_person(profile_a, "甲")
    b = base.prepare_person(profile_b, "乙")

    wx = wuxing.analyze(a, b)
    rel = relations.analyze(a, b)
    pal = palace.analyze(a, b, rel, relation_type)
    fort = fortune.analyze(a, b)
    score = scoring.build(a, b, wx, rel, pal, fort, relation_type)
    sections = report.build_sections(a, b, wx, rel, pal, fort, score, relation_type)

    result = {
        "technique": "hepan",
        "relation_type": relation_type,
        "title": f"{a['name']}与{b['name']}的{relation_type}合盘",
        "persons": {
            "a": base.public_person(a),
            "b": base.public_person(b),
        },
        "score": score["score"],
        "level": score["level"],
        "summary": score["summary"],
        "dimensions": score["dimensions"],
        "highlights": score["highlights"],
        "cautions": score["cautions"],
        "wuxing": wx,
        "relations": rel,
        "palace": pal,
        "fortune": fort,
        "sections": sections,
    }
    return result
