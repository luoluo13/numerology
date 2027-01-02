from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from ..knowledge import library
from . import calendar as cal, yongshen
from . import tiaohou as climate

HIDDEN_STEMS = {
    "子": [("癸", 1.0)],
    "丑": [("己", 1.0), ("癸", 0.4), ("辛", 0.2)],
    "寅": [("甲", 1.0), ("丙", 0.4), ("戊", 0.2)],
    "卯": [("乙", 1.0)],
    "辰": [("戊", 1.0), ("乙", 0.4), ("癸", 0.2)],
    "巳": [("丙", 1.0), ("戊", 0.4), ("庚", 0.2)],
    "午": [("丁", 1.0), ("己", 0.4)],
    "未": [("己", 1.0), ("丁", 0.4), ("乙", 0.2)],
    "申": [("庚", 1.0), ("壬", 0.4), ("戊", 0.2)],
    "酉": [("辛", 1.0)],
    "戌": [("戊", 1.0), ("辛", 0.4), ("丁", 0.2)],
    "亥": [("壬", 1.0), ("甲", 0.4)],
}

NAYIN = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金", "山头火",
    "涧下水", "城头土", "白蜡金", "杨柳木", "泉中水", "屋上土",
    "霹雳火", "松柏木", "长流水", "沙中金", "山下火", "平地木",
    "壁上土", "金箔金", "覆灯火", "天河水", "大驿土", "钗钏金",
    "桑柘木", "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]

ELEMENTS = ["木", "火", "土", "金", "水"]
ELEMENT_GENERATES = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
ELEMENT_CONTROLS = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

TEN_GOD_DESC = {
    "比肩": "自立自强，重情重义，主见分明，行事有自己的尺度。",
    "劫财": "行动力强，交游广阔，敢于争取，也需留意冲动与耗散。",
    "食神": "性情温和，才思舒展，懂得享受生活，表达自然流畅。",
    "伤官": "聪慧敏锐，才华外露，富有创造与批判精神，锋芒宜收。",
    "偏财": "眼界开阔，善于把握机会，为人豪爽，理财颇具弹性。",
    "正财": "务实稳健，重视积累，做事有章法，珍视稳定与责任。",
    "七杀": "魄力果决，抗压能力强，敢于担当，宜以柔和化解刚烈。",
    "正官": "自律守序，重名誉与责任，处事端正，适合循序进阶。",
    "偏印": "思维独特，悟性较高，喜静思，宜避免过度内耗。",
    "正印": "仁厚温和，重视学养与名誉，容易得到长辈与贵人照拂。",
}

DITIANSUI_STEM_VERSE = {
    "甲": "甲木参天，脱胎要火，春不容金，秋不容土，火炽乘龙，水宕骑虎，地润天和，植立千古。",
    "乙": "乙木虽柔，刲羊解牛，怀丁抱丙，跨凤乘猴，虚湿之地，骑马亦忧，藤罗系甲，可春可秋。",
    "丙": "丙火猛烈，欺霜侮雪，能煅庚金，逢辛反怯，土众成慈，水猖显节，虎马犬乡，甲来成灭。",
    "丁": "丁火柔中，内性昭融，抱乙而孝，合壬而忠，旺而不烈，衰而不穷，如有嫡母，可秋可冬。",
    "戊": "戊土固重，既中且正，静翕动辟，万物司命，水润物生，火燥物病，若在艮坤，怕冲宜静。",
    "己": "己土卑湿，中正蓄藏，不愁木盛，不畏水狂，火少火晦，金多金光，若要物旺，宜助宜帮。",
    "庚": "庚金带煞，刚健为最，得水而清，得火而锐，土润则生，土干则脆，能赢甲兄，输于乙妹。",
    "辛": "辛金软弱，温润而清，畏土之叠，乐水之盈，能扶社稷，能救生灵，热则喜母，寒则喜丁。",
    "壬": "壬水通河，能泄金气，刚中之德，周流不滞，通根透癸，冲天奔地，化则有情，从则相济。",
    "癸": "癸水至弱，达于天津，得龙而运，功化斯神，不愁火土，不论庚辛，合戊见火，化象斯真。",
}

