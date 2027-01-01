from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import Any

from . import calendar as cal
from .meihua import BITS_TO_TRIGRAM, HEXAGRAM_NAMES, TRIGRAMS

TRIGRAM_NUM = {v["name"]: k for k, v in TRIGRAMS.items()}
PALACE_ELEMENT = {"乾": "金", "兑": "金", "离": "火", "震": "木", "巽": "木", "坎": "水", "艮": "土", "坤": "土"}
NAJIA = {
    1: {"inner_stem": "甲", "inner": ["子", "寅", "辰"], "outer_stem": "壬", "outer": ["午", "申", "戌"]},
    2: {"inner_stem": "丁", "inner": ["巳", "卯", "丑"], "outer_stem": "丁", "outer": ["亥", "酉", "未"]},
    3: {"inner_stem": "己", "inner": ["卯", "丑", "亥"], "outer_stem": "己", "outer": ["酉", "未", "巳"]},
    4: {"inner_stem": "庚", "inner": ["子", "寅", "辰"], "outer_stem": "庚", "outer": ["午", "申", "戌"]},
    5: {"inner_stem": "辛", "inner": ["丑", "亥", "酉"], "outer_stem": "辛", "outer": ["未", "巳", "卯"]},
    6: {"inner_stem": "戊", "inner": ["寅", "辰", "午"], "outer_stem": "戊", "outer": ["申", "戌", "子"]},
    7: {"inner_stem": "丙", "inner": ["辰", "午", "申"], "outer_stem": "丙", "outer": ["戌", "子", "寅"]},
    8: {"inner_stem": "乙", "inner": ["未", "巳", "卯"], "outer_stem": "癸", "outer": ["丑", "亥", "酉"]},
}
LIUSHEN = ["青龙", "朱雀", "勾陈", "螣蛇", "白虎", "玄武"]
LIUSHEN_START = {"甲": 0, "乙": 0, "丙": 1, "丁": 1, "戊": 2, "己": 3, "庚": 4, "辛": 4, "壬": 5, "癸": 5}
ELEMENT_GEN = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
ELEMENT_CTRL = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def _flip(bits: list[int], idx: int) -> list[int]:
    out = list(bits)
    out[idx] = 1 - out[idx]
    return out


def _build_palace_map() -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    for tri in range(1, 9):
        bits = [int(c) for c in TRIGRAMS[tri]["bits"]]
        pure = bits + bits
        h = list(pure)
        steps = [(h, 6, "本宫卦")]
        h = _flip(h, 0)
        steps.append((h, 1, "一世卦"))
        h = _flip(h, 1)
        steps.append((h, 2, "二世卦"))
        h = _flip(h, 2)
        steps.append((h, 3, "三世卦"))
        h = _flip(h, 3)
        steps.append((h, 4, "四世卦"))
        h = _flip(h, 4)
        steps.append((h, 5, "五世卦"))
        h = _flip(h, 3)
        steps.append((h, 4, "游魂卦"))
        h = _flip(_flip(_flip(h, 0), 1), 2)
        steps.append((h, 3, "归魂卦"))
        palace = TRIGRAMS[tri]["name"]
        for hbits, shi, kind in steps:
            key = "".join(str(b) for b in hbits)
            ying = shi + 3 if shi <= 3 else shi - 3
            mapping[key] = {
                "palace": palace,
                "palace_element": PALACE_ELEMENT[palace],
                "shi": shi,
                "ying": ying,
                "kind": kind,
            }
    return mapping


PALACES = _build_palace_map()


def _liuqin(palace_el: str, branch_el: str) -> str:
    if branch_el == palace_el:
        return "兄弟"
    if ELEMENT_GEN[branch_el] == palace_el:
        return "父母"
    if ELEMENT_GEN[palace_el] == branch_el:
        return "子孙"
    if ELEMENT_CTRL[palace_el] == branch_el:
        return "妻财"
    return "官鬼"


