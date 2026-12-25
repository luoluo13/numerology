"""合盘子模块：双方当前大运与流年节奏同步分析。"""

from __future__ import annotations

from typing import Any

from .. import bazi, calendar as cal

ELEMENTS = ["木", "火", "土", "金", "水"]


def _clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(round(max(low, min(high, value))))


def _fav_set(person: dict[str, Any]) -> set[str]:
    fav = person.get("favorable", {})
    return set(fav.get("elements") or []) | set(fav.get("primary") or []) | set(fav.get("fuyi_elements") or [])


def _year_info(person: dict[str, Any], year: int) -> dict[str, Any]:
    stem_idx, branch_idx, gz = cal.year_ganzhi(year)
    stem_el = cal.STEM_ELEMENTS[stem_idx]
    branch_el = cal.BRANCH_ELEMENTS[branch_idx]
    fav = _fav_set(person)
    day_stem = person.get("day_master", {}).get("stem", "")
    return {
        "year": year,
        "gz": gz,
        "ten_god": bazi.ten_god(day_stem, gz[0]) if day_stem else "",
        "stem_element": stem_el,
        "branch_element": branch_el,
        "stem_fav": stem_el in fav,
        "branch_fav": branch_el in fav,
        "fav_count": int(stem_el in fav) + int(branch_el in fav),
    }


def analyze(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    cycle_a = a.get("current_cycle")
    cycle_b = b.get("current_cycle")
    year_a_now = a.get("current_year", {})
    current_year = int(year_a_now.get("year") or b.get("current_year", {}).get("year") or 2026)

    years_a = [_year_info(a, current_year + offset) for offset in range(3)]
    years_b = [_year_info(b, current_year + offset) for offset in range(3)]

    score = 58.0
    points: list[str] = []
    highlights: list[str] = []
    cautions: list[str] = []

    def cycle_adj(person: dict[str, Any], cycle: dict[str, Any] | None) -> None:
        nonlocal score
        if not cycle:
            points.append(f"{person['name']}当前尚未进入首步大运，以原局与流年为主")
            return
        delta = 7 if cycle.get("favorable") else -7
        score += delta
        state = "与喜用相合" if cycle.get("favorable") else "与喜用相违"
        points.append(
            f"{person['name']}正行{cycle.get('gz', '')}大运，主{cycle.get('ten_god', '')}，"
            f"运干属{cycle.get('stem_element', '')}，{state}"
        )
        if cycle.get("favorable"):
            highlights.append(f"{person['name']}当前大运{cycle.get('gz', '')}与喜用相合，个人状态与外部机会较易同步向上")
        else:
            cautions.append(f"{person['name']}当前大运{cycle.get('gz', '')}与喜用相违，宜稳中求进，避免在节奏不一致时强推重大决定")

    cycle_adj(a, cycle_a)
    cycle_adj(b, cycle_b)
    if cycle_a and cycle_b:
        if cycle_a.get("favorable") and cycle_b.get("favorable"):
            score += 4
            highlights.append("双方当前大运同向走喜，人生节奏较易同频，适合共同推进长期计划")
        elif not cycle_a.get("favorable") and not cycle_b.get("favorable"):
            score -= 4
            cautions.append("双方当前大运同处调整期，压力容易叠加，宜分工减压并保留各自空间")
        else:
            points.append("双方当前大运一喜一违，节奏并不同步，重大安排宜多商量先后次序")

    year_adj = 0.0
    for person, info in ((a, years_a[0]), (b, years_b[0])):
        adj = (info["fav_count"] - 1) * 5
        year_adj += adj
        state = "较为顺遂" if info["fav_count"] == 2 else "平稳有起伏" if info["fav_count"] == 1 else "压力偏大"
        points.append(
            f"{info['year']}年流年{info['gz']}，对{person['name']}而言属{info['ten_god']}，"
            f"流年五行{info['stem_element']}与{info['branch_element']}，整体{state}"
        )
    score += year_adj
    if years_a[0]["fav_count"] == 2 and years_b[0]["fav_count"] == 2:
        score += 3
        highlights.append(f"{current_year}年流年对双方均较友好，适合共同安排重要事项")
    elif years_a[0]["fav_count"] == 0 and years_b[0]["fav_count"] == 0:
        score -= 3
        cautions.append(f"{current_year}年流年对双方均偏压力，宜降低预期，把重点放在健康、沟通与稳定现金流")
    elif years_a[0]["fav_count"] != years_b[0]["fav_count"]:
        counts = {years_a[0]["fav_count"], years_b[0]["fav_count"]}
        if counts == {2, 1}:
            points.append(f"{current_year}年流年对一方较为顺遂，另一方平稳有起伏，双方需体谅彼此状态差异")
        elif counts == {1, 0}:
            points.append(f"{current_year}年流年对一方平稳有起伏，另一方压力偏大，双方需体谅彼此状态差异")
        else:
            points.append(f"{current_year}年流年双方状态存在差异，宜多沟通彼此节奏")

    if cycle_a and cycle_a.get("stem_element") in _fav_set(b):
        score += 2
        points.append(f"{a['name']}当前大运五行{cycle_a.get('stem_element', '')}为{b['name']}喜用，能在节奏上形成补益")
    if cycle_b and cycle_b.get("stem_element") in _fav_set(a):
        score += 2
        points.append(f"{b['name']}当前大运五行{cycle_b.get('stem_element', '')}为{a['name']}喜用，能在节奏上形成补益")

    summary = (
        "".join(f"{p}。" for p in points)
        + f"自今年起三年流年依次为{'、'.join(x['gz'] for x in years_a)}。"
    )

    if not highlights and not cautions:
        highlights.append("双方当前运势节奏大体平稳，适合按部就班经营关系与事务")
    if not cautions:
        cautions.append("运势层面未见明显冲突，仍宜量力而行并留出弹性")

    return {
        "score": _clamp(score),
        "summary": summary,
        "points": points,
        "a_cycle": cycle_a,
        "b_cycle": cycle_b,
        "a_years": years_a,
        "b_years": years_b,
        "highlights": highlights,
        "cautions": cautions,
    }
