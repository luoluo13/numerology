"""紫微斗数排盘入口。"""
from __future__ import annotations

from typing import Any

from .chart import build_chart, parse_birth
from .patterns import detect
from .report import build_sections, build_summary


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    name = (payload.get("name") or "命主").strip() or "命主"
    gender = (payload.get("gender") or "男").strip()
    if gender not in ("男", "女"):
        raise ValueError("性别请选择男或女")
    birth_dt = parse_birth(payload.get("birth_datetime"))
    year_raw = payload.get("year")
    try:
        current_year = int(year_raw) if year_raw not in (None, "") else None
    except (TypeError, ValueError):
        current_year = None
    if current_year is not None and not (1900 <= current_year <= 2200):
        current_year = None

    chart = build_chart(name, gender, birth_dt, current_year)
    patterns = detect(chart)
    sections = build_sections(chart, patterns)

    result: dict[str, Any] = {
        "technique": "ziwei",
        "name": chart["name"],
        "gender": chart["gender"],
        "birth": chart["birth"],
        "lunar": chart["lunar"],
        "year_gz": chart["year_gz"],
        "yinyang": chart["yinyang"],
        "direction": chart["direction"],
        "ming_branch": chart["ming_branch"],
        "shen_branch": chart["shen_branch"],
        "ming_gong": chart["ming_gong"],
        "shen_gong": chart["shen_gong"],
        "ming_branch_name": chart["ming_branch_name"],
        "shen_branch_name": chart["shen_branch_name"],
        "wuxing_ju": chart["wuxing_ju"],
        "ming_zhu": chart["ming_zhu"],
        "shen_zhu": chart["shen_zhu"],
        "ziwei_branch": chart["ziwei_branch"],
        "tianfu_branch": chart["tianfu_branch"],
        "sihua": chart["sihua"],
        "da_xian": chart["da_xian"],
        "current_age": chart["current_age"],
        "current_daxian": chart["current_daxian"],
        "current_xiaoxian": chart["current_xiaoxian"],
        "child_limit": chart["child_limit"],
        "liunian": chart["liunian"],
        "palaces": chart["palaces_out"],
        "patterns": patterns,
        "sections": sections,
        "summary": build_summary(chart, patterns),
        "fortune": chart["wuxing_ju"]["name"],
    }
    return result
