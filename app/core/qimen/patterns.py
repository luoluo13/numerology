from __future__ import annotations

import re
from typing import Any

from . import constants as C
from ..topics import match_topic
from .keying_data import SAN_QI_GONG, SHI_GAN

KEYING_JI = {
    "青龙返首", "飞鸟跌穴", "青龙耀明", "青龙合灵", "奇仪顺遂", "奇仪相佐",
    "日月并行", "天乙会合", "小蛇化龙", "青龙华盖", "青龙转光", "相佐",
    "青龙和会", "贵人迁官", "大吉", "吉", "交泰", "天遁", "地遁", "人遁",
    "谋事就成", "五神互合", "青龙耀明", "奇仪相佐", "犬遇青龙", "狱神得奇",
    "奇入太阴", "星随月转", "华盖孛师", "华盖蓬星", "月奇朱雀", "华盖逢星", "小蛇",
}
KEYING_XIONG = {
    "青龙逃走", "白虎猖狂", "朱雀投江", "螣蛇妖矫", "太白入荧", "荧入太白",
    "大格", "小格", "刑格", "伏宫格", "飞宫格", "伏干格", "飞干格", "岁格",
    "月格", "日格", "时格", "青龙折足", "青龙入天牢", "贵人入狱", "地户逢鬼",
    "火入勾陈", "朱雀入墓", "地网高张", "地刑玄武", "天网四张", "太白入网",
    "网盖天牢", "螣蛇相缠", "凶蛇入狱", "水蛇入火", "干合蛇刑", "蛇入地罗",
    "华盖地户", "困龙被伤", "白虎出力", "亭亭之格", "入狱自刑", "游魂入墓",
    "墓神不明", "火孛地户", "伏吟", "伏吟天庭", "天牢华盖", "门迫",
    "飞宫", "太白天乙伏宫", "太白同宫", "白虎乾格", "太白蓬星", "干合孛师",
    "幼女奸淫", "复见螣蛇", "朱雀入狱", "太孛入刑", "火入天罗", "月奇孛师",
    "日奇入雾", "日奇被刑", "日奇入地", "日奇伏吟", "年月日时格", "利阴害阳",
}

# 单宫核心格局：天盘干、地盘干 -> 名称、吉凶、级别、断语
SHIGAN_GEJU: dict[tuple[str, str], tuple[str, str, str, str]] = {
    ("乙", "辛"): ("青龙逃走", "凶", "bad", "乙奇加地盘辛金，金克木，主失财破败、走失逃亡。"),
    ("辛", "乙"): ("白虎猖狂", "凶", "bad", "辛金加地盘乙奇，金克木，主口舌争竞、婚姻不利。"),
    ("癸", "丁"): ("螣蛇妖矫", "凶", "bad", "癸水加地盘丁火，水火相激，主文书官司、忧惶多阻。"),
    ("丁", "癸"): ("朱雀投江", "凶", "bad", "丁火加地盘癸水，主文书遗失、词讼牵连、消息不通。"),
    ("庚", "丙"): ("太白入荧", "凶", "bad", "庚金加地盘丙火，金入火乡，主客争战、宜防外患。"),
    ("丙", "庚"): ("荧入太白", "凶", "bad", "丙火加地盘庚金，主事可退避，争竞不利。"),
    ("庚", "癸"): ("大格", "凶", "bad", "庚加地盘癸水，图谋不通，求人不见，远行多阻。"),
    ("庚", "壬"): ("小格", "凶", "bad", "庚加地盘壬水，又称上格，谋为阻隔，不宜远行。"),
    ("庚", "己"): ("刑格", "凶", "bad", "庚加地盘己土，主刑伤阻滞，求谋先动者不利。"),
}

GLOBAL_SOURCES = {
    "geju": "《奇门遁甲统宗》奇门四十格",
    "ge": "《烟波钓叟歌》",
    "yan": "《遁甲演义》卷二",
}


def _short(text: str, limit: int = 72) -> str:
    text = (text or "").replace("「", "").replace("」", "").strip()
    for sep in ("。", "；"):
        idx = text.find(sep)
        if 0 < idx < limit:
            text = text[: idx + 1]
            break
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def _stem_effective(stem: str, gz: str, xun_map: dict[str, str]) -> str:
    if stem != "甲":
        return stem
    if gz in xun_map:
        return xun_map[gz]
    return "戊"


