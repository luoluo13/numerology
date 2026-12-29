from __future__ import annotations

from typing import Any


def _fmt_palace_line(p: dict[str, Any]) -> str:
    if p["is_center"]:
        return f"中五宫 属土 地盘{p['di_gan']} 天禽寄坤二宫 天盘干随天禽转至天芮所临之宫"
    parts = [
        p["name"],
        f"{p['direction']}方",
        f"属{p['element']}",
        f"八神{p['god']}",
        f"九星{p['star']}{p['star_state']}",
        f"八门{p['gate']}",
        f"天盘{'、'.join(p['tian_gan']) or '无'}",
        f"地盘{p['di_gan']}",
        f"评分{p['score']}",
    ]
    flags = []
    if p["kong"]:
        flags.append("空亡")
    if p["horse"]:
        flags.append("驿马")
    if p["gate_wang"]:
        flags.append(f"{p['gate']}旺")
    for f in p["flags"]:
        if f not in flags:
            flags.append(f)
    if flags:
        parts.append("标记" + "、".join(flags))
    if p["pattern_names"]:
        parts.append("格局" + "、".join(dict.fromkeys(p["pattern_names"])))
    return " ".join(parts)


def build_report(chart: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    fp = chart["pillars"]
    ju = chart["ju"]
    xun = chart["xun"]
    zhifu = chart["zhifu"]
    zhishi = chart["zhishi"]
    solar = chart["solar"]
    fortune = analysis["fortune"]
    patterns = analysis["patterns"]
    yongshen = analysis["yongshen"]
    lucky = analysis["lucky"]

    pillars_text = " ".join(
        f"{label}{fp[key]['gz']}" for label, key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "hour"))
    )
    kong_text = "".join(xun["kong"]) or "无"
    day_kong_text = "".join(xun["day_kong"]) or "无"

    overview_lines = [
        f"起局时间 {chart['datetime']}，所问 {chart.get('question') or '未填写占问事项'}",
        f"四柱 {pillars_text}，月建{solar['month_gz']}月",
        f"节气 {solar['term']}，交节时间 {solar['term_time']}，属{solar['section']}节，当令旺门为{solar['wang_gate']}",
        f"定局 {ju['method_label']}，{ju['label']}，{ju['yuan']}，符头{ju['futou_gz']}临{ju['futou']}",
    ]
    if ju["method"] == "zhirun":
        overview_lines.append(
            f"超接状态 {ju['status']}，所依三元首日为{ju['sanyuan_head']}，与节气{solar['term']}交节相差{abs(ju['term_diff'])}日"
        )
    else:
        overview_lines.append("定局方式 以实际交节时刻换节气，以符头上中下元配局，跨节则拆补换局")
    overview_lines.extend([
        f"旬首 {xun['head']}，遁仪{xun['yi']}，时旬空亡{kong_text}，日旬空亡{day_kong_text}",
        f"值符 {zhifu['star']}，本宫{zhifu['home_name']}，随时干{zhifu['hour_gan']}落{zhifu['landed_name']}",
        f"值使 {zhishi['gate']}，本宫{zhishi['home_name']}，随时支落{zhishi['landed_name']}",
        f"驿马 {chart['horse']['branch']}，临{chart['horse']['name']}",
    ])
    if zhifu.get("note"):
        overview_lines.append("值符寄宫 " + zhifu["note"])
    if zhishi.get("note"):
        overview_lines.append("值使寄宫 " + zhishi["note"])

    palace_lines = [_fmt_palace_line(p) for p in chart["palaces"]]

    geju_lines = []
    for pat in patterns:
        mark = "吉" if pat["kind"] == "吉" else ("凶" if pat["kind"] == "凶" else "平")
        geju_lines.append(f"{pat['name']}，{mark}格，临{pat['palace']}。{pat['source']}：{pat['text']}")
    if not geju_lines:
        geju_lines.append("本局未见显著吉凶格局，宜以九宫门星神与用神旺衰参看。")

    keying_lines = []
    for p in chart["palaces"]:
        if p["is_center"] or not p.get("keying"):
            continue
        items = "；".join(f"{k['name']}，{k['kind']}，{k['text']}" for k in p["keying"])
        keying_lines.append(f"{p['name']} 天盘{'、'.join(p['tian_gan'])}加地盘{p['di_gan']}：{items}")
    if not keying_lines:
        keying_lines.append("本局各宫十干克应未见突出条目。")

    ys_lines = [f"取用说明 {yongshen['desc']}"]
    for item in yongshen["palaces"]:
        if "reasons" in item:
            ys_lines.append(f"{item['summary']}，取用缘由{'、'.join(item['reasons'])}，宫位评分{item['score']}")
        else:
            ys_lines.append(f"{item['name']}{item['direction']}方 门{item['gate']} 星{item['star']} 神{item['god']} 评分{item['score']}")
    if lucky:
        luck_text = "；".join(f"{p['name']}{p['direction']}方 {p['gate']}得{p['star']}{p['god']}" for p in lucky)
        ys_lines.append("三吉门可用之方 " + luck_text)
    if patterns and any(pat["name"] in ("天遁", "地遁", "人遁") for pat in patterns):
        ys_lines.append("遁格提示 局中见三遁，宜按格局所在宫位与所问事项取用。")

    tui_lines = [
        f"总体判断 {fortune['label']}，综合评分{fortune['score']}。值符落宫评分{fortune['zhifu_score']}，值使落宫评分{fortune['zhishi_score']}。",
        "断事之法 先看值符值使所临之宫定其事体与成败，再取用神落宫看吉凶成败，吉门合三奇又得旺相者最宜，门迫击刑入墓空亡者当避。急事重神，缓事重门。",
        f"吉方要点 {'；'.join(analysis['highlights'])}",
        f"趋避留意 {'；'.join(analysis['cautions'])}",
    ]
    if chart.get("question"):
        tui_lines.append(
            f"所问提示 本次所问为{chart['question']}。若问具体人事，可结合{yongshen['topic']}用神所在宫位与值符值使参看，论断须落到现实条件与可行动之处。"
        )
    if fortune["label"] in ("上吉", "吉"):
        tui_lines.append("行事宜乘势而为，选取吉门奇神所在方位与时段，但仍以稳妥筹备为先。")
    elif fortune["label"] == "中平":
        tui_lines.append("局势中平，宜审势而动，先取稳便之方，再图进取。")
    else:
        tui_lines.append("局势多阻，宜守静蓄势，避开门迫击刑入墓空亡之宫与凶格所在，待时再动。")

    ref_lines = [
        "排盘依据 《奇门遁甲统宗》卷一论超神接气置闰法、阴阳二遁顺逆起例、值符值使加临法，《遁甲演义》卷二起例与格局。",
        "歌诀依据 《烟波钓叟歌》值符常遣加时干，值使顺逆遁宫去；六甲元号六仪名，三奇即是乙丙丁；阳遁顺仪奇逆布，阴遁逆仪奇顺行。",
        "断语来源 九宫格局与十干克应参《奇门遁甲统宗》奇门四十格，《奇门遁甲秘笈大全》十干克应与三奇到宫。",
        "说明 九星与八门转盘依古籍恒依蓬任冲辅英芮柱心与休生伤杜景死惊开顺时针而转，中五宫寄坤二宫，天禽随天芮同转，八神阳顺阴逆。",
    ]

    sections = [
        {"title": "起局总览", "content": "\n".join(overview_lines)},
        {"title": "九宫盘面", "content": "\n".join(palace_lines)},
        {"title": "格局总览", "content": "\n".join(geju_lines)},
        {"title": "十干克应", "content": "\n".join(keying_lines)},
        {"title": "用神与吉方", "content": "\n".join(ys_lines)},
        {"title": "断事参详", "content": "\n".join(tui_lines)},
        {"title": "典籍参证", "content": "\n".join(ref_lines)},
    ]

    lucky_text = "、".join(f"{p['name']}{p['direction']}方" for p in lucky[:2]) or "盘面吉方"
    summary = (
        f"{ju['method_label']} {ju['label']}，{solar['term']}{ju['yuan']}，"
        f"值符{zhifu['star']}落{zhifu['landed_name']}，值使{zhishi['gate']}落{zhishi['landed_name']}，"
        f"局评为{fortune['label']}，可用之方{lucky_text}"
    )

    return {
        "technique": "qimen",
        "question": chart.get("question") or "",
        "datetime": chart["datetime"],
        "method": ju["method_label"],
        "pillars": fp,
        "solar": solar,
        "ju": ju,
        "xun": xun,
        "zhifu": zhifu,
        "zhishi": zhishi,
        "horse": chart["horse"],
        "palaces": chart["palaces"],
        "patterns": patterns,
        "fortune": fortune,
        "lucky": lucky,
        "yongshen": yongshen,
        "highlights": analysis["highlights"],
        "cautions": analysis["cautions"],
        "summary": summary,
        "sections": sections,
    }