def _hex_name(bits: str) -> str:
    lower = BITS_TO_TRIGRAM[bits[:3]]
    upper = BITS_TO_TRIGRAM[bits[3:]]
    return HEXAGRAM_NAMES[upper][lower]


def _assign_lines(bits: str, palace_el: str, day_stem: str) -> list[dict[str, Any]]:
    lower = BITS_TO_TRIGRAM[bits[:3]]
    upper = BITS_TO_TRIGRAM[bits[3:]]
    start = LIUSHEN_START.get(day_stem, 0)
    lines = []
    for pos in range(1, 7):
        if pos <= 3:
            stem = NAJIA[lower]["inner_stem"]
            branch = NAJIA[lower]["inner"][pos - 1]
        else:
            stem = NAJIA[upper]["outer_stem"]
            branch = NAJIA[upper]["outer"][pos - 4]
        branch_el = cal.BRANCH_ELEMENTS[cal.BRANCHES.index(branch)]
        lines.append({
            "position": pos,
            "yang": bits[pos - 1] == "1",
            "stem": stem,
            "branch": branch,
            "element": branch_el,
            "liuqin": _liuqin(palace_el, branch_el),
            "liushen": LIUSHEN[(start + pos - 1) % 6],
        })
    return lines


def _pick_yongshen(question: str, gender: str, lines: list[dict[str, Any]]) -> dict[str, Any]:
    q = question or ""
    kin = next((name for name, words in (
        ("父母", ("父母","父亲","母亲","爸爸","妈妈","祖父","祖母","家父","家母")),
        ("兄弟", ("兄弟","姐妹","弟弟","哥哥","姐姐","妹妹")),
        ("子孙", ("子女","孩子","儿子","女儿","小孩","子孙")),
        ("妻财", ("老婆","妻子","太太")), ("官鬼", ("丈夫","老公")))
        if any(word in q for word in words)), None)
    from .topics import is_litigation
    if is_litigation(q):
        target, reason = "官鬼", "问词讼官非，以官鬼为用并看世应。"
    elif kin:
        target, reason = kin, f"所问对象对应{kin}，按亲属关系取用。"
    elif any(k in q for k in ("财", "钱", "生意", "投资", "买卖", "收入", "奖金", "收益")):
        target, reason = "妻财", "所问涉及财物与收益，取妻财为用神。"
    elif any(k in q for k in ("事业", "工作", "升职", "官运", "求职", "诉讼", "职位")):
        target, reason = "官鬼", "所问涉及事业职位与功名，取官鬼为用神。"
    elif any(k in q for k in ("感情", "婚姻", "恋爱", "对象", "伴侣", "婚")):
        if gender == "女":
            target, reason = "官鬼", "女命问感情，取官鬼为用神。"
        else:
            target, reason = "妻财", "男命问感情，取妻财为用神。"
    elif any(k in q for k in ("医药", "平安")):
        target, reason = "子孙", "所问涉及医药与平安，取子孙为用神。"
    elif any(k in q for k in ("健康", "疾病", "身体")):
        target, reason = "世爻", "所问涉及自身健康，以世爻为用神参看，子孙可作医药辅助。"
    elif any(k in q for k in ("学业", "考试", "文书", "合同", "证件", "房屋", "父母")):
        target, reason = "父母", "所问涉及文书学业或长辈，取父母为用神。"
    elif any(k in q for k in ("出行", "行程", "远方")):
        target, reason = "世爻", "所问涉及自身出行，以世爻为用神参看。"
    else:
        target, reason = "世爻", "所问未指明具体类别，以世爻为用神参看。"
    positions = [ln["position"] for ln in lines if ln["liuqin"] == target] if target != "世爻" else []
    return {"liuqin": target, "reason": reason, "positions": positions}


