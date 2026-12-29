from __future__ import annotations

import re
from typing import Any

from .. import calendar as cal
from . import constants as C
from .chart import build_chart, parse_datetime
from .patterns import analyze
from .report import build_report

METHOD_ALIASES = {
    "zhirun": "zhirun",
    "置闰": "zhirun",
    "置闰法": "zhirun",
    "chaibu": "chaibu",
    "拆补": "chaibu",
    "拆补法": "chaibu",
}

DIRECTIONS: tuple[tuple[str, str, int], ...] = (
    ("东北", "东北", 8),
    ("东南", "东南", 4),
    ("西北", "西北", 6),
    ("西南", "西南", 2),
    ("正北", "北", 1),
    ("正东", "东", 3),
    ("正南", "南", 9),
    ("正西", "西", 7),
    ("北", "北", 1),
    ("东", "东", 3),
    ("南", "南", 9),
    ("西", "西", 7),
    ("中", "中", 5),
)


def _valid_ganzhi(text: str) -> bool:
    return any(cal.ganzhi_of_index(i) == text for i in range(60))


def _resolve_benming(payload: dict[str, Any]) -> dict[str, Any] | None:
    """解析本命年干：可手动输入年干支或天干，也可由出生时间或出生年份推得。"""
    saw_jia = False
    for key, source in (("benming", "手动输入年干支"), ("benming_gan", "手动输入年干")):
        raw = payload.get(key)
        if raw in (None, ""):
            continue
        text = str(raw).strip()
        if len(text) == 2 and text[0] in C.STEMS and text[1] in C.BRANCHES and _valid_ganzhi(text):
            return {"gan": text[0], "ganzhi": text, "branch": text[1], "birth_year": None, "source": source}
        if text in C.STEMS:
            if text == "甲":
                saw_jia = True
                continue
            return {"gan": text, "ganzhi": "", "branch": "", "birth_year": None, "source": source}
        raise ValueError("本命年干应输入十天干之一或完整年干支")
    birth_raw = payload.get("birth_datetime") or payload.get("birth")
    if birth_raw not in (None, ""):
        bd = parse_datetime(birth_raw)
        fp_b = cal.get_four_pillars(bd)
        gz = fp_b["year"]["gz"]
        return {"gan": gz[0], "ganzhi": gz, "branch": gz[1], "birth_year": bd.year, "source": "出生时间"}
    birth_year = payload.get("birth_year")
    if birth_year not in (None, ""):
        text = str(birth_year).strip()
        if re.fullmatch(r"\d{4}", text):
            year = int(text)
            if not 1900 <= year <= 2100:
                raise ValueError("出生年份应在1900至2100之间")
            gz = cal.year_ganzhi(year)[2]
            return {"gan": gz[0], "ganzhi": gz, "branch": gz[1], "birth_year": year, "source": "出生年份"}
        if len(text) == 2 and _valid_ganzhi(text):
            return {"gan": text[0], "ganzhi": text, "branch": text[1], "birth_year": None, "source": "出生年干支"}
        if len(text) == 1 and text in C.STEMS:
            if text == "甲":
                raise ValueError("甲年命须提供完整年干支或出生年份，以定旬首六仪")
            return {"gan": text, "ganzhi": "", "branch": "", "birth_year": None, "source": "输入本命年干"}
        raise ValueError("出生年份应填写四位年份、年干支或年干")
    if saw_jia:
        raise ValueError("甲年命须提供完整年干支或出生年份，以定旬首六仪")
    return None


def _resolve_direction(payload: dict[str, Any]) -> dict[str, Any] | None:
    text = str(payload.get("direction") or "").strip()
    if not text:
        return None
    for key, label, palace in DIRECTIONS:
        if key in text:
            return {"text": text, "direction": label, "palace": palace}
    raise ValueError("方位应填写东、南、西、北、东南、西南、东北、西北之一")


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    dt = parse_datetime(payload.get("datetime") or payload.get("time"))
    question = str(payload.get("question") or "").strip()
    method = METHOD_ALIASES.get(str(payload.get("method") or "zhirun").strip(), "zhirun")
    hour_raw = payload.get("hour_branch")
    if hour_raw in (None, ""):
        hour_raw = payload.get("zhan_shi")
    hour_branch = None
    if hour_raw not in (None, ""):
        text = str(hour_raw).strip()
        if text not in C.BRANCHES:
            raise ValueError("占时应为十二地支之一")
        hour_branch = text
    chart = build_chart(dt, question, method, hour_branch)
    context = {
        "question": question,
        "topic": str(payload.get("topic") or "").strip(),
        "benming": _resolve_benming(payload),
        "direction": _resolve_direction(payload),
        "waijing": str(payload.get("waijing") or "").strip()[:300],
    }
    analysis = analyze(chart, context)
    return build_report(chart, analysis)
