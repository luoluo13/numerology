"""大六壬起课与断课，推演规则依据六壬大全入手法、课经集与神将释。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import calendar as cal

STEMS = cal.STEMS
BRANCHES = cal.BRANCHES
STEM_ELEMENTS = cal.STEM_ELEMENTS
BRANCH_ELEMENTS = cal.BRANCH_ELEMENTS

# 十干寄宫，出自入手法十干寄宫歌
JI_GONG = {"甲": "寅", "乙": "辰", "丙": "巳", "戊": "巳", "丁": "未", "己": "未", "庚": "申", "辛": "戌", "壬": "亥", "癸": "丑"}
# 地盘各宫所寄天干，用于涉害历数受克重数
JI_GAN = {"寅": "甲", "辰": "乙", "巳": "丙戊", "未": "丁己", "申": "庚", "戌": "辛", "亥": "壬", "丑": "癸"}
# 十干墓，出自六壬大全论墓神，鬼墓须从十干墓
SHIGAN_MU = {"甲": "未", "乙": "戌", "丙": "戌", "丁": "丑", "戊": "戌", "己": "丑", "庚": "丑", "辛": "辰", "壬": "辰", "癸": "未"}

# 月将随太阳过宫，中气交节后换将，出自十二神释
MONTH_GENERAL = {"雨水": "亥", "春分": "戌", "谷雨": "酉", "小满": "申", "夏至": "未", "大暑": "午", "处暑": "巳", "秋分": "辰", "霜降": "卯", "小雪": "寅", "冬至": "丑", "大寒": "子"}
YUEJIANG_NAMES = {"子": "神后", "丑": "大吉", "寅": "功曹", "卯": "太冲", "辰": "天罡", "巳": "太乙", "午": "胜光", "未": "小吉", "申": "传送", "酉": "从魁", "戌": "河魁", "亥": "登明"}

# 天乙贵人歌，甲戊庚牛羊，乙己鼠猴乡，丙丁猪鸡位，壬癸蛇兔藏，六辛逢马虎。前为昼贵，后为夜贵。
GUIREN = {
    "甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
    "乙": ("子", "申"), "己": ("子", "申"),
    "丙": ("亥", "酉"), "丁": ("亥", "酉"),
    "壬": ("巳", "卯"), "癸": ("巳", "卯"),
    "辛": ("午", "寅"),
}

# 十二天将以贵人为首顺布，次序出自天将总论
GENERALS = ["贵人", "螣蛇", "朱雀", "六合", "勾陈", "青龙", "天空", "白虎", "太常", "玄武", "太阴", "天后"]
AUSPICIOUS = {"贵人", "六合", "青龙", "太常", "太阴", "天后"}

XING = {"子": "卯", "丑": "戌", "寅": "巳", "卯": "子", "辰": "辰", "巳": "申", "午": "午", "未": "丑", "申": "寅", "酉": "酉", "戌": "未", "亥": "亥"}
LIUHE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯", "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}
GAN_HE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛", "辛": "丙", "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
SANHE_JU = {frozenset("申子辰"): "水局", frozenset("亥卯未"): "木局", frozenset("寅午戌"): "火局", frozenset("巳酉丑"): "金局"}
MU = {"木": "未", "火": "戌", "土": "辰", "金": "丑", "水": "辰"}
ELEMENT_CTRL = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
ELEMENT_GEN = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
MENG = {"寅", "申", "巳", "亥"}
ZHONG = {"子", "午", "卯", "酉"}
JI_SHEN = {"辰", "戌", "丑", "未"}

WANGXIANG = {
    "春": {"木": "旺", "火": "相", "水": "休", "金": "囚", "土": "死"},
    "夏": {"火": "旺", "土": "相", "木": "休", "水": "囚", "金": "死"},
    "秋": {"金": "旺", "水": "相", "土": "休", "火": "囚", "木": "死"},
    "冬": {"水": "旺", "木": "相", "金": "休", "土": "囚", "火": "死"},
    "四季": {"土": "旺", "金": "相", "火": "休", "木": "囚", "水": "死"},
}
SEASON_BY_MONTH = {0: "冬", 1: "四季", 2: "春", 3: "春", 4: "四季", 5: "夏", 6: "夏", 7: "四季", 8: "秋", 9: "秋", 10: "四季", 11: "冬"}

KETI_BASE = {"元首": 25, "重审": 8, "知一": 0, "涉害": -8, "蒿矢": -4, "弹射": -4, "虎视": -8, "冬蛇掩目": -8, "别责": -10, "八专": -8, "自任": -6, "自信": -6, "无依": -12, "井栏射": -10}
KETI_TEXT = {
    "元首": "一上克下，余课无克，象天，如君克臣，事由上而下，正统有序。统干之体，为六十四课之首，万事顺利，宜先动而利见大人。",
    "重审": "一下贼上，余课无克，象地，如臣犯君，事从下起，由内而外。事宜后动，再三审察则吉，求名求官有利。",
    "知一": "二上克下或二下贼上，取与日干阴阳相比者发用。事在比邻门户之间，亲疏相关，宜择近而从事。",
    "涉害": "俱比或俱不比，则涉害行来本家止，路逢多克为用取，孟深仲浅季当休。事多迟疑反覆，须察机微而后动。",
    "蒿矢": "神遥克日，如折蒿为矢，力弱难伤。占事始有惊恐，终却无妨，祸福俱轻，利主不利客。",
    "弹射": "日遥克神，如以泥丸遥射，傍物难中。事远难就，纵成亦虚名虚利，利客不利主，宜先动。",
    "虎视": "刚日昴星仰视，取酉上神为用，如虎视眈眈，刚断而明。惟潜藏稍吉，凡事宜静守。",
    "冬蛇掩目": "柔日昴星俯视，取酉下神为用，如冬蛇掩目，气息微弱。事多暗昧不明，宜谨言慎行。",
    "别责": "三课不备，无克亦无遥克，别取合神为用。凡事不备，主有留连，宜合众力以成事。",
    "八专": "干支同位，只有二课，无克则刚日顺数柔日逆数三神为用。二人同心，其利断金，不利奔波于外。",
    "自任": "刚日伏吟无克，取干上神为用。伏而不动，自信太过，宜静守不宜远行，事多拖延。",
    "自信": "柔日伏吟无克，取支上神为用。伏吟主静，事在迟疑，守旧则安，动则不利。",
    "无依": "返吟有克，天地相冲，事多反复动荡，去而复来，宜以动应之，不宜守常。",
    "井栏射": "返吟无克，取巳上神或亥上神为用，如立井栏遥射，事多迁变不居，内外不安。",
}


def _b(name: str) -> int:
    return BRANCHES.index(name)


def _chong(name: str) -> str:
    return BRANCHES[(_b(name) + 6) % 12]


def _el(branch: str) -> str:
    return BRANCH_ELEMENTS[_b(branch)]


def _rel_name(top_el: str, bottom_el: str) -> str:
    if ELEMENT_CTRL[top_el] == bottom_el:
        return "上克下"
    if ELEMENT_CTRL[bottom_el] == top_el:
        return "下贼上"
    if ELEMENT_GEN[top_el] == bottom_el:
        return "上生下"
    if ELEMENT_GEN[bottom_el] == top_el:
        return "下生上"
    return "比和"


def _qin(day_el: str, target_el: str) -> str:
    if ELEMENT_CTRL[target_el] == day_el:
        return "官鬼"
    if ELEMENT_CTRL[day_el] == target_el:
        return "妻财"
    if ELEMENT_GEN[target_el] == day_el:
        return "父母"
    if ELEMENT_GEN[day_el] == target_el:
        return "子孙"
    return "兄弟"


def _parse_datetime(raw: Any) -> datetime:
    if not raw:
        return datetime.now()
    text = str(raw).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").replace(hour=12)
    except ValueError as exc:
        raise ValueError("起课时间格式应为 年-月-日 时:分") from exc


def _yuejiang(dt: datetime) -> dict[str, str]:
    terms: list[tuple[str, datetime]] = []
    for year in (dt.year - 1, dt.year, dt.year + 1):
        terms.extend(cal.solar_terms_of_year(year))
    passed = [(name, when) for name, when in terms if name in MONTH_GENERAL and when <= dt]
    name, when = max(passed, key=lambda item: item[1])
    branch = MONTH_GENERAL[name]
    return {"branch": branch, "name": YUEJIANG_NAMES[branch], "term": name, "term_time": when.strftime("%Y-%m-%d %H:%M")}


def _shehai_depth(top: str, bottom: str) -> int:
    """涉害以所临地盘前行归本家，途经地盘支及其寄宫干克上神者逐重计数。"""
    target = _el(top)
    depth = 0
    pos = (_b(bottom) + 1) % 12
    while pos != _b(top):
        if ELEMENT_CTRL[BRANCH_ELEMENTS[pos]] == target:
            depth += 1
        for gan in JI_GAN.get(BRANCHES[pos], ""):
            if ELEMENT_CTRL[STEM_ELEMENTS[STEMS.index(gan)]] == target:
                depth += 1
        pos = (pos + 1) % 12
    return depth


def _kind(cands: list[dict[str, Any]]) -> str:
    return "重审" if cands[0]["rel"] == "下贼上" else "元首"


def _resolve_many(cands: list[dict[str, Any]], gang: bool) -> tuple[str, str, str]:
    """多克取一，先比用，再涉害，返回初传、课体名与取课说明。"""
    bi = [k for k in cands if (_b(k["top"]) % 2 == 0) == gang]
    if len(bi) == 1:
        chosen = bi[0]
        return chosen["top"], "知一", f"课中下贼上或上克下不止一课，取与日干阴阳相比者{chosen['top']}发用，为知一课。"
    pool = bi if bi else cands
    depths = [_shehai_depth(k["top"], k["bottom"]) for k in pool]
    deepest = max(depths)
    tie = [k for k, d in zip(pool, depths) if d == deepest]
    if len(tie) > 1:
        for rank in (MENG, ZHONG, JI_SHEN):
            ranked = [k for k in tie if k["bottom"] in rank]
            if ranked:
                tie = ranked
                break
    if len(tie) > 1:
        # 复等：阳日取干上神，阴日取支上神，俱不在则取先见者
        prefer = 0 if gang else 2
        pref = [k for k in tie if k["idx"] == prefer]
        chosen = pref[0] if pref else min(tie, key=lambda k: k["idx"])
        return chosen["top"], "涉害缀瑕", f"诸克俱比或俱不比，以涉害论，受克深浅复又相等，{'刚日取干上神' if gang else '柔日取支上神'}{chosen['top']}发用，为缀瑕课。"
    chosen = tie[0]
    if chosen["bottom"] in MENG:
        return chosen["top"], "涉害见机", f"诸克俱比或俱不比，以涉害论，取所临四孟位者{chosen['top']}发用，为见机课。"
    return chosen["top"], "涉害察微", f"诸克俱比或俱不比，以涉害论，取所临仲季位者{chosen['top']}发用，为察微课。"


def _fuyin_mid_end(chu: str, day_branch: str, jg: str) -> tuple[str, str]:
    """伏吟中末取刑，自刑或复刑则取冲或颠倒日辰。"""
    if XING[chu] == chu:
        zhong = day_branch if chu == jg else jg
    else:
        zhong = XING[chu]
    mo = XING[zhong] if XING[zhong] not in (zhong, chu) else _chong(zhong)
    return zhong, mo


def _pick_chuan(ke: list[dict[str, Any]], day_stem: str, day_branch: str, top: Any, under: Any, shift: int) -> dict[str, Any]:
    """九宗门取三传：贼克、比用、涉害、遥克、昴星、别责、八专、伏吟、返吟。"""
    gang = day_stem in "甲丙戊庚壬"
    jg = JI_GONG[day_stem]
    day_el = STEM_ELEMENTS[STEMS.index(day_stem)]
    top1 = ke[0]["top"]
    zhi_shang = ke[2]["top"]
    distinct = len({k["top"] for k in ke})

    xia: list[dict[str, Any]] = []
    shang_ke: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for k in ke:
        if k["rel"] not in ("下贼上", "上克下"):
            continue
        key = (k["top"], k["rel"])
        if key in seen:
            continue
        seen.add(key)
        (xia if k["rel"] == "下贼上" else shang_ke).append(k)

    def via_ke() -> tuple[str, str, str]:
        cands = xia or shang_ke
        if len(cands) == 1:
            k = cands[0]
            kind = _kind(cands)
            return k["top"], kind, f"四课中唯第{k['idx'] + 1}课{k['rel']}，取{k['top']}发用，为{kind}课。"
        return _resolve_many(cands, gang)

    if shift == 0:
        if xia or shang_ke:
            chu, keti, rule = via_ke()
            rule = "天地盘相同，为伏吟课，有克还为用。" + rule
        else:
            chu = top1 if gang else zhi_shang
            keti = "自任" if gang else "自信"
            rule = f"天地盘相同，为伏吟课，无克则刚干柔取辰，{'刚日取干上神' if gang else '柔日取支上神'}{chu}发用。"
        zhong, mo = _fuyin_mid_end(chu, day_branch, jg)
        return {"chuan": [chu, zhong, mo], "keti": keti, "rule": rule, "gang": gang}

    if shift == 6:
        if xia or shang_ke:
            chu, keti, rule = via_ke()
            return {"chuan": [chu, top(chu), top(top(chu))], "keti": "无依", "rule": "天地相冲，为返吟课，有克取克。" + rule, "gang": gang}
        chu = top("巳") if day_branch == "丑" else top("亥")
        side = "丑日以巳上神" if day_branch == "丑" else "未日以亥上神"
        rule = f"天地相冲，为返吟课，无克则取井栏射，{side}{chu}发用，中传取支上神，末传取干上神。"
        return {"chuan": [chu, zhi_shang, top1], "keti": "井栏射", "rule": rule, "gang": gang}

    if xia or shang_ke:
        chu, keti, rule = via_ke()
        return {"chuan": [chu, top(chu), top(top(chu))], "keti": keti, "rule": rule, "gang": gang}

    if distinct == 2:
        if gang:
            chu = BRANCHES[(_b(top1) + 2) % 12]
            rule = f"干支同位只有二课，八专论克不论遥，无克则刚日从干上阳神{top1}顺数三神，取{chu}发用。"
        else:
            chu = BRANCHES[(_b(ke[3]["top"]) - 2) % 12]
            rule = f"干支同位只有二课，八专论克不论遥，无克则柔日从支上阴神{ke[3]['top']}逆数三神，取{chu}发用。"
        return {"chuan": [chu, top1, top1], "keti": "八专", "rule": rule, "gang": gang}

    tops: list[str] = []
    for k in ke:
        if k["top"] not in tops:
            tops.append(k["top"])
    ke_ri = [t for t in tops if ELEMENT_CTRL[_el(t)] == day_el]
    ri_ke = [t for t in tops if ELEMENT_CTRL[day_el] == _el(t)]
    if ke_ri or ri_ke:
        pool, keti = (ke_ri, "蒿矢") if ke_ri else (ri_ke, "弹射")
        if len(pool) > 1:
            bi = [t for t in pool if (_b(t) % 2 == 0) == gang]
            if bi:
                pool = bi
        chu = pool[0]
        way = "四课上神遥克日干" if ke_ri else "日干遥克四课上神"
        return {"chuan": [chu, top(chu), top(top(chu))], "keti": keti, "rule": f"四课无克，以{way}取{chu}发用，为{keti}课。", "gang": gang}

    if distinct == 3:
        if gang:
            he_gan = GAN_HE[day_stem]
            chu = top(JI_GONG[he_gan])
            rule = f"三课不备，无克亦无遥克，刚日取干合{he_gan}寄宫{JI_GONG[he_gan]}上神{chu}发用，为别责课。"
        else:
            chu = BRANCHES[(_b(day_branch) + 4) % 12]
            rule = f"三课不备，无克亦无遥克，柔日取支三合前一辰{chu}发用，为别责课。"
        return {"chuan": [chu, top1, top1], "keti": "别责", "rule": rule, "gang": gang}

    if gang:
        chu = top("酉")
        rule = f"四课无克亦无遥克，刚日昴星仰视，取酉上神{chu}发用，中传取支上神，末传取干上神，为虎视格。"
        return {"chuan": [chu, zhi_shang, top1], "keti": "虎视", "rule": rule, "gang": gang}
    chu = under("酉")
    rule = f"四课无克亦无遥克，柔日昴星俯视，取酉下神{chu}发用，中传取干上神，末传取支上神，为冬蛇掩目格。"
    return {"chuan": [chu, top1, zhi_shang], "keti": "冬蛇掩目", "rule": rule, "gang": gang}


def _extra_keti(chuan: list[str], ke: list[dict[str, Any]], jiang: dict[str, str], day_stem: str, day_branch: str, day_el: str,
                states: dict[str, str], xun: dict[str, Any], hour_el: str, dun: dict[str, str], gui_ground: str, chu_ground: str) -> list[dict[str, Any]]:
    """课经集诸格：三光、六仪、全局、间传、连珠、三交、无禄、绝嗣、九丑、斩关、龙战、游子、闭口、励德、天网、鬼墓。"""
    found: list[dict[str, Any]] = []
    chu, zhong, mo = chuan
    tops = {k["top"] for k in ke}
    relations = {k["rel"] for k in ke}

    def add(name: str, score: int, text: str) -> None:
        found.append({"name": name, "score": score, "text": text})

    if chu in (ke[0]["top"], ke[2]["top"]) and states.get(chu) in ("旺", "相") and jiang.get(zhong) in AUSPICIOUS and jiang.get(mo) in AUSPICIOUS:
        add("三光", 12, "日辰发用，用神旺相，中末传乘吉将，主加官进爵，庆贺之荣。")
    if chu == xun["head_branch"]:
        add("六仪", 6, "六甲旬首发用，仪象堂堂，凡事正大，可获贵人扶助。")
    ju = SANHE_JU.get(frozenset(chuan))
    if ju:
        ju_el = ju[0]
        effect = 4 if ju_el == day_el or ELEMENT_GEN[ju_el] == day_el else -4
        add("全局", effect, f"三传{ju}，事有关联而气聚，吉凶皆因之加重。")
    steps = {(_b(chuan[i + 1]) - _b(chuan[i])) % 12 for i in range(2)}
    if steps == {2} or steps == {10}:
        add("间传", 2, "三传隔位而进或隔位而退，事多间隔层次，有进有退。")
    elif steps == {1} or steps == {11}:
        add("连珠", 4, "三传相连如贯珠，进退顺递，事情连贯绵长，接续不绝。")
    if day_branch in ZHONG and tops <= ZHONG and set(chuan) <= ZHONG:
        add("三交", -12, "四仲日占，四课上神与三传皆仲，三交主阴私不明，事多纠葛。")
    if len(tops) == 4 and relations == {"上克下"}:
        add("无禄", -15, "四课皆上克下，上克无禄，尊长无靠，事多乖离。")
    if len(tops) == 4 and relations == {"下贼上"}:
        add("绝嗣", -15, "四课皆下贼上，下克绝嗣，尊卑失序，小人无礼肆纵横。")
    if day_branch in ZHONG and day_stem in "乙戊己辛壬":
        add("九丑", -8, "九丑日占，乙戊己辛壬配子午卯酉，事多不睦，男女乖违。")
    if chu in ("辰", "戌") and chu_ground in (JI_GONG[day_stem], day_branch):
        add("斩关", 3, "魁罡加临日辰发用，如斩关而出，利于行动远行，不利安居。")
    if chu in ("卯", "酉") and day_branch in ("卯", "酉"):
        add("龙战", -6, "卯酉日发用卯酉，龙战于野，门庭不宁，事多乖离。")
    if chu in JI_SHEN and dun.get(chu) == "丁":
        add("游子", -2, "季神发用又乘丁，游子主远行游动，心志不定。")
    if chu == xun["tail_branch"] and chu_ground == xun["head_branch"]:
        add("闭口", -2, "旬尾加旬首发用，闭口不言，事多隐秘难明。")
    if gui_ground in ("卯", "酉"):
        add("励德", 0, "天乙立于卯酉，励德修业，宜进德修业而不宜躁进。")
    if ELEMENT_CTRL[hour_el] == day_el and ELEMENT_CTRL[_el(chu)] == day_el:
        add("天网", -10, "占时与用神俱克日干，如天网四张，行事受阻，宜静待时机。")
    chu_el = _el(chu)
    if (ELEMENT_CTRL[chu_el] == day_el and chu == SHIGAN_MU[day_stem]) or \
       (ELEMENT_CTRL[chu_el] == _el(day_branch) and chu == MU[_el(day_branch)]):
        add("鬼墓", -8, "发用为日鬼又入墓，或为支鬼又入墓，事多昏晦不明，宜防暗昧之事。")
    return found


def _build_fortune(day_el: str, states: dict[str, str], kong: list[str], keti: str, extra: list[dict[str, Any]], chuan: list[str], jiang: dict[str, str]) -> tuple[str, int, str]:
    base = "涉害" if keti.startswith("涉害") else keti
    score = KETI_BASE.get(base, 0)
    weights = (3, 2, 1)
    for idx, branch in enumerate(chuan):
        w = weights[idx]
        el = _el(branch)
        if ELEMENT_CTRL[el] == day_el:
            score -= 6 * w
        elif ELEMENT_GEN[el] == day_el:
            score += 5 * w
        elif ELEMENT_CTRL[day_el] == el:
            score += 2 * w
        elif ELEMENT_GEN[day_el] == el:
            score -= 2 * w
        else:
            score += w
        auspicious = jiang.get(branch) in AUSPICIOUS
        strong = states.get(branch) in ("旺", "相")
        score += (3 if auspicious else -3) * w if strong else (1 if auspicious else -1) * w
        if branch in kong:
            score -= (5 if idx == 0 else 3) * w
        score += 2 * w if strong else -2 * w if states.get(branch) in ("死", "囚") else 0
    for item in extra:
        score += item["score"]
    score = max(-100, min(100, int(score)))
    if score >= 40:
        return "大吉", score, "三传多生合日干，吉将拱卫，事多顺遂，可积极筹划而进。"
    if score >= 20:
        return "吉", score, "课体得宜，三传与日干相生相比，事有可为，宜把握时机。"
    if score >= 5:
        return "小吉", score, "吉多于凶，事虽可行，仍有细微阻滞，宜稳步推进。"
    if score > -5:
        return "平", score, "吉凶参半，事在两可之间，宜审时度势，谋定后动。"
    if score > -20:
        return "小凶", score, "阻滞偏显，事多反覆，宜守正待时，避免贸然行动。"
    return "凶", score, "克泄交加，凶将当值，事宜暂缓，静观其变为上。"


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    dt = _parse_datetime(payload.get("datetime"))
    fp = cal.get_four_pillars(dt)
    day_stem = STEMS[fp["day"]["stem"]]
    day_branch = BRANCHES[fp["day"]["branch"]]
    hour_branch = BRANCHES[fp["hour"]["branch"]]
    day_el = STEM_ELEMENTS[fp["day"]["stem"]]
    yuejiang = _yuejiang(dt)
    shift = (_b(yuejiang["branch"]) - _b(hour_branch)) % 12

    def top(pos_name: str) -> str:
        return BRANCHES[(_b(pos_name) + shift) % 12]

    def under(branch: str) -> str:
        return BRANCHES[(_b(branch) - shift) % 12]

    jg = JI_GONG[day_stem]
    t1 = top(jg)
    t2 = top(t1)
    t3 = top(day_branch)
    t4 = top(t3)
    ke = [
        {"idx": 0, "top": t1, "bottom": jg, "bottom_el": day_el, "rel": _rel_name(_el(t1), day_el), "stem": True},
        {"idx": 1, "top": t2, "bottom": t1, "bottom_el": _el(t1), "rel": _rel_name(_el(t2), _el(t1)), "stem": False},
        {"idx": 2, "top": t3, "bottom": day_branch, "bottom_el": _el(day_branch), "rel": _rel_name(_el(t3), _el(day_branch)), "stem": False},
        {"idx": 3, "top": t4, "bottom": t3, "bottom_el": _el(t3), "rel": _rel_name(_el(t4), _el(t3)), "stem": False},
    ]

    picked = _pick_chuan(ke, day_stem, day_branch, top, under, shift)
    chuan = picked["chuan"]
    keti = picked["keti"]
    keti_base = "涉害" if keti.startswith("涉害") else keti

    daynight = "昼" if 3 <= _b(hour_branch) <= 8 else "夜"
    gui_day, gui_night = GUIREN[day_stem]
    gui = gui_day if daynight == "昼" else gui_night
    gui_ground = under(gui)
    shun = _b(gui_ground) in (11, 0, 1, 2, 3, 4)
    direction = 1 if shun else -1
    jiang = {branch: GENERALS[((_b(branch) - _b(gui)) * direction) % 12] for branch in BRANCHES}

    day_idx = next(i for i in range(60) if i % 10 == fp["day"]["stem"] and i % 12 == fp["day"]["branch"])
    head_idx = day_idx - day_idx % 10
    xun = {
        "head": STEMS[head_idx % 10] + BRANCHES[head_idx % 12],
        "head_branch": BRANCHES[head_idx % 12],
        "tail_branch": BRANCHES[(head_idx + 9) % 12],
        "kong": [BRANCHES[(head_idx + 10) % 12], BRANCHES[(head_idx + 11) % 12]],
    }
    dun = {BRANCHES[(head_idx + k) % 12]: STEMS[(head_idx + k) % 10] for k in range(10)}
    season = SEASON_BY_MONTH[fp["month"]["branch"]]
    states = {branch: WANGXIANG[season][_el(branch)] for branch in BRANCHES}
    extra = _extra_keti(chuan, ke, jiang, day_stem, day_branch, day_el, states, xun, _el(hour_branch), dun, gui_ground, under(chuan[0]))
    fortune, score, verdict = _build_fortune(day_el, states, xun["kong"], keti, extra, chuan, jiang)

    chuan_out = []
    for idx, branch in enumerate(chuan):
        chuan_out.append({
            "label": ("初传", "中传", "末传")[idx],
            "branch": branch,
            "name": YUEJIANG_NAMES[branch],
            "jiang": jiang[branch],
            "dun": dun.get(branch, ""),
            "kong": branch in xun["kong"],
            "xing": XING[branch],
            "he": LIUHE[branch],
            "chong": _chong(branch),
            "state": states[branch],
            "qin": _qin(day_el, _el(branch)),
        })
    ke_out = []
    for k in ke:
        ke_out.append({
            "idx": k["idx"] + 1,
            "top": k["top"],
            "top_name": YUEJIANG_NAMES[k["top"]],
            "top_el": _el(k["top"]),
            "jiang": jiang[k["top"]],
            "bottom": k["bottom"],
            "bottom_el": k["bottom_el"],
            "rel": k["rel"],
            "stem": k["stem"],
        })
    tianpan = {ground: top(ground) for ground in BRANCHES}

    ke_text = "，".join(f"第{k['idx']}课{k['top']}加{'日干' if k['stem'] else k['bottom']}" for k in ke_out)
    ke_text += "。" + "，".join(f"第{k['idx']}课{k['rel']}" for k in ke_out) + "。"
    chuan_text = "，".join(f"{c['label']}{c['branch']}乘{c['jiang']}" for c in chuan_out)
    qin_text = "，".join(f"{c['label']}{c['branch']}为{c['qin']}" for c in chuan_out)
    kong_text = "、".join(c["branch"] for c in chuan_out if c["kong"])
    state_text = "，".join(f"{c['label']}{c['branch']}{c['state']}" for c in chuan_out)
    extra_text = "".join(f"{x['name']}格：{x['text']}" for x in extra)
    time_text = dt.strftime("%Y年%m月%d日 %H:%M")
    hour_gz = fp["hour"]["gz"] if isinstance(fp["hour"], dict) and "gz" in fp["hour"] else ""
    day_gz = day_stem + day_branch
    summary = f"{day_gz}日{hour_branch}时，{yuejiang['name']}将加时，{keti}课，三传{chuan[0]}{chuan[1]}{chuan[2]}，{fortune}。"
    sections = [
        {"title": "起课要素", "content": f"起课时间{time_text}，日干支{day_gz}，时辰{hour_gz}，{daynight}占用{'昼' if daynight == '昼' else '夜'}贵{gui}，贵人在{gui_ground}，{'顺' if shun else '逆'}布十二天将。月将{yuejiang['name']}自{yuejiang['term']}后用事，加于{hour_branch}时之上，天地盘由此而定。日干{day_stem}寄宫{jg}，日支{day_branch}，旬首{xun['head']}，空亡{xun['kong'][0]}{xun['kong'][1]}。"},
        {"title": "四课", "content": f"{ke_text}四课之上神与日干或下神相较，下贼上为重审，上克下为元首，无克则依次取遥克、昴星、别责、八专诸法。"},
        {"title": "三传取法", "content": f"{picked['rule']}三传为{chuan_text}。"},
        {"title": "课体释义", "content": KETI_TEXT[keti_base] + extra_text},
        {"title": "综合断语", "content": f"{verdict}{qin_text}。{state_text}。" + (f"三传中{kong_text}落空亡，虚而不实，所谋难成。" if kong_text else "三传不落空亡，事有实际。")},
    ]
    return {
        "technique": "daliuren",
        "question": str(payload.get("question") or "").strip()[:200],
        "time": {"text": time_text, "datetime": dt.isoformat(timespec="minutes"), "hour": hour_branch, "hour_gz": hour_gz,
                 "day_gz": day_gz, "month_gz": fp["month"]["gz"] if "gz" in fp["month"] else "", "year_gz": fp["year"]["gz"] if "gz" in fp["year"] else ""},
        "yuejiang": yuejiang,
        "daynight": daynight,
        "guiren": {"day": gui_day, "night": gui_night, "used": gui, "ground": gui_ground, "direction": "顺布" if shun else "逆布"},
        "tianpan": tianpan,
        "jiang": jiang,
        "ke": ke_out,
        "chuan": chuan_out,
        "keti": {"name": keti, "base": keti_base, "rule": picked["rule"], "text": KETI_TEXT[keti_base]},
        "extra_keti": extra,
        "xun": xun,
        "states": states,
        "fortune": fortune,
        "fortune_score": score,
        "summary": summary,
        "sections": sections,
    }
