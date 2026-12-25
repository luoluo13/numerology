"""合盘基础数据：把两份命例档案整理成统一的命局结构。"""

from __future__ import annotations

from typing import Any

from .. import bazi, calendar as cal

ELEMENTS = ["木", "火", "土", "金", "水"]
ELEMENT_GENERATES = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
ELEMENT_CONTROLS = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def _dedupe(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


def _normalize_scores(scores: dict[str, float]) -> dict[str, float]:
    total = sum(float(v) for v in scores.values()) or 1.0
    return {el: round(float(scores.get(el, 0)) / total * 100, 1) for el in ELEMENTS}


def _spouse_star(day_el: str, gender: str) -> dict[str, Any]:
    if gender == "男":
        target = ELEMENT_CONTROLS[day_el]
        gods = ["正财", "偏财"]
        label = "财星"
    else:
        target = next(el for el, controlled in ELEMENT_CONTROLS.items() if controlled == day_el)
        gods = ["正官", "七杀"]
        label = "官杀"
    return {"label": label, "gods": gods, "element": target}


def prepare_person(profile: dict[str, Any], role: str) -> dict[str, Any]:
    """排定单人八字，并抽取合盘需要的日主、喜忌、配偶宫与运限信息。"""
    payload = {
        "name": profile.get("name") or "命主",
        "gender": profile.get("gender") or "男",
        "birth_datetime": profile.get("birth_datetime") or "",
        "calendar": profile.get("calendar") or "公历",
        "city": profile.get("city") or "",
    }
    chart = bazi.calculate(payload)
    day_stem = chart["day_master"]["stem"]
    day_el = chart["day_master"]["element"]
    fav = chart["favorable"]
    favorable_elements = _dedupe(
        list(fav.get("elements") or [])
        + list(fav.get("primary") or [])
        + list(fav.get("fuyi_elements") or [])
        + list(fav.get("tiaohou_elements") or [])
    )
    avoid_elements = _dedupe(list(fav.get("avoid") or []))

    pillars = []
    for item in chart.get("pillars", []):
        pillars.append({
            "key": item.get("key", ""),
            "label": item.get("label", ""),
            "stem": item.get("stem", ""),
            "branch": item.get("branch", ""),
            "gz": item.get("gz", ""),
            "stem_element": item.get("stem_element", ""),
            "branch_element": item.get("branch_element", ""),
            "ten_god": item.get("ten_god", ""),
        })

    day_pillar = next((p for p in pillars if p["key"] == "day"), pillars[2] if len(pillars) > 2 else {})
    spouse_star = _spouse_star(day_el, chart["gender"])
    gods_weights = chart.get("ten_gods", {}).get("weights", {})
    own_star_weight = round(sum(float(gods_weights.get(g, 0)) for g in spouse_star["gods"]), 2)

    current_cycle = chart.get("luck", {}).get("current_cycle")
    cycle_public = None
    if current_cycle:
        cycle_public = {
            "gz": current_cycle.get("gz", ""),
            "stem": current_cycle.get("stem", ""),
            "branch": current_cycle.get("branch", ""),
            "ten_god": current_cycle.get("ten_god", ""),
            "stem_element": current_cycle.get("stem_element", ""),
            "branch_element": current_cycle.get("branch_element", ""),
            "favorable": bool(current_cycle.get("favorable")),
            "start_year": current_cycle.get("start_year"),
            "end_year": current_cycle.get("end_year"),
            "start_age": current_cycle.get("start_age"),
            "end_age": current_cycle.get("end_age"),
        }

    return {
        "id": profile.get("id"),
        "role": role,
        "name": chart["name"],
        "gender": chart["gender"],
        "birth_datetime": chart["birth"].get("datetime", ""),
        "birth_text": chart["birth"].get("text", ""),
        "calendar": chart["birth"].get("calendar", "公历"),
        "city": chart["birth"].get("city", ""),
        "pillars": pillars,
        "day_master": dict(chart["day_master"]),
        "strength": {
            "level": chart["strength"].get("level", ""),
            "score": chart["strength"].get("score", 0),
            "raw_score": chart["strength"].get("raw_score", 0),
        },
        "favorable": {
            "elements": favorable_elements,
            "primary": list(fav.get("primary") or []),
            "secondary": list(fav.get("secondary") or []),
            "fuyi_elements": list(fav.get("fuyi_elements") or []),
            "avoid": avoid_elements,
            "tiaohou_stems": list(fav.get("tiaohou_stems") or []),
            "tiaohou_elements": list(fav.get("tiaohou_elements") or []),
            "reason": fav.get("reason", ""),
            "caution": fav.get("caution", ""),
        },
        "tiaohou": {
            "title": chart.get("tiaohou", {}).get("title", ""),
            "source": chart.get("tiaohou", {}).get("source", "穷通宝鉴"),
        },
        "element_scores": chart.get("five_elements", {}).get("scores", {}),
        "element_pct": _normalize_scores(chart.get("five_elements", {}).get("scores", {})),
        "element_counts": chart.get("five_elements", {}).get("counts", {}),
        "strongest": chart.get("five_elements", {}).get("strongest", ""),
        "weakest": chart.get("five_elements", {}).get("weakest", ""),
        "spouse_palace": {
            "branch": day_pillar.get("branch", ""),
            "element": day_pillar.get("branch_element", ""),
            "stem": day_pillar.get("stem", ""),
            "stem_element": day_pillar.get("stem_element", ""),
            "ten_god": day_pillar.get("ten_god", ""),
        },
        "spouse_star": {
            "label": spouse_star["label"],
            "gods": spouse_star["gods"],
            "element": spouse_star["element"],
            "own_weight": own_star_weight,
        },
        "current_year": dict(chart.get("current_year", {})),
        "current_cycle": cycle_public,
        "summary": chart.get("summary", ""),
        "_chart": chart,
    }


def public_person(person: dict[str, Any]) -> dict[str, Any]:
    """返回适合持久化和前端展示的单人资料，不含完整命盘明细。"""
    return {
        "id": person.get("id"),
        "role": person.get("role", ""),
        "name": person.get("name", ""),
        "gender": person.get("gender", ""),
        "birth_datetime": person.get("birth_datetime", ""),
        "birth_text": person.get("birth_text", ""),
        "city": person.get("city", ""),
        "pillars": person.get("pillars", []),
        "day_master": person.get("day_master", {}),
        "strength": person.get("strength", {}),
        "favorable": person.get("favorable", {}),
        "tiaohou": person.get("tiaohou", {}),
        "element_pct": person.get("element_pct", {}),
        "spouse_palace": person.get("spouse_palace", {}),
        "spouse_star": person.get("spouse_star", {}),
        "current_year": person.get("current_year", {}),
        "current_cycle": person.get("current_cycle"),
        "summary": person.get("summary", ""),
    }


def element_of_stem(stem: str) -> str:
    return cal.STEM_ELEMENTS[cal.STEMS.index(stem)] if stem in cal.STEMS else ""


def element_of_branch(branch: str) -> str:
    return cal.BRANCH_ELEMENTS[cal.BRANCHES.index(branch)] if branch in cal.BRANCHES else ""