SHENSHA_RULES = {
    "天乙贵人": {"甲": "丑未", "戊": "丑未", "庚": "丑未", "乙": "子申", "己": "子申", "丙": "亥酉", "丁": "亥酉", "壬": "卯巳", "癸": "卯巳", "辛": "午寅"},
    "文昌贵人": {"甲": "巳", "乙": "午", "丙": "申", "戊": "申", "丁": "酉", "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"},
    "羊刃": {"甲": "卯", "丙": "午", "戊": "午", "庚": "酉", "壬": "子"},
}
GROUP_SHENSHA = {
    "桃花": {"申子辰": "酉", "寅午戌": "卯", "巳酉丑": "午", "亥卯未": "子"},
    "驿马": {"申子辰": "寅", "寅午戌": "申", "巳酉丑": "亥", "亥卯未": "巳"},
    "华盖": {"申子辰": "辰", "寅午戌": "戌", "巳酉丑": "丑", "亥卯未": "未"},
}
SHENSHA_NOTES = {
    "天乙贵人": "主遇事多得助力，人际之中易逢提携。",
    "文昌贵人": "主聪敏好学，文思与表达较有灵气。",
    "羊刃": "主个性刚毅果敢，行事有冲劲，宜修柔和。",
    "桃花": "主人缘与情感魅力较佳，社交场合容易受关注。",
    "驿马": "主奔波变迁与外出机缘，动中易得新机。",
    "华盖": "主喜静思玄理，艺术与精神世界较为丰富。",
}

STEM_TEN_GOD = {}


def _build_ten_god_map() -> None:
    for i, stem in enumerate(cal.STEMS):
        day_el = cal.STEM_ELEMENTS[i]
        day_yang = i % 2 == 0
        for j, other in enumerate(cal.STEMS):
            other_el = cal.STEM_ELEMENTS[j]
            other_yang = j % 2 == 0
            same_pol = day_yang == other_yang
            if other_el == day_el:
                god = "比肩" if same_pol else "劫财"
            elif ELEMENT_GENERATES[day_el] == other_el:
                god = "食神" if same_pol else "伤官"
            elif ELEMENT_CONTROLS[day_el] == other_el:
                god = "偏财" if same_pol else "正财"
            elif ELEMENT_CONTROLS[other_el] == day_el:
                god = "七杀" if same_pol else "正官"
            else:
                god = "偏印" if same_pol else "正印"
            STEM_TEN_GOD[(stem, other)] = god


_build_ten_god_map()


def ten_god(day_stem: str, other_stem: str) -> str:
    return STEM_TEN_GOD.get((day_stem, other_stem), "")


