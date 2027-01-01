"""紫微斗数命盘文字整理：命宫、三方四正、四化、十二宫、大限与格局。"""
from __future__ import annotations

from typing import Any

from . import constants as C
from .patterns import LEVEL_LABELS


def _star_text(star: dict[str, Any]) -> str:
    text = star["name"]
    if star.get("brightness"):
        text += star["brightness"]
    if star.get("sihua"):
        text += "化" + star["sihua"]
    return text


def _stars_text(stars: list[dict[str, Any]], empty: str = "无") -> str:
    if not stars:
        return empty
    return "、".join(_star_text(s) for s in stars)


def _palace_by_branch(chart: dict[str, Any], branch: int) -> dict[str, Any]:
    return chart["palaces_by_branch"][branch]


def _ming_summary(chart: dict[str, Any]) -> str:
    pal = _palace_by_branch(chart, chart["ming_branch"])
    if pal["major"]:
        return "命宫主星为" + _stars_text(pal["major"]) + "。"
    return (
        f"命宫无正曜，借对宫{pal.get('borrowed_from', '迁移宫')}主星"
        + "、".join(pal.get("borrowed_major") or [])
        + "同参。"
    )


def build_sections(chart: dict[str, Any], patterns: list[dict[str, Any]]) -> list[dict[str, str]]:
    sections: list[dict[str, str]] = []
    lunar = chart["lunar"]
    sx = chart["sihua"]
    ming_pal = _palace_by_branch(chart, chart["ming_branch"])
    shen_pal = _palace_by_branch(chart, chart["shen_branch"])
    sanfang_branches = [chart["ming_branch"], (chart["ming_branch"] + 4) % 12,
                        (chart["ming_branch"] + 8) % 12, (chart["ming_branch"] + 6) % 12]

    # 1 命盘总览
    overview = (
        f"{chart['name']}，{chart['yinyang']}，生于{chart['birth']['solar']}，"
        f"农历{lunar['year_gz']}年{lunar['month_name']}{lunar['day_name']}，{chart['birth']['hour_name']}。"
        f"命宫在{chart['ming_branch_name']}，身宫在{chart['shen_branch_name']}，"
        f"五行局为{chart['wuxing_ju']['name']}，紫微在{chart['ziwei_branch']}，天府在{chart['tianfu_branch']}。"
        f"命主{chart['ming_zhu']}，身主{chart['shen_zhu']}，大限{chart['direction']}。"
        + _ming_summary(chart)
    )
    sections.append({"title": "命盘总览", "content": overview})

    # 2 命宫与三方四正
    parts = []
    if ming_pal["major"]:
        traits = " ".join(
            f"{s['name']}{s['brightness'] or ''}{'化' + s['sihua'] if s['sihua'] else ''}：{C.MAIN_TRAITS.get(s['name'], '')}"
            for s in ming_pal["major"]
        )
        parts.append("命宫主星" + traits)
    else:
        dui = _palace_by_branch(chart, (chart["ming_branch"] + 6) % 12)
        traits = " ".join(
            f"{s['name']}{s['brightness'] or ''}：{C.MAIN_TRAITS.get(s['name'], '')}" for s in dui["major"]
        )
        parts.append(
            f"命宫空宫无主星，古法借对宫{dui['name']}主星参看。" + traits
        )
    lucky_names = [s["name"] for s in ming_pal["lucky"]]
    sha_names = [s["name"] for s in ming_pal["sha"]]
    if lucky_names:
        parts.append("命宫会吉星" + "、".join(lucky_names) + "。")
    if sha_names:
        parts.append("命宫见煞星" + "、".join(sha_names) + "，宜以稳重与专业化解。")
    for branch in sanfang_branches[1:3]:
        pal = _palace_by_branch(chart, branch)
        if pal["major"]:
            parts.append(f"{pal['name']}主星" + _stars_text(pal["major"]) + "。")
        else:
            parts.append(f"{pal['name']}无主星，借对宫{pal.get('borrowed_from', '')}主星。")
    sections.append({"title": "命宫与三方四正", "content": "".join(parts)})

    # 3 生年四化
    hua_mean = {"禄": "主财禄机缘、人缘与顺遂", "权": "主权柄掌控、进取与担当",
                "科": "主名声文采、贵人解厄", "忌": "主执着牵绊、波折与需留意之处"}
    sihua_lines = []
    for item in sx:
        sihua_lines.append(
            f"化{item['hua']}：{item['star']}落{item['palace']}，{item['branch']}位，{hua_mean[item['hua']]}。"
        )
    sections.append({"title": "生年四化", "content": "".join(sihua_lines)})

    # 4 十二宫详览
    palace_lines = []
    for pal in chart["palaces_out"]:
        if pal["major"]:
            line = f"{pal['name']}在{pal['stem']}{pal['branch']}，主星{_stars_text(pal['major'])}"
        else:
            borrowed = "、".join(pal.get("borrowed_major") or [])
            line = (
                f"{pal['name']}在{pal['stem']}{pal['branch']}，无主星，借对宫{pal.get('borrowed_from', '')}主星{borrowed}"
                if borrowed else f"{pal['name']}在{pal['stem']}{pal['branch']}，无主星"
            )
        if pal["lucky"]:
            line += "，吉星" + "、".join(s["name"] for s in pal["lucky"])
        if pal["sha"]:
            line += "，煞星" + "、".join(s["name"] for s in pal["sha"])
        dx = pal.get("da_xian")
        if dx:
            line += f"，大限{dx['start_age']}至{dx['end_age']}岁"
        if pal.get("is_shen"):
            line += "，身宫所在"
        line += "。" + pal["meaning"]
        palace_lines.append(line)
    sections.append({"title": "十二宫详览", "content": "".join(palace_lines)})

    annual = chart["liunian"]
    minor = chart["current_xiaoxian"]
    if minor:
        sections.append({"title": f"{annual['year']}年流曜与小限",
                         "content": f"流年命宫在{annual['ming_branch']}，小限在{minor['branch']}{minor['palace']}。"
                         + "、".join(f"{star}在{branch}" for star, branch in annual["stars"].items()) + "。"})

    # 5 大限运势
    cur = chart.get("current_daxian")
    dx_parts = []
    if cur:
        dx_parts.append(
            f"当前虚岁{chart['current_age']}岁，行第{cur['order'] + 1}大限，"
            f"自{cur['start_age']}岁至{cur['end_age']}岁，行{cur['palace']}，{cur['branch']}位。"
        )
    else:
        if chart["current_age"] < 1:
            dx_parts.append("观察年早于出生年，尚未起限。")
        elif chart["current_age"] < chart["wuxing_ju"]["number"]:
            dx_parts.append(f"当前虚岁{chart['current_age']}岁，尚未起大限，童限在{chart['child_limit']}。")
        else:
            dx_parts.append(f"当前虚岁{chart['current_age']}岁，已行过十二大限。")
    dx_lines = []
    for item in chart["da_xian"]:
        pal = _palace_by_branch(chart, item["branch_idx"])
        marker = "，当前大限" if cur and cur["order"] == item["order"] else ""
        stars_txt = _stars_text(pal["major"], "无主星")
        dx_lines.append(
            f"第{item['order'] + 1}限 {item['start_age']}至{item['end_age']}岁 {item['palace']}{item['branch']}位 {stars_txt}{marker}"
        )
    sections.append({"title": "大限运势", "content": "".join(dx_parts) + "；".join(dx_lines) + "。"})

    # 6 格局总评
    if patterns:
        pat_items = []
        for p in patterns:
            extra = "、".join(p["conditions"]["required"]) + "。"
            if p["conditions"]["bonus"]:
                extra += "助力有" + "、".join(p["conditions"]["bonus"]) + "。"
            if p["conditions"]["breaking"]:
                extra += "减力因素有" + "、".join(p["conditions"]["breaking"]) + "。"
            pat_items.append(f"{p['name']}，{LEVEL_LABELS[p['level']]}。{p['description']}{extra}出处{p['source']}")
        sections.append({"title": "格局总评", "content": "".join(pat_items)})
    else:
        sections.append({
            "title": "格局总评",
            "content": "本盘未列入常见古籍成格组合，宜以命宫主星庙旺、三方四正吉煞与生年四化综合参看。",
        })

    return sections


def build_summary(chart: dict[str, Any], patterns: list[dict[str, Any]]) -> str:
    pal = _palace_by_branch(chart, chart["ming_branch"])
    ming_txt = _stars_text(pal["major"], "命无正曜")
    pat_txt = "、".join(p["name"] for p in [x for x in patterns if x["level"] != "neutral"][:3]) or "无成格"
    return (
        f"{chart['yinyang']}，{chart['wuxing_ju']['name']}，命宫在{chart['ming_branch_name']}坐{ming_txt}，"
        f"身宫在{chart['shen_branch_name']}，格局：{pat_txt}"
    )
