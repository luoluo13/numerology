from __future__ import annotations

from typing import Any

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


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    dt = parse_datetime(payload.get("datetime") or payload.get("time"))
    question = str(payload.get("question") or "").strip()
    method = METHOD_ALIASES.get(str(payload.get("method") or "zhirun").strip(), "zhirun")
    chart = build_chart(dt, question, method)
    analysis = analyze(chart)
    return build_report(chart, analysis)