def _is_ji_keying(name: str, text: str) -> str:
    if name in KEYING_JI:
        return "吉"
    if name in KEYING_XIONG:
        return "凶"
    if text.startswith("大吉") or text.startswith("吉格") or text.startswith("吉，"):
        return "吉"
    if text.startswith("凶") or text.startswith("大凶") or text.startswith("凶格"):
        return "凶"
    return "中"


def _breaks(stem, gong, gate):
    reasons = []
    if gate and C.ELEMENT_CONTROLS[C.GATE_ELEMENT[gate]] == C.PALACES[gong]["element"]:
        reasons.append("门迫")
    if gong in (C.QI_MU_PALACE.get(stem), C.SHI_GAN_MU_PALACE.get(stem)):
        reasons.append("入墓")
    if gong == C.YI_XING_PALACE.get(stem):
        reasons.append("击刑")
    return reasons


def _star_score(star_luck: str, state: str) -> int:
    # 演义旺相轻重，分数是本项目宫分刻度。
    if star_luck in ("上吉", "小吉"):
        return 2 if state in ("旺", "相") else 0
    if star_luck == "大凶":
        return -1 if state in ("旺", "相") else -2
    if star_luck == "小凶":
        return 0 if state in ("旺", "相") else -1
    return 0


def _palace(chart: dict[str, Any], gong: int) -> dict[str, Any]:
    return next(p for p in chart["palaces"] if p["gong"] == gong)


def _gz_xun_yi(gz: str) -> str:
    from .. import calendar as cal
    gz = str(gz or "")
    if len(gz) != 2:
        return "戊"
    for i in range(60):
        if cal.ganzhi_of_index(i) == gz:
            head = cal.ganzhi_of_index(i - i % 10)
            return C.JIA_XUN[head]
    return "戊"


def _palace_relation(a: dict[str, Any], b: dict[str, Any], a_label: str, b_label: str) -> str:
    if a["gong"] == b["gong"]:
        return f"{a_label}与{b_label}同宫，气机相并"
    ae, be = a["element"], b["element"]
    if C.ELEMENT_GENERATES[ae] == be:
        return f"{a_label}生{b_label}"
    if C.ELEMENT_GENERATES[be] == ae:
        return f"{b_label}生{a_label}"
    if C.ELEMENT_CONTROLS[ae] == be:
        return f"{a_label}克{b_label}"
    if C.ELEMENT_CONTROLS[be] == ae:
        return f"{b_label}克{a_label}"
    return f"{a_label}与{b_label}比和"


def _add_pattern(patterns: list[dict[str, Any]], palace_patterns: dict[int, list[str]],
                 name: str, kind: str, level: str, gong: int | None,
                 source: str, text: str) -> None:
    if any(item["name"] == name and item["gong"] == gong for item in patterns):
        return
    palace_name = C.PALACES[gong]["name"] if gong else "全局"
    patterns.append({
        "name": name,
        "kind": kind,
        "level": level,
        "gong": gong,
        "palace": palace_name,
        "source": source,
        "text": text,
    })
    if gong and name not in palace_patterns.setdefault(gong, []):
        palace_patterns[gong].append(name)


def _leader_pair(tg, dg, leader):
    if (tg, dg) not in ((leader, "丙"), ("丙", leader)):
        return None
    if leader == "庚":
        return ("飞悖" if tg == leader else "符悖", "凶", "bad",
                "庚为值符与丙相遇，按格勃论，行兵宜守。")
    if tg == leader:
        return ("青龙返首", "吉", "great", f"旬首{leader}临丙，遇吉门更利行动。")
    return ("飞鸟跌穴", "吉", "great", f"丙临本旬甲所遁之{leader}，结合宫门看进取之利。")