def _month_state(month_el: str, target_el: str) -> tuple[str, int]:
    if target_el == month_el:
        return "旺", 2
    if ELEMENT_GEN[month_el] == target_el:
        return "相", 1
    if ELEMENT_GEN[target_el] == month_el:
        return "休", 0
    if ELEMENT_CTRL[target_el] == month_el:
        return "囚", -1
    return "死", -2


def _support(source, target):
    if source == target or ELEMENT_GEN[source] == target:
        return 1
    return -1 if ELEMENT_CTRL[source] == target else 0


def _calendar(line, month, fp):
    idx = cal.BRANCHES.index(line["branch"])
    day, stem = fp["day"]["branch"], fp["day"]["stem"]
    flags = []
    _, power = _month_state(cal.BRANCH_ELEMENTS[cal.BRANCHES.index(month)], line["element"])
    broken = (idx - cal.BRANCHES.index(month)) % 12 == 6
    empty = (idx-day+stem) % 12 in (10,11)
    effect = _support(cal.BRANCH_ELEMENTS[day], line["element"])
    if broken:
        flags.append("月破")
    if empty:
        flags.append("旬空")
    if idx == day:
        flags.append("值日")
    if (idx+day) % 12 == 1:
        flags.append("日合")
        effect = 0 if line["moving"] else 1
    clash = (idx-day) % 12 == 6
    if clash:
        if line["moving"]:
            flags.append("日冲动爻")
        elif power > 0 and not broken:
            flags.append("暗动")
        else:
            flags.append("日破")
            effect = -1
    if effect and not flags:
        flags.append("日扶" if effect>0 else "日克")
    void = empty and not (clash and power>0) and not line["moving"]
    broken = broken and idx != day and "日合" not in flags
    return dict(day_score=min(effect, 2-power)-int(broken)-int(void), calendar_notes=flags,
                active="暗动" in flags, empty=void, broken=broken)


