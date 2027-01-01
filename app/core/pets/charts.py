"""复用本命排盘。宠物运限在此重建，不改写人盘规则和档案。"""

from datetime import datetime, timedelta

from .. import bazi, calendar as cal
from ..ziwei.chart import build_chart
from ..ziwei.patterns import detect
from .timeline import Timeline


def hidden_gods(day_stem, branch):
    return [dict(stem=stem, ten_god=bazi.ten_god(day_stem, stem))
            for stem, _ in bazi.HIDDEN_STEMS[branch]]


def four_pillars(name: str, time: Timeline):
    native = bazi.calculate(dict(name=name, gender=time.gender, birth_datetime=time.birth.isoformat(),
                                 as_of=time.now.isoformat()), use_cases=False)
    result = {key: native[key] for key in ("birth", "pillars", "day_master", "five_elements",
                                          "strength", "favorable", "ten_gods", "current_year")}
    result["shensha"] = [dict(name=s["name"], branch=s["branch"], position=s["position"])
                         for s in native["shensha"]]
    doc = native["tiaohou"]
    result["tiaohou"] = {k: doc[k] for k in ("month", "title", "roles", "lines")}
    luck = native["luck"]
    fav = native["favorable"]
    dm = result["day_master"]["stem"]
    first = time.original_age(datetime.fromisoformat(luck["start_at"]))
    first_at = time.at(first)
    initial = luck["cycles"][0]
    first_stem = cal.STEMS.index(initial["stem"])
    first_branch = cal.BRANCHES.index(initial["branch"])
    step = 1 if luck["direction"] == "顺行" else -1
    cycles = []
    for n, period in time.periods(first):
        si, bi = (first_stem + step * n) % 10, (first_branch + step * n) % 12
        stem, branch = cal.STEMS[si], cal.BRANCHES[bi]
        se, be = cal.STEM_ELEMENTS[si], cal.BRANCH_ELEMENTS[bi]
        cycles.append(dict(**period, index=n + 1, gz=stem + branch, stem=stem, branch=branch,
                           stem_element=se, branch_element=be, nayin=bazi.nayin_of(stem + branch),
                           ten_god=bazi.ten_god(dm, stem), hidden=hidden_gods(dm, branch),
                           stem_support=se in fav["elements"], branch_support=be in fav["elements"],
                           favorable=be in fav["primary"] or (se in fav["elements"] and be not in fav["avoid"])))
    result["luck"] = dict(direction=luck["direction"], boundary=luck["boundary"],
                          start_at=first_at.isoformat(" "), start_date=first_at.strftime("%Y年%m月%d日 %H:%M:%S"),
                          cycles=cycles, current_cycle=next((c for c in cycles if c["active"]), None))
    return result


def purple_star(name: str, time: Timeline):
    # 流年与小限按真实农历年推进，晚子时边界与本命盘一致。
    observe = time.now + timedelta(days=int(time.now.hour == 23))
    chart = build_chart(name, time.gender, time.birth, cal.lunar_date(observe)["year"])
    first = chart["wuxing_ju"]["number"] - 1  # 出生虚岁一岁
    limits = []
    for n, period in time.periods(first):
        source = chart["da_xian"][n % 12]
        limit = dict(**period, order=n, branch_idx=source["branch_idx"],
                     branch=source["branch"], palace=source["palace"])
        limits.append(limit)
        chart["palaces_by_branch"][limit["branch_idx"]]["da_xian"] = limit
    current = next((d for d in limits if d["active"]), None)
    chart["current_daxian"] = current
    chart["da_xian"] = limits
    chart["child_limit"] = None
    if current is None:
        child = ("命宫", "财帛宫", "疾厄宫", "夫妻宫", "福德宫")
        phase = sum(time.at(i) <= time.now for i in range(1, first))
        chart["child_limit"] = child[phase]

    # 判格必须在替换大限后运行。保留星位依据，去掉人事断语。
    patterns = []
    for p in detect(chart):
        # 个别加减条件逗号后附人事断语，只取前面的构成依据。
        conditions = {key: [line if key == "required" else line.partition("，")[0] for line in lines]
                      for key, lines in p["conditions"].items()}
        patterns.append(dict(name=p["name"], palaces=p["palaces"], level=p["level"],
                             level_label=p["level_label"], source=p["source"], **conditions))
    palaces = [{k: v for k, v in p.items() if k != "meaning"} for p in chart["palaces_out"]]
    result = {k: chart[k] for k in ("birth", "lunar", "year_gz", "direction", "ming_branch",
                                    "shen_branch", "ming_gong", "shen_gong", "ming_branch_name",
                                    "shen_branch_name", "wuxing_ju", "ming_zhu", "shen_zhu",
                                    "ziwei_branch", "tianfu_branch", "sihua", "da_xian",
                                    "current_daxian", "current_xiaoxian", "child_limit", "liunian")}
    result.update(palaces=palaces, patterns=patterns, first_limit_at=time.at(first).isoformat(" "),
                  yinyang=chart["yinyang"][0] + time.sex)
    return result