def analyze(chart: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    context = context or {}
    fp = chart["pillars"]
    year_gz, month_gz = fp["year"]["gz"], fp["month"]["gz"]
    year_stem, month_stem = year_gz[0], month_gz[0]
    day_stem, hour_stem = fp["day"]["gz"][0], fp["hour"]["gz"][0]
    xun_head = chart["xun"]["head"]
    xun_yi = chart["xun"]["yi"]
    xun_palace = chart["xun"]["palace"]
    target_raw = chart["zhifu"]["target_raw_palace"]
    target_palace = chart["zhifu"]["landed_palace"]
    zhishi_palace = chart["zhishi"]["landed_palace"]

    def gz_xun_yi(gz: str) -> str:
        from .. import calendar as cal
        idx = next(i for i in range(60) if cal.ganzhi_of_index(i) == gz)
        head = cal.ganzhi_of_index(idx - idx % 10)
        return C.JIA_XUN[head]

    year_eff = _stem_effective(year_stem, year_gz, {year_gz: gz_xun_yi(year_gz)})
    month_eff = _stem_effective(month_stem, month_gz, {month_gz: gz_xun_yi(month_gz)})
    day_eff = _stem_effective(day_stem, fp["day"]["gz"], {fp["day"]["gz"]: gz_xun_yi(fp["day"]["gz"])})
    hour_eff = _stem_effective(hour_stem, fp["hour"]["gz"], {fp["hour"]["gz"]: xun_yi})

    patterns: list[dict[str, Any]] = []
    palace_patterns: dict[int, list[str]] = {}

    # 宫位：十干克应、核心格局、迫墓刑、三遁三诈等
    for p in chart["palaces"]:
        gong = p["gong"]
        if p["is_center"]:
            p["keying"] = []
            p["flags"] = []
            p["pattern_names"] = []
            p["score"] = 0
            continue
        tian_gans = p["tian_gan"]
        di_gan = p["di_gan"]
        gate = p["gate"]
        god = p["god"]
        keying_list: list[dict[str, Any]] = []
        seen_names: set[str] = set()
        flags: list[str] = []

        for tg in tian_gans:
            origin = "中宫寄干" if tg == chart["di_gan"][5] else "本干"
            reasons = _breaks(tg, gong, gate)
            broken = tg == "戊" and di_gan == "丙" and bool(reasons)
            item = SHI_GAN.get((tg, di_gan))
            if item:
                name, text = item
                if not name:
                    name = f"{tg}加{di_gan}"
                kind = _is_ji_keying(name, text)
                if broken:
                    name, kind = "青龙返首逢阻", "凶"
                elif tg == "戊" and di_gan in ("乙", "癸") and p["gate_luck"] == "凶":
                    kind = "凶"
                elif tg == "戊" and di_gan == "丁" and set(reasons) & {"入墓", "门迫"}:
                    kind = "凶"
                if name not in seen_names:
                    seen_names.add(name)
                    keying_list.append({
                        "name": name,
                        "kind": kind,
                        "tian_gan": tg,
                        "di_gan": di_gan,
                        "text": text,
                        "origin": origin,
                        "conditions": reasons,
                    })
            leader_pair = _leader_pair(tg, di_gan, xun_yi)
            geju = leader_pair or SHIGAN_GEJU.get((tg, di_gan))
            if broken and not geju:
                geju = ("青龙返首逢阻", "凶", "bad", "")
            if geju:
                name, kind, level, text = geju
                source = GLOBAL_SOURCES["geju"]
                if leader_pair:
                    source = "《奇门遁甲统宗》33、102–103、1014行，《遁甲演义》154、158行"
                if broken or (leader_pair and kind == "吉" and reasons):
                    name, kind, level = name.removesuffix("逢阻") + "逢阻", "凶", "bad"
                    text = f"{origin}{tg}加{di_gan}，遇{'、'.join(reasons)}，吉事成凶。"
                _add_pattern(patterns, palace_patterns, name, kind, level, gong,
                             "《奇门遁甲秘笈》卷二" if broken else source, text)

            # 伏干、飞干、岁格、月格、日格、时格、伏宫、飞宫、符悖、飞悖
            if tg == "庚":
                if di_gan == xun_yi:
                    _add_pattern(patterns, palace_patterns, "伏宫格", "凶", "bad", gong,
                                 GLOBAL_SOURCES["ge"], "庚加地盘值符，主客俱不利，谋为多阻。")
                match_labels = []
                if di_gan == year_eff:
                    match_labels.append("岁格")
                if di_gan == month_eff:
                    match_labels.append("月格")
                if di_gan == hour_eff:
                    match_labels.append("时格")
                for label in match_labels:
                    _add_pattern(patterns, palace_patterns, label, "凶", "caution", gong,
                                 GLOBAL_SOURCES["ge"], f"庚临{label[0]}干，谋为多有阻隔。")
                if di_gan == day_eff:
                    _add_pattern(patterns, palace_patterns, "伏干格", "凶", "bad", gong,
                                 GLOBAL_SOURCES["ge"], "庚加日干，主客相伤，守则多阻。")
            if di_gan == "庚":
                if tg == xun_yi:
                    _add_pattern(patterns, palace_patterns, "飞宫格", "凶", "bad", gong,
                                 GLOBAL_SOURCES["ge"], "值符加庚，主客俱凶，宜固守不宜轻进。")
                if tg == day_eff:
                    _add_pattern(patterns, palace_patterns, "飞干格", "凶", "bad", gong,
                                 GLOBAL_SOURCES["ge"], "日干加庚，争竞不利，主客两伤。")

            if tg == "丙" and di_gan == hour_eff and not leader_pair:
                _add_pattern(patterns, palace_patterns, "丙加时干悖格", "凶", "caution", gong,
                             GLOBAL_SOURCES["yan"], "丙加时干，主纲纪紊乱，举事多阻。")

            # 三奇入墓
            if tg in C.QI_MU_PALACE and C.QI_MU_PALACE[tg] == gong:
                label = "三奇入墓"
                if label not in flags:
                    flags.append(label)
                _add_pattern(patterns, palace_patterns, label, "凶", "caution", gong,
                             GLOBAL_SOURCES["ge"], f"{tg}奇临{C.PALACES[gong]['name']}入墓，奇气受困。")
            # 六仪击刑
            if tg in C.YI_XING_PALACE and C.YI_XING_PALACE[tg] == gong:
                label = "六仪击刑"
                if label not in flags:
                    flags.append(label)
                _add_pattern(patterns, palace_patterns, label, "凶", "bad", gong,
                             GLOBAL_SOURCES["ge"], f"天盘{tg}临{C.PALACES[gong]['name']}，六仪击刑，多主阻滞刑伤。")
            # 三奇得使
            if di_gan == xun_yi and (
                (tg == "乙" and xun_head in ("甲戌", "甲午"))
                or (tg == "丙" and xun_head in ("甲子", "甲申"))
                or (tg == "丁" and xun_head in ("甲辰", "甲寅"))
            ):
                _add_pattern(patterns, palace_patterns, "三奇得使", "吉", "good", gong,
                             GLOBAL_SOURCES["ge"], f"{tg}奇临旬首仪，得使有力，谋为多利。")
            # 三奇到宫
            qi_gong = SAN_QI_GONG.get((tg, C.PALACES[gong]["trigram"]))
            if qi_gong:
                qi_brief = re.split(r"[。；]", qi_gong[1], maxsplit=1)[0][:24]
                kind = "吉" if "吉" in qi_brief else ("凶" if "凶" in qi_brief else "中")
                keying_list.append({
                    "name": qi_gong[0] or f"{tg}奇到宫",
                    "kind": kind,
                    "tian_gan": tg,
                    "di_gan": di_gan,
                    "text": f"{tg}奇到{C.PALACES[gong]['trigram']}，{qi_gong[1]}",
                })

        # 门迫、门制
        if gate:
            gate_el = C.GATE_ELEMENT[gate]
            palace_el = p["element"]
            if C.ELEMENT_CONTROLS[gate_el] == palace_el:
                flags.append("门迫")
                _add_pattern(patterns, palace_patterns, "门迫", "凶", "caution", gong,
                             GLOBAL_SOURCES["ge"], f"{gate}五行克宫，吉门被迫吉事成凶，凶门被迫事更阻。")
            elif C.ELEMENT_CONTROLS[palace_el] == gate_el:
                flags.append("门制")
                _add_pattern(patterns, palace_patterns, "门制", "凶", "caution", gong,
                             GLOBAL_SOURCES["ge"], f"宫克{gate}，门受宫制，谋为费力。")

        # 三奇吉门、三诈、三遁、神鬼风云龙虎遁
        has_qi = any(tg in ("乙", "丙", "丁") for tg in tian_gans)
        qi_set = {tg for tg in tian_gans if tg in ("乙", "丙", "丁")}
        if gate in ("开门", "休门", "生门") and has_qi and "门迫" not in flags:
            _add_pattern(patterns, palace_patterns, "三奇吉门", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "吉门合三奇，万事称心，谋为多遂。")
        if gate == "生门" and "丙" in qi_set and di_gan == "丁":
            _add_pattern(patterns, palace_patterns, "天遁", "吉", "great", gong,
                         GLOBAL_SOURCES["ge"], "生门合丙奇临地盘六丁，得月华之蔽，百事生旺。")
        if gate == "开门" and "乙" in qi_set and di_gan == "己":
            _add_pattern(patterns, palace_patterns, "地遁", "吉", "great", gong,
                         GLOBAL_SOURCES["ge"], "开门合乙奇临地盘六己，得日精之蔽，谋为皆吉。")
        if gate == "休门" and "丁" in qi_set and god == "太阴":
            _add_pattern(patterns, palace_patterns, "人遁", "吉", "great", gong,
                         GLOBAL_SOURCES["ge"], "休门合丁奇临太阴，得星精之蔽，宜密谋谒贵。")
        if gate in ("开门", "休门", "生门") and has_qi and god in ("太阴", "九地", "六合"):
            name = {"太阴": "真诈", "九地": "重诈", "六合": "休诈"}[god]
            _add_pattern(patterns, palace_patterns, name, "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], f"吉门三奇合{god}，{name}利藏形谋事。")
        if gate == "生门" and "丙" in qi_set and god == "九天":
            _add_pattern(patterns, palace_patterns, "神遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "丙奇合九天临生门，宜祷神谋计、扬名进取。")
        if gate == "杜门" and "乙" in qi_set and god == "九地":
            _add_pattern(patterns, palace_patterns, "鬼遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "乙奇合九地临杜门，宜潜藏侦察、密谋行计。")
        if (
            (gate in ("开门", "休门", "生门") and "乙" in qi_set and gong == 4)
            or (gate == "开门" and "丙" in qi_set and gong == 4)
        ):
            _add_pattern(patterns, palace_patterns, "风遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "三吉门合乙奇临巽宫，或开门合丙奇临巽，得灵风之蔽，顺风多助。")
        if gate in ("开门", "休门", "生门") and "乙" in qi_set and di_gan == "辛":
            _add_pattern(patterns, palace_patterns, "云遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "乙奇合吉门临六辛，得云精之蔽，宜藏形蔽敌。")
        if gate == "休门" and "乙" in qi_set and (gong == 1 or di_gan == "癸"):
            _add_pattern(patterns, palace_patterns, "龙遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "休门合乙奇临坎宫或六癸，得龙神之助，宜祈雨谋水。")
        if (gate == "休门" and "乙" in qi_set and gong == 8 and di_gan == "辛") or (
            gate == "生门" and "辛" in tian_gans and gong == 8
        ):
            _add_pattern(patterns, palace_patterns, "虎遁", "吉", "good", gong,
                         GLOBAL_SOURCES["ge"], "乙奇或辛仪合吉门临艮宫，得虎威，宜设伏守险。")

        p["keying"] = keying_list
        p["flags"] = flags

    # 时干入墓
    if hour_stem in C.SHI_GAN_MU_PALACE and target_raw == C.SHI_GAN_MU_PALACE[hour_stem]:
        _add_pattern(patterns, palace_patterns, "时干入墓", "凶", "caution", target_palace,
                     GLOBAL_SOURCES["ge"], f"时干{hour_stem}临墓宫，谋事迟滞，宜守不宜急进。")
        _palace(chart, target_palace)["flags"].append("时干入墓")

    # 玉女守门
    if _palace(chart, zhishi_palace)["di_gan"] == "丁":
        _add_pattern(patterns, palace_patterns, "玉女守门", "吉", "good", zhishi_palace,
                     GLOBAL_SOURCES["ge"], "地盘六丁守值使之门，宜阴私和合、密谋求谋。")

    # 天网四张
    for p in chart["palaces"]:
        if p["is_center"]:
            continue
        check_qian = (p["gong"] == target_palace and target_raw == 5) or (
            p["gong"] == target_raw and target_raw != 5
        )
        if check_qian and "癸" in p["tian_gan"]:
            high = p["gong"] >= 6
            text = "六癸临时干，天网四张，网高则阻滞明显，宜静守待时。" if high else "六癸临时干，天网四张，网低尚有出路，宜谨慎退守。"
            _add_pattern(patterns, palace_patterns, "天网四张", "凶", "caution", p["gong"],
                         GLOBAL_SOURCES["ge"], text)
            break

    # 五不遇时
    hour_el = C.STEM_ELEMENT[hour_stem]
    day_el = C.STEM_ELEMENT[day_stem]
    if (
        C.ELEMENT_CONTROLS[hour_el] == day_el
        and C.STEM_YINYANG[hour_stem] == C.STEM_YINYANG[day_stem]
    ):
        _add_pattern(patterns, palace_patterns, "五不遇时", "凶", "caution", None,
                     GLOBAL_SOURCES["ge"], "时干克日干，号为日月损光明，百事多阻，宜避不宜进。")

    # 伏吟反吟：以首星天蓬落宫判断，落本宫为伏吟，落离九对宫为反吟
    peng_gong = next((p["gong"] for p in chart["palaces"] if p["star"] == "天蓬"), None)
    star_fuyin = peng_gong == 1
    star_fanyin = peng_gong == 9
    gates = {p["gong"]: p["gate"] for p in chart["palaces"] if p["gate"]}
    gate_fuyin = all(gates.get(g) == C.PALACES[g]["gate"] for g in C.RING if g in gates)
    gate_fanyin = all(
        gates.get(C.RING[(i + 4) % 8]) == C.PALACES[C.RING[i]]["gate"] for i in range(8)
    )
    if star_fuyin or gate_fuyin:
        text = "九星或八门各归本宫，事物迟滞少变，宜守成静待，不宜勉强进动。"
        _add_pattern(patterns, palace_patterns, "伏吟", "凶", "caution", None, GLOBAL_SOURCES["ge"], text)
    if star_fanyin or gate_fanyin:
        text = "九星或八门临对冲之宫，主反复变动，谋为易生翻转，宜预留退路。"
        _add_pattern(patterns, palace_patterns, "反吟", "凶", "caution", None, GLOBAL_SOURCES["ge"], text)

    for p in chart["palaces"]:
        p["pattern_names"] = list(palace_patterns.get(p["gong"], []))

    # 宫位评分
    for p in chart["palaces"]:
        if p["is_center"]:
            p["score"] = 0
            continue
        score = 0
        gate_luck = p["gate_luck"]
        score += {"吉": 2, "中": 0, "凶": -2}.get(gate_luck, 0)
        if p["gate_wang"]:
            score += 1
        score += _star_score(p["star_luck"], p["star_state"])
        score += 1 if C.GOD_LUCK.get(p["god"]) == "吉" else (-1 if C.GOD_LUCK.get(p["god"]) == "凶" else 0)
        if any(tg in ("乙", "丙", "丁") for tg in p["tian_gan"]):
            score += 1
        if p["kong"]:
            score -= 1
        for pat in patterns:
            if pat["gong"] != p["gong"]:
                continue
            if pat["level"] == "great":
                score += 3
            elif pat["level"] == "good":
                score += 2
            elif pat["level"] == "bad":
                score -= 3
            elif pat["level"] == "caution":
                score -= 1
        p["score"] = score

    zhifu_p = _palace(chart, target_palace)
    zhishi_p = _palace(chart, zhishi_palace)
    best_p = max((p for p in chart["palaces"] if not p["is_center"]), key=lambda x: x["score"])
    global_penalty = 0
    for pat in patterns:
        if pat["gong"] is None and pat["kind"] == "凶":
            weight = 2 if pat["name"] in ("五不遇时", "伏吟", "反吟", "天网四张") else 1
            global_penalty -= weight
    raw_score = round(zhifu_p["score"] * 0.5 + zhishi_p["score"] * 0.3 + best_p["score"] * 0.2) + global_penalty

    context = context or {}
    bm_ctx = context.get("benming")
    benming: dict[str, Any] | None = None
    if bm_ctx:
        year_gan = bm_ctx.get("gan") or ""
        if year_gan == "甲":
            eff_gan = _gz_xun_yi(bm_ctx.get("ganzhi") or "") if bm_ctx.get("ganzhi") else "戊"
        else:
            eff_gan = year_gan
        bm_palace = next((p for p in chart["palaces"] if not p["is_center"] and eff_gan in p["tian_gan"]), None)
        if bm_palace is None:
            bm_palace = next((p for p in chart["palaces"] if eff_gan in p["tian_gan"]), None)
        if bm_palace is not None:
            p_el = bm_palace["element"]
            s_el = C.STEM_ELEMENT[year_gan]
            if C.ELEMENT_GENERATES[p_el] == s_el:
                rel, rel_score = "宫生年干", 1
            elif p_el == s_el:
                rel, rel_score = "宫与年干比和", 1
            elif C.ELEMENT_CONTROLS[p_el] == s_el:
                rel, rel_score = "宫克年干", -1
            elif C.ELEMENT_GENERATES[s_el] == p_el:
                rel, rel_score = "年干生宫", 0
            else:
                rel, rel_score = "年干克宫", 0
            benming = {
                "gan": year_gan,
                "effective_gan": eff_gan,
                "ganzhi": bm_ctx.get("ganzhi", ""),
                "branch": bm_ctx.get("branch", ""),
                "birth_year": bm_ctx.get("birth_year"),
                "source": bm_ctx.get("source", ""),
                "gong": bm_palace["gong"],
                "name": bm_palace["name"],
                "direction": bm_palace["direction"],
                "trigram": bm_palace["trigram"],
                "element": bm_palace["element"],
                "star": bm_palace["star"],
                "gate": bm_palace["gate"],
                "god": bm_palace["god"],
                "tian_gan": bm_palace["tian_gan"],
                "di_gan": bm_palace["di_gan"],
                "star_state": bm_palace["star_state"],
                "score": bm_palace["score"],
                "flags": bm_palace["flags"],
                "patterns": bm_palace["pattern_names"],
                "kong": bm_palace["kong"],
                "horse": bm_palace["horse"],
                "relation": rel,
                "relation_score": rel_score,
            }
    if benming:
        adj = max(-3, min(3, int(round(benming["score"] * 0.4))))
        benming["fortune_adjust"] = adj
        raw_score += adj
    if raw_score >= 6:
        level, label = 5, "上吉"
    elif raw_score >= 3:
        level, label = 4, "吉"
    elif raw_score >= 0:
        level, label = 3, "中平"
    elif raw_score >= -3:
        level, label = 2, "多阻"
    else:
        level, label = 1, "不顺"

    # 综合吉方：三吉门无迫，优先不空亡之宫
    candidates = [
        p for p in chart["palaces"]
        if not p["is_center"] and p["gate"] in ("开门", "休门", "生门") and "门迫" not in p["flags"]
    ]
    non_kong = [p for p in candidates if not p["kong"]]
    lucky = sorted(non_kong or candidates, key=lambda x: x["score"], reverse=True)[:3]
    if not lucky:
        lucky = sorted((p for p in chart["palaces"] if not p["is_center"]), key=lambda x: x["score"], reverse=True)[:2]

    dir_ctx = context.get("direction")
    direction_info: dict[str, Any] | None = None
    if dir_ctx:
        dp = _palace(chart, dir_ctx["palace"])
        direction_info = {
            "text": dir_ctx.get("text", ""),
            "direction": dir_ctx.get("direction", ""),
            "gong": dp["gong"],
            "name": dp["name"],
            "palace_direction": dp["direction"],
            "star": dp["star"],
            "gate": dp["gate"],
            "god": dp["god"],
            "tian_gan": dp["tian_gan"],
            "di_gan": dp["di_gan"],
            "star_state": dp["star_state"],
            "score": dp["score"],
            "flags": dp["flags"],
            "patterns": dp["pattern_names"],
            "kong": dp["kong"],
            "horse": dp["horse"],
            "is_center": dp["is_center"],
        }

    # 用神提示
    question = chart.get("question") or ""
    topic = None
    explicit = str(context.get("topic") or "").strip()
    if explicit and explicit not in ("自动", "自动识别", "auto"):
        for keywords, rule in C.YONGSHEN_TOPICS:
            if explicit == rule["topic"]:
                topic = rule
                break
        if topic is None:
            topic = match_topic(explicit, C.YONGSHEN_TOPICS)
    if topic is None:
        topic = match_topic(question, C.YONGSHEN_TOPICS)
    yongshen_palaces: list[dict[str, Any]] = []
    if topic:
        for p in chart["palaces"]:
            if p["is_center"]:
                continue
            reasons = []
            if topic.get("gate") and p["gate"] == topic["gate"]:
                reasons.append(f"{topic['gate']}临宫")
            if topic.get("star") and p["star"] == topic["star"]:
                reasons.append(f"{topic['star']}临宫")
            if topic.get("god") and p["god"] == topic["god"]:
                reasons.append(f"{topic['god']}临宫")
            gan_key = topic.get("gan") or ""
            if gan_key:
                if gan_key == "值符":
                    if p["god"] == "值符":
                        reasons.append("值符临宫")
                else:
                    hits = [g for g in gan_key if g in p["tian_gan"] or g == p["di_gan"]]
                    if hits:
                        reasons.append("见" + "、".join(dict.fromkeys(hits)))
            if reasons:
                yongshen_palaces.append({
                    "gong": p["gong"],
                    "name": p["name"],
                    "direction": p["direction"],
                    "reasons": reasons,
                    "score": p["score"],
                    "summary": f"{p['name']} {p['direction']}方 神{p['god']} 星{p['star']} 门{p['gate']} 天盘{' '.join(p['tian_gan']) or '无'} 地盘{p['di_gan']}",
                })
        yongshen_palaces.sort(key=lambda x: x["score"], reverse=True)

    if yongshen_palaces:
        ys_top = _palace(chart, yongshen_palaces[0]["gong"])
        if benming:
            benming["yongshen_relation"] = _palace_relation(
                _palace(chart, benming["gong"]), ys_top, "年命宫", "用神宫"
            )
        if direction_info:
            direction_info["yongshen_relation"] = _palace_relation(
                _palace(chart, direction_info["gong"]), ys_top, "方位宫", "用神宫"
            )

    def brief(p: dict[str, Any]) -> dict[str, Any]:
        return {
            "gong": p["gong"],
            "name": p["name"],
            "direction": p["direction"],
            "star": p["star"],
            "gate": p["gate"],
            "god": p["god"],
            "tian_gan": p["tian_gan"],
            "di_gan": p["di_gan"],
            "score": p["score"],
            "flags": p["flags"],
        }

    highlights: list[str] = []
    cautions: list[str] = []
    if topic:
        highlights.append(f"所问取{topic['topic']}用神，{topic['desc']}")
    if benming:
        bm_line = (
            f"本命年干{benming['gan']}落{benming['name']}，门{benming['gate']} 星{benming['star']} "
            f"神{benming['god']}，宫评{benming['score']}，{benming['relation']}"
        )
        if benming.get("yongshen_relation"):
            bm_line += f"，{benming['yongshen_relation']}"
        highlights.append(bm_line)
        if benming["flags"]:
            cautions.append(f"本命宫见{'、'.join(dict.fromkeys(benming['flags']))}")
        if benming["kong"]:
            cautions.append("本命年干所落之宫逢空亡，谋为易成虚象")
        if benming["score"] < 0:
            cautions.append(f"本命年干{benming['gan']}所落{benming['name']}宫评偏低，谋事宜慎")
    if direction_info:
        if direction_info["is_center"]:
            dir_line = f"方位{direction_info['text']}属中五宫，无门无星，寄坤二宫参看"
        else:
            dir_line = (
                f"方位{direction_info['text']}属{direction_info['name']}，门{direction_info['gate']} "
                f"星{direction_info['star']} 神{direction_info['god']}，宫评{direction_info['score']}"
            )
        if direction_info.get("yongshen_relation"):
            dir_line += f"，{direction_info['yongshen_relation']}"
        if direction_info["is_center"] or direction_info["score"] >= 0:
            highlights.append(dir_line)
        else:
            cautions.append(dir_line)
        if direction_info["flags"]:
            cautions.append(f"方位宫见{'、'.join(dict.fromkeys(direction_info['flags']))}")
    for p in lucky[:2]:
        tags = []
        if any(tg in ("乙", "丙", "丁") for tg in p["tian_gan"]):
            tags.append("得奇")
        if p["star_luck"] in ("上吉", "小吉"):
            tags.append("吉星")
        if C.GOD_LUCK.get(p["god"]) == "吉":
            tags.append("吉神")
        tag_text = "、".join(tags) if tags else "门吉"
        highlights.append(f"{p['name']}在{p['direction']}方，{p['gate']}临宫，{tag_text}")
    good_names = [pat["name"] for pat in patterns if pat["kind"] == "吉" and pat["level"] in ("great", "good")]
    for name in dict.fromkeys(good_names):
        highlights.append(f"盘见{name}")
    bad_names = [pat["name"] for pat in patterns if pat["kind"] == "凶" and pat["level"] in ("bad", "caution")]
    for name in dict.fromkeys(bad_names):
        cautions.append(f"盘见{name}")
    if zhifu_p["flags"]:
        cautions.append("值符所临宫见" + "、".join(dict.fromkeys(zhifu_p["flags"])))
    if not highlights:
        highlights.append("盘面较为平和，宜依所问取用神宫位参看")
    if not cautions:
        cautions.append("未见明显凶格，仍须结合所问之事与实际处境判断")

    return {
        "patterns": patterns,
        "star_fuyin": star_fuyin,
        "star_fanyin": star_fanyin,
        "gate_fuyin": gate_fuyin,
        "gate_fanyin": gate_fanyin,
        "fortune": {
            "score": raw_score,
            "level": level,
            "label": label,
            "zhifu_score": zhifu_p["score"],
            "zhishi_score": zhishi_p["score"],
            "best": brief(best_p),
        },
        "lucky": [brief(p) for p in lucky],
        "yongshen": {
            "topic": topic["topic"] if topic else "综合吉方",
            "desc": topic["desc"] if topic else "未识别具体占问事项，以三吉门得奇、旺相无迫之宫为吉方。",
            "palaces": yongshen_palaces[:5] if yongshen_palaces else [brief(p) for p in lucky],
        },
        "benming": benming,
        "direction": direction_info,
        "waijing": context.get("waijing") or "",
        "highlights": highlights[:8],
        "cautions": cautions[:8],
    }