def nayin_of(gz: str) -> str:
    stem_idx = cal.STEMS.index(gz[0])
    branch_idx = cal.BRANCHES.index(gz[1])
    # 找到六十甲子序号
    for i in range(60):
        if i % 10 == stem_idx and i % 12 == branch_idx:
            return NAYIN[i // 2]
    return ""


def _anniversary(dt, years):
    from calendar import monthrange
    year = dt.year + years
    return dt.replace(year=year, day=min(dt.day, monthrange(year, dt.month)[1]))


def _parse_dt(value: str) -> datetime:
    value = (value or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError("出生时间格式应为 年-月-日 时:分")


def _element_relation(day_el: str, other_el: str) -> str:
    if other_el == day_el:
        return "比和"
    if ELEMENT_GENERATES[other_el] == day_el:
        return "印生身"
    if ELEMENT_GENERATES[day_el] == other_el:
        return "身生泄"
    if ELEMENT_CONTROLS[other_el] == day_el:
        return "克身"
    if ELEMENT_CONTROLS[day_el] == other_el:
        return "身克财"
    return ""


TRIAD_GROUPS = [
    ({"申", "子", "辰"}, "水"),
    ({"亥", "卯", "未"}, "木"),
    ({"寅", "午", "戌"}, "火"),
    ({"巳", "酉", "丑"}, "金"),
]
SIX_HARMONY = [
    ("子", "丑", "土"), ("寅", "亥", "木"), ("卯", "戌", "火"),
    ("辰", "酉", "金"), ("巳", "申", "水"), ("午", "未", "土"),
]


def _combo_bonus(branches: list[str], support_els: list[str], day_stem=None) -> tuple[int, list[str]]:
    """《千里命稿》支合之区别、冲合刑害并见。分值沿用项目的旺衰量表。"""
    points, notes = 0, []
    present = set(branches)
    used = set()
    clashes = set()
    for i, (a, b) in enumerate(zip(branches, branches[1:])):
        if (cal.BRANCHES.index(a) - cal.BRANCHES.index(b)) % 12 == 6:
            clashes.update((i, i + 1))
    void = set()
    if day_stem is not None:
        first = cal.BRANCHES.index(branches[2]) - cal.STEMS.index(day_stem)
        void = {cal.BRANCHES[(first - j) % 12] for j in (1, 2)}

    for group, el in zip(("寅卯辰", "巳午未", "申酉戌", "亥子丑"), "木火金水"):
        if set(group) <= present:
            return (7 if el in support_els else 0), [f"{group}方合{el}，方合优先"]
    for group, el in TRIAD_GROUPS:
        found = group & present
        kings = found & set("子午卯酉")
        if len(found) < 2 or not kings:
            continue
        king = next(iter(kings))
        slots = [i for i, b in enumerate(branches) if b in found]
        full = len(found) == 3
        if not full:
            slots = [i for i in slots if any(abs(i-j) == 1 and branches[i] != branches[j] for j in slots)]
            if not slots:
                continue
        if all(i in clashes for i in slots if branches[i] == king):
            notes.append(f"旺支{king}紧贴逢冲，合局不加分")
            continue
        used.update(slots)
        if el in support_els:
            points += 7 if full else 5
            notes.append("".join(branches[i] for i in slots) + ("三合" if full else "半合") + el + "局")
    for a, b, el in SIX_HARMONY:
        if el not in support_els:
            continue
        for i, pair in enumerate(zip(branches, branches[1:])):
            if set(pair) != {a, b} or used.intersection({i, i+1}):
                continue
            factors = []
            if branches.count(a) != branches.count(b):
                factors.append("争合")
            if void.intersection(pair):
                factors.append("旬空")
            if clashes.intersection({i, i+1}):
                # 原文举丑土有力之例，以同支再现且未逢冲作强助。
                if not any(j not in (i, i+1) and j not in clashes and other in pair for j, other in enumerate(branches)):
                    notes.append(f"{a}{b}紧贴逢冲，六合不加分")
                    continue
                factors.append("遇冲另有同支相助")
            used.update((i, i+1))
            points += max(1, 3 - len(factors))
            notes.append(f"{a}{b}六合向{el}" + ("，" + "、".join(factors) + "减力" if factors else ""))
            break
    return points, notes


def _compute_shensha(pillars: dict, day_stem: str) -> list[dict[str, str]]:
    branches = [
        ("年支", cal.BRANCHES[pillars["year"]["branch"]]),
        ("月支", cal.BRANCHES[pillars["month"]["branch"]]),
        ("日支", cal.BRANCHES[pillars["day"]["branch"]]),
        ("时支", cal.BRANCHES[pillars["hour"]["branch"]]),
    ]
    found: list[dict[str, str]] = []
    seen = set()
    for name, mapping in SHENSHA_RULES.items():
        target = mapping.get(day_stem)
        if not target:
            continue
        for pos, branch in branches:
            if branch in target and (name, branch) not in seen:
                seen.add((name, branch))
                found.append({"name": name, "position": pos, "branch": branch, "note": SHENSHA_NOTES.get(name, "")})
    for pos, base_branch in branches[:1] + branches[2:3]:
        for name, mapping in GROUP_SHENSHA.items():
            for key, target in mapping.items():
                if base_branch in key:
                    for p2, b2 in branches:
                        if b2 == target and (name, b2) not in seen:
                            seen.add((name, b2))
                            found.append({"name": name, "position": p2, "branch": b2, "note": SHENSHA_NOTES.get(name, "")})
    return found


def luck_support(stem: str, branch: str, elements, avoid, *, flow_branch: str = "") -> dict[str, Any]:
    """分别看运干、支本气。喜忌同见或均未命中时，不单凭五行判顺逆。"""
    stem_support, branch_support = stem in elements, branch in elements
    supported = stem_support or branch_support
    opposed = stem in avoid or branch in avoid
    favorable = supported if supported != opposed else None
    # 《滴天髓》水旺顺流例。运干虽见水，忌土运支无壬癸根，仍逆其势。
    if (flow_branch and stem == "水" and stem_support and branch == "土" and branch in avoid
            and not any(h in "壬癸" for h, _ in HIDDEN_STEMS[flow_branch])):
        label, favorable = "运干水不通根，运支忌土逆势", False
    elif supported and opposed:
        label = "喜忌并见"
    elif supported:
        label = "与喜用相合"
    elif opposed:
        label = "与喜用相违"
    else:
        label = "干支均未列入喜忌"
    return {
        "stem_support": stem_support, "branch_support": branch_support,
        "favorable": favorable,
        "support_label": label,
    }


def calculate(payload: dict[str, Any], *, use_cases: bool = True) -> dict[str, Any]:
    name = (payload.get("name") or "命主").strip()
    gender = payload.get("gender") or "男"
    dt = _parse_dt(payload.get("birth_datetime", ""))
    if dt.year < 1900 or dt.year > 2100:
        raise ValueError("出生年份支持 1900 至 2100 年")
    fp = cal.get_four_pillars(dt)

    day_stem = cal.STEMS[fp["day"]["stem"]]
    day_el = cal.STEM_ELEMENTS[fp["day"]["stem"]]
    day_yang = fp["day"]["stem"] % 2 == 0

    # 五行力量统计
    scores = {el: 0.0 for el in ELEMENTS}
    pos_weights = {"year": 0.7, "month": 1.0, "day": 1.0, "hour": 0.7}
    branch_weights = {"year": 0.9, "month": 1.7, "day": 1.2, "hour": 0.9}
    for key in ("year", "month", "day", "hour"):
        p = fp[key]
        scores[cal.STEM_ELEMENTS[p["stem"]]] += pos_weights[key]
        for hidden, hw in HIDDEN_STEMS[cal.BRANCHES[p["branch"]]]:
            scores[cal.STEM_ELEMENTS[cal.STEMS.index(hidden)]] += branch_weights[key] * hw

    total_score = sum(scores.values()) or 1.0
    support_els = [day_el, next(el for el, gen in ELEMENT_GENERATES.items() if gen == day_el)]
    support = sum(scores[el] for el in support_els)
    ratio = support / total_score
    raw_score = round(ratio * 100)
    month_branch_el = cal.BRANCH_ELEMENTS[fp["month"]["branch"]]
    same_month = month_branch_el == day_el
    de_ling = same_month
    de_sheng = (month_branch_el in support_els) and not same_month
    branches = [cal.BRANCHES[fp[k]["branch"]] for k in ("year", "month", "day", "hour")]

    # 旺衰评分：在基础生扶占比之上，加入得令、通根、得势与合局四项加权
    strength_basis: list[dict[str, Any]] = [{
        "label": "基础力量",
        "points": raw_score,
        "note": f"生扶{support:.2f}分，克泄耗{total_score - support:.2f}分，占比{raw_score}分",
    }]
    bonus = 0
    if same_month:
        bonus += 20
        strength_basis.append({"label": "得令", "points": 20, "note": f"月令{branches[1]}属{day_el}，与日主同气"})
    elif de_sheng:
        bonus += 10
        strength_basis.append({"label": "得生", "points": 10, "note": f"月令{branches[1]}生助日主{day_el}"})

    root_points = 0
    root_notes: list[str] = []
    for key, label in (("year", "年支"), ("month", "月支"), ("day", "日支"), ("hour", "时支")):
        br = cal.BRANCHES[fp[key]["branch"]]
        if any(cal.STEM_ELEMENTS[cal.STEMS.index(h)] == day_el for h, _ in HIDDEN_STEMS[br]):
            pts = 6 if key in ("month", "day") else 2
            root_points += pts
            root_notes.append(f"{label}{br}")
    if root_points:
        bonus += root_points
        strength_basis.append({"label": "通根", "points": root_points, "note": "日主在" + "、".join(root_notes) + "中有根"})

    helper_stems = [
        cal.STEMS[fp[k]["stem"]] for k in ("year", "month", "hour")
        if cal.STEM_ELEMENTS[fp[k]["stem"]] in support_els
    ]
    if helper_stems:
        pts = 5 * len(helper_stems)
        bonus += pts
        strength_basis.append({"label": "得势", "points": pts, "note": "天干" + "、".join(helper_stems) + "帮扶日主"})

    combo_points, combo_notes = _combo_bonus(branches, support_els, day_stem)
    if combo_notes:
        bonus += combo_points
        strength_basis.append({"label": "合局", "points": combo_points, "note": "；".join(combo_notes)})

    strength_score = max(0, min(100, raw_score + bonus))
    if strength_score >= 68:
        strength_level = "身旺"
    elif strength_score >= 55:
        strength_level = "中和偏强"
    elif strength_score >= 44:
        strength_level = "中和偏弱"
    else:
        strength_level = "身弱"

    # 穷通宝鉴调候，作为取用第一依据
    tiaohou = library.qiongtong_lookup(day_stem, fp["month"]["name"])
    tiaohou_stems, roles = climate.select(tiaohou, dt, "".join(cal.STEMS[fp[k]["stem"]] for k in ("year", "month", "hour")), branches)
    tiaohou["roles"] = roles
    tiaohou_elements: list[str] = []
    for s in tiaohou_stems:
        el = cal.STEM_ELEMENTS[cal.STEMS.index(s)]
        if el not in tiaohou_elements:
            tiaohou_elements.append(el)

    # 扶抑喜忌：仅作参考，与调候分开记录，避免把扶抑结论直接当成喜用神
    drain_els = [el for el in ELEMENTS if el not in support_els]
    if strength_level in ("身旺", "中和偏强"):
        fuyi_elements = drain_els
        fuyi_avoid = list(support_els)
        fuyi_reason = "日主偏旺，扶抑宜取克泄耗以趋于中和。"
    elif strength_level in ("身弱", "中和偏弱"):
        fuyi_elements = list(support_els)
        fuyi_avoid = drain_els
        fuyi_reason = "日主偏弱，扶抑宜取生扶以固根本。"
    else:
        fuyi_elements = list(support_els)
        fuyi_avoid = drain_els
        fuyi_reason = "日主中和，宜顺其气势而调其寒暖燥湿。"

    primary_elements, secondary_elements, avoid_elements, use_reason, references = yongshen.resolve(
        fp, scores, support_els, fuyi_elements, tiaohou_elements, HIDDEN_STEMS, use_cases=use_cases)
    favorable_elements = primary_elements + secondary_elements
    overlap = [el for el in tiaohou_elements if el not in primary_elements]
    caution = ("、".join(overlap) + "列入调候，未列全局主用。") if overlap else ""

    # 四柱明细
    pillars_list = []
    ten_god_weight: dict[str, float] = {}
    for key, label in (("year", "年柱"), ("month", "月柱"), ("day", "日柱"), ("hour", "时柱")):
        p = fp[key]
        stem = cal.STEMS[p["stem"]]
        branch = cal.BRANCHES[p["branch"]]
        stem_el = cal.STEM_ELEMENTS[p["stem"]]
        branch_el = cal.BRANCH_ELEMENTS[p["branch"]]
        god = "日主" if key == "day" else ten_god(day_stem, stem)
        hidden = []
        for h_stem, hw in HIDDEN_STEMS[branch]:  # branch 已转为地支字符
            h_god = ten_god(day_stem, h_stem)
            hidden.append({
                "stem": h_stem,
                "ten_god": h_god,
                "element": cal.STEM_ELEMENTS[cal.STEMS.index(h_stem)],
            })
            weight = branch_weights[key] * hw
            ten_god_weight[h_god] = ten_god_weight.get(h_god, 0) + weight
        if key != "day":
            ten_god_weight[god] = ten_god_weight.get(god, 0) + pos_weights[key]
        pillars_list.append({
            "key": key,
            "label": label,
            "stem": stem,
            "branch": branch,
            "gz": stem + branch,
            "stem_element": stem_el,
            "branch_element": branch_el,
            "stem_yinyang": "阳" if p["stem"] % 2 == 0 else "阴",
            "ten_god": god,
            "hidden": hidden,
            "nayin": nayin_of(stem + branch),
            "element_relation": _element_relation(day_el, stem_el) if key != "day" else "日主",
        })

    # 五行个数，以天干与地支本气计
    visible_counts = {el: 0 for el in ELEMENTS}
    for key in ("year", "month", "day", "hour"):
        visible_counts[cal.STEM_ELEMENTS[fp[key]["stem"]]] += 1
        visible_counts[cal.BRANCH_ELEMENTS[fp[key]["branch"]]] += 1
    missing = [el for el, c in visible_counts.items() if c == 0]
    strongest = max(ELEMENTS, key=lambda el: scores[el])
    weakest = min(ELEMENTS, key=lambda el: scores[el])

    # 大运
    year_stem_idx = fp["year"]["stem"]
    year_yang = year_stem_idx % 2 == 0
    is_male = gender == "男"
    forward = (year_yang and is_male) or ((not year_yang) and (not is_male))
    prev_jie, next_jie = cal.surrounding_jie(dt)
    if forward:
        diff_days = (next_jie[1] - dt).total_seconds() / 86400
        boundary_name = next_jie[0]
    else:
        diff_days = (dt - prev_jie[1]).total_seconds() / 86400
        boundary_name = prev_jie[0]
    diff_days = max(diff_days, 0.0)
    month_gz_idx = None
    for i in range(60):
        if i % 10 == fp["month"]["stem"] and i % 12 == fp["month"]["branch"]:
            month_gz_idx = i
            break
    # 《千里命稿》每足三日折一年，余数一日折百二十天，一时辰折十天。
    whole, rem = divmod(diff_days, 3)
    start_dt = _anniversary(dt, int(whole)) + timedelta(seconds=round(rem*120*86400))
    start_age = whole + rem/3
    start_years = int(whole)
    start_months, start_days = divmod(int(rem*120), 30)
    water_flow = yongshen.water_flow(fp)
    cycles = []
    step = 1 if forward else -1
    for i in range(1, 11):
        idx = (month_gz_idx + step * i) % 60
        stem = cal.STEMS[idx % 10]
        branch = cal.BRANCHES[idx % 12]
        god = ten_god(day_stem, stem)
        cyc_start_age = round(start_age + (i - 1) * 10, 1)
        begin = _anniversary(start_dt, (i-1)*10)
        end = _anniversary(start_dt, i*10)
        cyc_start_year = begin.year
        cycles.append({
            "index": i,
            "gz": stem + branch,
            "stem": stem,
            "branch": branch,
            "stem_element": cal.STEM_ELEMENTS[idx % 10],
            "branch_element": cal.BRANCH_ELEMENTS[idx % 12],
            "ten_god": god,
            "nayin": nayin_of(stem + branch),
            "start_age": cyc_start_age,
            "end_age": round(cyc_start_age + 10, 1),
            "start_year": cyc_start_year,
            "start_at": begin.isoformat(" "),
            "end_at": end.isoformat(" "),
            "end_year": cyc_start_year + 9,
            **luck_support(cal.STEM_ELEMENTS[idx % 10], cal.BRANCH_ELEMENTS[idx % 12],
                           favorable_elements, avoid_elements, flow_branch=branch if water_flow else ""),
        })

    now = _parse_dt(payload["as_of"]) if payload.get("as_of") else datetime.now()
    now_pillars = cal.get_four_pillars(now)
    current_year_gz = now_pillars["year"]["gz"]
    current_solar_year = now_pillars["solar_year"]
    current_cycle = None
    for c in cycles:
        if datetime.fromisoformat(c["start_at"]) <= now < datetime.fromisoformat(c["end_at"]):
            current_cycle = c
            break

    shensha = _compute_shensha(fp, day_stem)

    sorted_gods = sorted(ten_god_weight.items(), key=lambda kv: kv[1], reverse=True)
    top_gods = [g for g, _ in sorted_gods[:3]]

    # 文案生成
    qiongtong_display = "\n".join(
        f"《穷通宝鉴》{p['title']}第{p['line']}行 {p['text']}" for p in tiaohou["passages"])

    primary_names = "、".join(primary_elements)
    fuyi_names = "、".join(fuyi_elements)
    avoid_names = "、".join(avoid_elements)
    tiaohou_names = "、".join(tiaohou_stems)
    top_god_text = "、".join(top_gods) if top_gods else "五行平和"
    god_desc = " ".join(TEN_GOD_DESC.get(g, "") for g in top_gods[:2])
    basis_text = "；".join(f"{b['label']}加{b['points']}分，{b['note']}" for b in strength_basis[1:])
    if not basis_text:
        basis_text = "无额外得令、通根、得势与合局加成"

    summary = (
        f"日主{day_stem}{day_el} 生于{fp['month']['name']} 判为{strength_level} "
        + f"全局主用{primary_names}"
        + (f" 调候取{tiaohou_names}" if tiaohou_stems else "")
    )

    sections = [
        {
            "title": "命局总览",
            "content": (
                f"{name}，{gender}命，生于公历 {dt.strftime('%Y年%m月%d日 %H时%M分')}。"
                f"四柱为 {fp['year']['gz']}年 {fp['month']['gz']}月 {fp['day']['gz']}日 {fp['hour']['gz']}时。"
                f"日主为{day_stem}{day_el}，{'阳' if day_yang else '阴'}干，生于{fp['month']['name']}，"
                f"月令为{cal.BRANCHES[fp['month']['branch']]}{month_branch_el}，{'得令' if de_ling else '得生' if de_sheng else '失令'}。"
                f"五行以{strongest}气最盛，{weakest}气相对偏弱"
                + (f"，原局表面不见{'、'.join(missing)}" if missing else "，五行俱全")
                + f"。综合旺衰判为{strength_level}。"
            ),
        },
        {
            "title": "五行与喜用",
            "content": (
                f"日主{day_el}基础生扶力量约占{raw_score}分，克泄耗约占{100 - raw_score}分。"
                f"再计入得令、通根、得势与合局，旺衰指数为{strength_score}分，判为{strength_level}。"
                f"旺衰依据：{basis_text}。"
                + (f"综合{tiaohou['month']}{day_stem}日所引各段，以{tiaohou_names}为调候用神，五行属{'、'.join(tiaohou_elements)}。" if tiaohou_stems else "")
                + f"{fuyi_reason}扶抑参考取{fuyi_names}，相对宜避{'、'.join(fuyi_avoid)}。"
                + f"全局主用{primary_names}，依据为{use_reason}。"
                + (f"次用{'、'.join(secondary_elements)}。" if secondary_elements else "")
                + (f"全局宜避{avoid_names}。" if avoid_names else "") + caution
            ),
        },
    ]
    for ref in references:
        sections.append({"title": "同柱评语", "source": ref["source"], "verbatim": True,
                         "content": f"《{ref['source']}》第{ref['line']}行 {ref['text']}"})
    if tiaohou_display := "。".join(
        f"{r['stem']}为{r['role']}，{r['condition']}，据第{r['line']}行" for r in roles
    ):
        sections.append({"title": "调候取舍", "content": tiaohou_display + "。"})
    if qiongtong_display:
        sections.append({
            "title": "调候用神",
            "content": qiongtong_display,
            "verbatim": True,
            "source": "穷通宝鉴",
        })
    sections.append({
        "title": "十神心性",
        "content": (
            f"四柱十神以{top_god_text}较为显著。{god_desc}"
            "十神只示性情倾向与行事方式，具体表现仍与成长环境及个人选择相关。"
        ),
    })
    if shensha:
        sha_lines = "；".join(f"{s['name']}临{s['position']}{s['branch']}，{s['note']}" for s in shensha[:5])
        sections.append({"title": "神煞提示", "content": sha_lines + "。"})
    else:
        sections.append({"title": "神煞提示", "content": "四柱神煞较为平和，未见明显冲激之星，整体以五行本气论之即可。"})

    first_cycles = "；".join(
        f"{c['gz']}运 {c['start_age']}岁至{c['end_age']}岁 主{c['ten_god']}"
        for c in cycles[:5]
    )
    luck_text = (
        f"命局{'阳' if year_yang else '阴'}年{'男' if is_male else '女'}命，大运{'顺行' if forward else '逆行'}，"
        f"以{boundary_name}为界推算，出生后约{start_years}年{start_months}个月起运，于{start_dt.strftime('%Y年%m月%d日 %H:%M:%S')}交入首步大运。"
        f"前五步大运为：{first_cycles}。"
    )
    if current_cycle:
        luck_text += (
            f"当前流年为{current_year_gz}年，正行{current_cycle['gz']}大运，大运天干主{current_cycle['ten_god']}，"
            f"干支五行属{current_cycle['stem_element']}、{current_cycle['branch_element']}，{current_cycle['support_label']}。"
        )
    sections.append({"title": "大运走势", "content": luck_text})

    sections.append({
        "title": "典籍参证",
        "content": f"《滴天髓》论{day_stem}曰：{DITIANSUI_STEM_VERSE[day_stem]}",
        "source": "滴天髓",
    })
    sections.append({
        "title": "综合建议",
        "content": (
            f"日常行事可多亲近{primary_names}之性，环境与配色可参考相应意象，"
            f"遇事少用{avoid_names or '偏颇'}之偏，审时度势，动静合宜。"
        ),
    })

    return {
        "technique": "bazi",
        "name": name,
        "gender": gender,
        "birth": {
            "datetime": dt.strftime("%Y-%m-%d %H:%M"),
            "text": dt.strftime("%Y年%m月%d日 %H时%M分"),
            "calendar": "公历",
            "city": payload.get("city", ""),
            "prev_jie": fp["prev_jie"],
            "next_jie": fp["next_jie"],
        },
        "pillars": pillars_list,
        "day_master": {"stem": day_stem, "element": day_el, "yinyang": "阳" if day_yang else "阴"},
        "five_elements": {
            "counts": visible_counts,
            "scores": {el: round(scores[el], 2) for el in ELEMENTS},
            "strongest": strongest,
            "weakest": weakest,
            "missing": missing,
        },
        "strength": {
            "level": strength_level,
            "score": strength_score,
            "raw_score": raw_score,
            "support": round(support, 2),
            "drain": round(total_score - support, 2),
            "de_ling": de_ling,
            "de_sheng": de_sheng,
            "basis": strength_basis,
        },
        "favorable": {
            "elements": favorable_elements,
            "water_flow": water_flow,
            "primary": primary_elements,
            "secondary": secondary_elements,
            "fuyi_elements": fuyi_elements,
            "avoid": avoid_elements,
            "reason": use_reason,
            "fuyi_reason": fuyi_reason,
            "case_references": references,
            "caution": caution,
            "tiaohou_stems": tiaohou_stems,
            "tiaohou_elements": tiaohou_elements,
        },
        "tiaohou": {
            **tiaohou,

            "source": "穷通宝鉴",
        },
        "ten_gods": {
            "weights": {k: round(v, 2) for k, v in sorted_gods},
            "top": top_gods,
        },
        "shensha": shensha,
        "luck": {
            "direction": "顺行" if forward else "逆行",
            "boundary": boundary_name,
            "start_years": start_years,
            "start_months": start_months,
            "start_days": start_days,
            "start_age": round(start_age, 1),
            "start_text": f"出生后约{start_years}年{start_months}个月起运",
            "start_date": start_dt.strftime("%Y年%m月%d日 %H:%M:%S"),
            "start_at": start_dt.isoformat(" "),
            "cycles": cycles,
            "current_cycle": current_cycle,
        },
        "current_year": {
            "year": current_solar_year,
            "gz": current_year_gz,
            "ten_god": ten_god(day_stem, current_year_gz[0]),
        },
        "summary": summary,
        "sections": sections,
    }