def _priority(line, month, day):
    branch, el = line["branch"], line["element"]
    return (line["moving"], line.get("active", False),
            not line.get("broken",False), not line.get("empty",False),
            branch == day or branch == month, _month_state(cal.BRANCH_ELEMENTS[cal.BRANCHES.index(month)],el)[1]
            + _support(cal.BRANCH_ELEMENTS[cal.BRANCHES.index(day)], el), line["is_shi"])


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    question = (payload.get("question") or "未说明所问之事").strip()
    gender = payload.get("gender") or ""
    if gender and gender not in ("男", "女"):
        raise ValueError("性别请选择男或女")
    coins = payload.get("coins")
    sums: list[int] = []
    if isinstance(coins, list) and coins:
        if len(coins) != 6:
            raise ValueError("铜钱结果应为六组，每组三个数，取值为二或三")
        for toss in coins:
            try:
                vals = [int(v) for v in toss]
                if len(vals) != 3 or any(v not in (2, 3) for v in vals):
                    raise ValueError
                sums.append(sum(vals))
            except (TypeError, ValueError):
                raise ValueError("铜钱结果应为六组，每组三个数，取值为二或三")
    elif isinstance(payload.get("sums"), list) and payload["sums"]:
        if len(payload["sums"]) != 6:
            raise ValueError("爻值应为六组，取值为六七八九")
        try:
            sums = [int(v) for v in payload["sums"]]
        except (TypeError, ValueError):
            raise ValueError("爻值格式有误")
        if any(v not in (6, 7, 8, 9) for v in sums):
            raise ValueError("爻值应为六七八九之一")
    else:
        for _ in range(6):
            sums.append(sum(secrets.choice((2, 3)) for _ in range(3)))

    bits_list: list[str] = []
    moving: list[int] = []
    line_kinds: list[str] = []
    for idx, s in enumerate(sums):
        if s == 6:
            bits_list.append("0")
            moving.append(idx + 1)
            line_kinds.append("老阴")
        elif s == 7:
            bits_list.append("1")
            line_kinds.append("少阳")
        elif s == 8:
            bits_list.append("0")
            line_kinds.append("少阴")
        else:
            bits_list.append("1")
            moving.append(idx + 1)
            line_kinds.append("老阳")
    bits = "".join(bits_list)
    changed_bits = list(bits)
    for pos in moving:
        changed_bits[pos - 1] = "0" if changed_bits[pos - 1] == "1" else "1"
    changed_bits_str = "".join(changed_bits)

    day_raw = payload.get("date")
    if day_raw:
        raw = str(day_raw).strip()
        day_dt = None
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                day_dt = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
        if day_dt is None:
            try:
                day_dt = datetime.strptime(raw[:10], "%Y-%m-%d").replace(hour=12)
            except ValueError:
                raise ValueError("起卦日期格式应为 年-月-日 或 年-月-日 时:分")
    else:
        day_dt = datetime.now()
    fp = cal.get_four_pillars(day_dt)
    day_stem = cal.STEMS[fp["day"]["stem"]]
    day_branch = cal.BRANCHES[fp["day"]["branch"]]
    month_branch = cal.BRANCHES[fp["month"]["branch"]]
    month_el = cal.BRANCH_ELEMENTS[fp["month"]["branch"]]

    palace_info = PALACES.get(bits)
    if not palace_info:
        raise ValueError("卦象解析失败")
    palace_el = palace_info["palace_element"]
    lines = _assign_lines(bits, palace_el, day_stem)
    for ln, kind, mv in zip(lines, line_kinds, [i + 1 in moving for i in range(6)]):
        ln["moving"] = mv
        ln["kind"] = kind
        ln.update(_calendar(ln, month_branch, fp))
        ln["is_shi"] = ln["position"] == palace_info["shi"]
        ln["is_ying"] = ln["position"] == palace_info["ying"]

    changed_lines = _assign_lines(changed_bits_str, palace_el, day_stem)
    changed_map = {ln["position"]: ln for ln in changed_lines}
    for ln in lines:
        if ln["moving"]:
            cl = changed_map[ln["position"]]
            ln["changed"] = {
                "yang": cl["yang"],
                "stem": cl["stem"],
                "branch": cl["branch"],
                "element": cl["element"],
                "liuqin": cl["liuqin"],
            }

    yong = _pick_yongshen(question, gender, lines)
    target = yong["liuqin"]

    # 伏神：本宫纯卦中寻找用神
    fushen = None
    if target != "世爻" and not yong["positions"]:
        pure_bits = TRIGRAMS[TRIGRAM_NUM[palace_info["palace"]]]["bits"] * 2
        pure_lines = _assign_lines(pure_bits, palace_el, day_stem)
        for pl in pure_lines:
            if pl["liuqin"] == target:
                fushen = {
                    "liuqin": target,
                    "branch": pl["branch"],
                    "element": pl["element"],
                    "under_position": pl["position"],
                    "text": f"用神{target}{pl['branch']}伏于第{pl['position']}爻之下，主其事尚隐，需待时机引动。",
                }
                break

    # 用神旺衰与动爻生克
    yong_lines = [ln for ln in lines if ln["liuqin"] == target] if target != "世爻" else [ln for ln in lines if ln["is_shi"]]
    shi_line = next((ln for ln in lines if ln["is_shi"]), lines[0])
    ying_line = next((ln for ln in lines if ln["is_ying"]), lines[3])
    if yong_lines:
        yong_line = max(yong_lines, key=lambda line: _priority(line, month_branch, day_branch))
        if len(yong_lines)>1:
            yong["reason"] += f"用神两现，先动静再察日月旺衰、世位，取第{yong_line['position']}爻。"
        yong_el = yong_line["element"]
    elif fushen:
        yong_line = {
            "position": fushen["under_position"],
            "liuqin": target,
            "stem": "",
            "branch": fushen["branch"],
            "element": fushen["element"],
        }
        yong_el = fushen["element"]
    else:
        yong_line = shi_line
        yong_el = shi_line["element"]
    state, state_score = _month_state(month_el, yong_el)

    if fushen:
        yong_line["moving"] = False
        yong_line.update(_calendar(yong_line,month_branch,fp))
    score = state_score + yong_line["day_score"]
    yong["calendar_notes"] = yong_line["calendar_notes"]
    yong["day_score"] = yong_line["day_score"]
    notes: list[str] = []
    if target != "世爻" and yong_line.get("is_shi"):
        score += 2
        notes.append("用神持世，事与己身关系紧密，主动权多在自己。")
    if yong_line.get("is_ying"):
        notes.append("用神临应，事多系于对方或外部环境。")
    if fushen:
        fly = lines[fushen["under_position"]-1]
        fel = fly["element"]
        relation = ("飞生伏" if ELEMENT_GEN[fel] == yong_el else "飞克伏" if ELEMENT_CTRL[fel] == yong_el
                    else "伏生飞" if ELEMENT_GEN[yong_el] == fel else "伏克飞" if ELEMENT_CTRL[yong_el] == fel else "比和")
        day_help = _support(cal.BRANCH_ELEMENTS[fp["day"]["branch"]], yong_el)
        weak_fly = fly.get("empty") or fly.get("broken")
        delta = (1 if weak_fly else {"飞生伏":1,"飞克伏":-1,"伏生飞":-1}.get(relation,0))
        if day_help > 0 and state_score > 0:
            delta = max(0,delta)
        fushen.update(relation=relation, day_help=day_help, fly=fly["branch"], score=delta)
        score += delta
        fushen["text"] += f"{relation}，月令{state}，日辰{day_help:+d}，飞伏作用{delta:+d}。"
        notes.append(fushen["text"])

    for ln in lines:
        if not (ln["moving"] or ln["active"]):
            continue
        el = ln["element"]
        changed = ln.get("changed") or {}
        cel = changed.get("element")
        feedback = (1 if ELEMENT_GEN.get(cel) == el else
                    -1 if ELEMENT_CTRL.get(cel) == el else 0)
        ln["feedback"] = {1:"回头生", -1:"回头克", 0:"无回头生克"}[feedback]
        ln["direct_change_score"] = feedback if ln is yong_line else 0
        score += ln["direct_change_score"]
        if feedback:
            notes.append(f"第{ln['position']}爻化{changed['branch']}{ln['feedback']}本位。")
        if ln is yong_line or feedback < 0 or ln["broken"] or "日合" in ln["calendar_notes"]:
            continue
        if ln["active"]:
            notes.append(f"第{ln['position']}爻旺而日冲，暗动。")
        if ELEMENT_GEN[el] == yong_el:
            score += 1
            notes.append(f"第{ln['position']}爻发动生用神。")
        if ELEMENT_CTRL[el] == yong_el:
            score -= 1
            notes.append(f"第{ln['position']}爻发动克用神。")
    if ELEMENT_GEN[ying_line["element"]] == shi_line["element"]:
        score += 1
        notes.append("应爻生世，外部环境对我有助。")
    if ELEMENT_CTRL[ying_line["element"]] == shi_line["element"]:
        score -= 1
        notes.append("应爻克世，外部压力较显。")

    if score >= 4:
        fortune = "大吉"
    elif score >= 2:
        fortune = "吉"
    elif score >= 0:
        fortune = "平"
    elif score >= -2:
        fortune = "偏凶"
    else:
        fortune = "凶"

    ben_name = _hex_name(bits)
    bian_name = _hex_name(changed_bits_str)
    motion = []
    for label, line in (("世", shi_line), ("应", ying_line)):
        if line["moving"]:
            motion.append(f"{label}爻第{line['position']}爻发动")
        elif line["active"]:
            motion.append(f"{label}爻暗动")
    motion_text = "、".join(motion)+"。" if motion else "世应无明动，亦未见暗动。"
    if not moving and motion:
        motion_text = "六爻无明动。" + motion_text
    yong_label = target if target != "世爻" else "世爻"
    summary = f"本卦{ben_name} 属{palace_info['palace']}宫 {yong_label}为用 月令{month_branch}月 断为{fortune}"

    if target == "世爻":
        yong_desc = f"取世爻{yong_line['stem']}{yong_line['branch']}{yong_el}为用。"
    elif fushen:
        yong_desc = f"用神{target}不上卦，伏于第{fushen['under_position']}爻，取伏神{fushen['branch']}{fushen['element']}为用。"
    else:
        yong_desc = f"用神{target}取{yong_line['liuqin']}{yong_line['stem']}{yong_line['branch']}{yong_el}。"
    sections = [
        {
            "title": "卦象总览",
            "content": (
                f"所问之事：{question}。摇得本卦{ben_name}，属{palace_info['palace']}宫{palace_el}，为{palace_info['kind']}。"
                f"世爻在第{palace_info['shi']}爻，应爻在第{palace_info['ying']}爻。"
                + (f"动爻为第{'、第'.join(str(m) for m in moving)}爻，变为{bian_name}。" if moving else "六爻无明动，以本卦卦象与用神旺衰断之。")
                + f"起卦日为{day_stem}{day_branch}，月建为{month_branch}月，五行属{month_el}。"
            ),
        },
        {
            "title": "用神取用",
            "content": (
                f"{yong['reason']}{yong_desc}"
                f"用神在月建{month_branch}月处于{state}地，得{state_score}分。"
                f"日月作用{'、'.join(yong_line['calendar_notes']) or '平'}，调整{yong_line['day_score']:+d}分。"
                + (f"候选在第{'、第'.join(str(p) for p in yong['positions'])}爻。" if yong["positions"] else "")
                + ("用神伏藏，需待时机引动。" if fushen else "用神现于卦中，事有可寻之象。")
            ),
        },
        {
            "title": "世应与动变",
            "content": (
                f"世爻为{shi_line['liuqin']}{shi_line['stem']}{shi_line['branch']}{shi_line['element']}，"
                f"应爻为{ying_line['liuqin']}{ying_line['stem']}{ying_line['branch']}{ying_line['element']}。"
                + motion_text + " ".join(notes)
            ),
        },
        {
            "title": "综合断语",
            "content": (
                f"以用神旺衰与动变综合衡量，此事总体评为{fortune}。"
                f"{'时机与助力较为相合，可在审慎筹划后推进。' if fortune in ('大吉', '吉') else '吉凶参半，宜把握有利条件，稳步而行。' if fortune == '平' else '阻力偏显，宜守正待时，避免贸然行动。'}"
                "六爻断事重在用神与动变。"
            ),
        },
    ]

    display_dt = day_dt + timedelta(days=1) if day_dt.hour >= 23 else day_dt
    return {
        "technique": "liuyao",
        "question": question,
        "method_label": "铜钱摇卦",
        "sums": sums,
        "moving_lines": moving,
        "day": {
            "date": display_dt.strftime("%Y年%m月%d日"),
            "day_ganzhi": fp["day"]["gz"],
            "day_stem": day_stem,
            "month_branch": month_branch,
            "month_element": month_el,
        },
        "ben": {
            "name": ben_name,
            "bits": bits,
            **palace_info,
            "lines": lines,
        },
        "bian": {
            "name": bian_name,
            "bits": changed_bits_str,
        },
        "yong_shen": {
            **yong,
            "selected": yong_line["position"],
            "label": yong_label,
            "element": yong_el,
            "state": state,
            "fushen": fushen,
            "line": {
                "position": yong_line["position"],
                "liuqin": yong_line["liuqin"],
                "stem": yong_line["stem"],
                "branch": yong_line["branch"],
                "element": yong_line["element"],
            },
        },
        "fortune": fortune,
        "fortune_score": score,
        "summary": summary,
        "sections": sections,
    }
