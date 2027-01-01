from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from . import calendar as cal

TRIGRAMS = {
    1: {"name": "乾", "symbol": "☰", "nature": "天", "element": "金", "bits": "111", "image": "刚健中正，自强不息"},
    2: {"name": "兑", "symbol": "☱", "nature": "泽", "element": "金", "bits": "110", "image": "和悦通达，口舌生财"},
    3: {"name": "离", "symbol": "☲", "nature": "火", "element": "火", "bits": "101", "image": "光明附丽，文明外显"},
    4: {"name": "震", "symbol": "☳", "nature": "雷", "element": "木", "bits": "100", "image": "奋发震动，先惊后定"},
    5: {"name": "巽", "symbol": "☴", "nature": "风", "element": "木", "bits": "011", "image": "顺入渐行，柔中带韧"},
    6: {"name": "坎", "symbol": "☵", "nature": "水", "element": "水", "bits": "010", "image": "险中求通，智虑深沉"},
    7: {"name": "艮", "symbol": "☶", "nature": "山", "element": "土", "bits": "001", "image": "止静稳重，厚积待时"},
    8: {"name": "坤", "symbol": "☷", "nature": "地", "element": "土", "bits": "000", "image": "柔顺承载，厚德包容"},
}
BITS_TO_TRIGRAM = {v["bits"]: k for k, v in TRIGRAMS.items()}

HEXAGRAM_NAMES = {
    1: {1: "乾为天", 2: "天泽履", 3: "天火同人", 4: "天雷无妄", 5: "天风姤", 6: "天水讼", 7: "天山遁", 8: "天地否"},
    2: {1: "泽天夬", 2: "兑为泽", 3: "泽火革", 4: "泽雷随", 5: "泽风大过", 6: "泽水困", 7: "泽山咸", 8: "泽地萃"},
    3: {1: "火天大有", 2: "火泽睽", 3: "离为火", 4: "火雷噬嗑", 5: "火风鼎", 6: "火水未济", 7: "火山旅", 8: "火地晋"},
    4: {1: "雷天大壮", 2: "雷泽归妹", 3: "雷火丰", 4: "震为雷", 5: "雷风恒", 6: "雷水解", 7: "雷山小过", 8: "雷地豫"},
    5: {1: "风天小畜", 2: "风泽中孚", 3: "风火家人", 4: "风雷益", 5: "巽为风", 6: "风水涣", 7: "风山渐", 8: "风地观"},
    6: {1: "水天需", 2: "水泽节", 3: "水火既济", 4: "水雷屯", 5: "水风井", 6: "坎为水", 7: "水山蹇", 8: "水地比"},
    7: {1: "山天大畜", 2: "山泽损", 3: "山火贲", 4: "山雷颐", 5: "山风蛊", 6: "山水蒙", 7: "艮为山", 8: "山地剥"},
    8: {1: "地天泰", 2: "地泽临", 3: "地火明夷", 4: "地雷复", 5: "地风升", 6: "地水师", 7: "地山谦", 8: "坤为地"},
}

HEXAGRAM_TEXT = {
    "乾为天": ("元亨利贞。", "刚健进取，龙德在田。"),
    "坤为地": ("元亨，利牝马之贞。君子有攸往，先迷后得主。利西南得朋，东北丧朋。安贞吉。", "柔顺承载，厚德载物。"),
    "水雷屯": ("元亨利贞。勿用有攸往，利建侯。", "初生艰难，蓄势待发。"),
    "山水蒙": ("亨。匪我求童蒙，童蒙求我。初筮告，再三渎，渎则不告。利贞。", "蒙昧待启，求教明师。"),
    "水天需": ("有孚，光亨，贞吉。利涉大川。", "待时而动，守信自安。"),
    "天水讼": ("有孚，窒惕，中吉，终凶。利见大人，不利涉大川。", "争端宜和，慎终如始。"),
    "地水师": ("贞，丈人吉，无咎。", "统众有法，以正出师。"),
    "水地比": ("吉。原筮，元永贞，无咎。不宁方来，后夫凶。", "亲比相辅，择善而从。"),
    "风天小畜": ("亨。密云不雨，自我西郊。", "小有积蓄，蓄而未发。"),
    "天泽履": ("履虎尾，不咥人，亨。", "履险如夷，守礼而行。"),
    "地天泰": ("小往大来，吉亨。", "天地交泰，上下和顺。"),
    "天地否": ("否之匪人，不利君子贞，大往小来。", "闭塞不通，守正待变。"),
    "天火同人": ("同人于野，亨。利涉大川，利君子贞。", "同心协力，志同道合。"),
    "火天大有": ("元亨。", "丰盛富有，守成以德。"),
    "地山谦": ("亨，君子有终。", "谦以自牧，卑而不可逾。"),
    "雷地豫": ("利建侯行师。", "和乐顺动，预则立事。"),
    "泽雷随": ("元亨利贞，无咎。", "随时顺变，择善而随。"),
    "山风蛊": ("元亨，利涉大川。先甲三日，后甲三日。", "积弊待治，革故鼎新。"),
    "地泽临": ("元亨利贞。至于八月有凶。", "临事而惧，亲民以诚。"),
    "风地观": ("盥而不荐，有孚颙若。", "观风察势，静中见机。"),
    "火雷噬嗑": ("亨。利用狱。", "去梗除阻，明断是非。"),
    "山火贲": ("亨。小利有攸往。", "文饰其表，质为本根。"),
    "山地剥": ("不利有攸往。", "剥落衰微，顺时守静。"),
    "地雷复": ("亨。出入无疾，朋来无咎。反复其道，七日来复，利有攸往。", "一阳来复，否极泰来。"),
    "天雷无妄": ("元亨利贞。其匪正有眚，不利有攸往。", "守正不妄，顺其自然。"),
    "山天大畜": ("利贞。不家食吉，利涉大川。", "大有蓄积，厚积薄发。"),
    "山雷颐": ("贞吉。观颐，自求口实。", "颐养正道，慎言节食。"),
    "泽风大过": ("栋桡，利有攸往，亨。", "负重过甚，非常之举。"),
    "坎为水": ("习坎，有孚，维心亨，行有尚。", "重险之中，守信乃通。"),
    "离为火": ("利贞，亨。畜牝牛吉。", "光明附丽，柔顺中正。"),
    "泽山咸": ("亨，利贞，取女吉。", "感应相通，情意相投。"),
    "雷风恒": ("亨，无咎，利贞，利有攸往。", "恒久不已，守常达变。"),
    "天山遁": ("亨，小利贞。", "退避保全，以退为进。"),
    "雷天大壮": ("利贞。", "阳刚壮盛，守正勿躁。"),
    "火地晋": ("康侯用锡马蕃庶，昼日三接。", "晋升日进，光明上行。"),
    "地火明夷": ("利艰贞。", "明入地中，韬光养晦。"),
    "风火家人": ("利女贞。", "齐家有道，内外有序。"),
    "火泽睽": ("小事吉。", "乖离求同，小事可成。"),
    "水山蹇": ("利西南，不利东北。利见大人，贞吉。", "前路险阻，反身修德。"),
    "雷水解": ("利西南。无所往，其来复吉。有攸往，夙吉。", "险难消散，宜早行动。"),
    "山泽损": ("有孚，元吉，无咎，可贞，利有攸往。曷之用？二簋可用享。", "损下益上，舍得以求。"),
    "风雷益": ("利有攸往，利涉大川。", "损上益下，乘势而进。"),
    "泽天夬": ("扬于王庭，孚号有厉，告自邑。不利即戎，利有攸往。", "决断去疑，刚而有度。"),
    "天风姤": ("女壮，勿用取女。", "不期而遇，慎防阴柔。"),
    "泽地萃": ("亨。王假有庙，利见大人，亨，利贞。用大牲吉，利有攸往。", "荟萃聚合，众志成城。"),
    "地风升": ("元亨，用见大人，勿恤，南征吉。", "积小成高，顺势上升。"),
    "泽水困": ("亨，贞，大人吉，无咎。有言不信。", "困顿之中，守正自持。"),
    "水风井": ("改邑不改井，无丧无得，往来井井。汔至亦未繘井，羸其瓶，凶。", "井养不穷，修德济人。"),
    "泽火革": ("己日乃孚，元亨利贞，悔亡。", "变革更新，顺天应人。"),
    "火风鼎": ("元吉，亨。", "鼎新去故，稳重成器。"),
    "震为雷": ("亨。震来虩虩，笑言哑哑。震惊百里，不丧匕鬯。", "震动警醒，处变不惊。"),
    "艮为山": ("艮其背，不获其身，行其庭，不见其人，无咎。", "止其所止，静定安分。"),
    "风山渐": ("女归吉，利贞。", "循序渐进，稳步图成。"),
    "雷泽归妹": ("征凶，无攸利。", "急于求合，宜守其正。"),
    "雷火丰": ("亨，王假之，勿忧，宜日中。", "丰盛盈满，日中则昃。"),
    "火山旅": ("小亨，旅贞吉。", "羁旅在外，谨慎安分。"),
    "巽为风": ("小亨，利有攸往，利见大人。", "随风入物，谦逊申命。"),
    "兑为泽": ("亨，利贞。", "和悦相处，言语得宜。"),
    "风水涣": ("亨。王假有庙，利涉大川，利贞。", "涣散复聚，疏导化险。"),
    "水泽节": ("亨。苦节不可贞。", "节制有度，适可而止。"),
    "风泽中孚": ("豚鱼吉，利涉大川，利贞。", "诚信中孚，感通万物。"),
    "雷山小过": ("亨，利贞。可小事，不可大事。飞鸟遗之音，不宜上，宜下，大吉。", "小事可为，谨守谦下。"),
    "水火既济": ("亨，小利贞。初吉终乱。", "事已成济，居安思危。"),
    "火水未济": ("亨。小狐汔济，濡其尾，无攸利。", "未竟其功，慎终如始。"),
}


def _judge_level(text: str) -> tuple[str, int]:
    score = 0
    rest = text
    # 先识别否定词并移除，避免 不利、无攸利 中的 利 被重复算作吉；悔亡、无悔不作凶悔论
    rest = rest.replace("悔亡", "").replace("无悔", "")
    for kw, val in (("无攸利", -2), ("不利", -2), ("征凶", -2), ("终凶", -2), ("凶", -2), ("厉", -1), ("悔", -1), ("吝", -1)):
        if kw in rest:
            score += val
            rest = rest.replace(kw, "")
    for kw, val in (("元亨", 2), ("大吉", 2), ("吉", 1), ("亨", 1), ("无咎", 1), ("利", 1)):
        if kw in rest:
            score += val
            rest = rest.replace(kw, "")
    if score >= 4:
        level = "大吉"
    elif score >= 2:
        level = "吉"
    elif score >= 0:
        level = "平"
    elif score >= -1:
        level = "小慎"
    else:
        level = "凶"
    return level, score


def _bits_to_hexagram(bits: str) -> dict[str, Any]:
    lower_bits = bits[:3]
    upper_bits = bits[3:]
    lower = BITS_TO_TRIGRAM[lower_bits]
    upper = BITS_TO_TRIGRAM[upper_bits]
    name = HEXAGRAM_NAMES[upper][lower]
    gua_ci, meaning = HEXAGRAM_TEXT.get(name, ("", ""))
    level, text_score = _judge_level(gua_ci)
    return {
        "name": name,
        "bits": bits,
        "upper": {"index": upper, **TRIGRAMS[upper]},
        "lower": {"index": lower, **TRIGRAMS[lower]},
        "gua_ci": gua_ci,
        "meaning": meaning,
        "level": level,
        "text_score": text_score,
    }


def _lines_of(bits: str, moving: int | None = None) -> list[dict[str, Any]]:
    """自上而下返回六爻，便于前端渲染。"""
    lines = []
    for pos in range(6, 0, -1):
        bit = bits[pos - 1]
        lines.append({
            "position": pos,
            "yang": bit == "1",
            "moving": moving == pos,
        })
    return lines


def _relation(ti_el: str, yong_el: str) -> tuple[str, str, int]:
    """返回体用关系名称，断语与吉凶分值。"""
    if ti_el == yong_el:
        return "体用比和", "体用同气，彼此相助，事情多能顺遂。", 2
    gen = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    ctrl = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    if gen[yong_el] == ti_el:
        return "用生体", "用卦生体卦，外力来助，机缘较佳。", 3
    if gen[ti_el] == yong_el:
        return "体生用", "体卦生用卦，主耗泄精力，需防付出过多。", -1
    if ctrl[ti_el] == yong_el:
        return "体克用", "体卦克用卦，主我可掌控，事在人为，需付心力。", 2
    return "用克体", "用卦克体卦，阻力较显，宜守不宜冒进。", -2


def _compute_hexagrams(n1: int, n2: int, moving_sum: int, question: str = "", month_el: str = "") -> dict[str, Any]:
    upper_idx = n1 % 8 or 8
    lower_idx = n2 % 8 or 8
    moving = moving_sum % 6 or 6
    bits = TRIGRAMS[lower_idx]["bits"] + TRIGRAMS[upper_idx]["bits"]
    ben = _bits_to_hexagram(bits)
    hu_bits = bits[1:4] + bits[2:5]
    hu = _bits_to_hexagram(hu_bits)
    flipped = list(bits)
    flipped[moving - 1] = "0" if flipped[moving - 1] == "1" else "1"
    bian = _bits_to_hexagram("".join(flipped))

    moving_in_lower = moving <= 3
    if moving_in_lower:
        ti = ben["upper"]
        yong = ben["lower"]
        ti_pos = "上卦"
        yong_pos = "下卦"
    else:
        ti = ben["lower"]
        yong = ben["upper"]
        ti_pos = "下卦"
        yong_pos = "上卦"

    rel_name, rel_text, rel_score = _relation(ti["element"], yong["element"])
    # 两互分看，居用侧为过程主象。并列呈现，避免一卦计作两份权重。
    mutual = []
    for side in ("lower", "upper"):
        part = hu[side]
        label, _, points = _relation(ti["element"], part["element"])
        mutual.append({"trigram":part["name"],"relation":label,"score":points})
    hu_score = sum(x["score"] for x in mutual) / 2
    hu_rel = mutual[0 if moving_in_lower else 1]["relation"]
    hu_text = "、".join(f"{pos}互{x['trigram']}{x['relation']}" for pos,x in zip("下上",mutual)) + "。"
    # 变卦看结果，取变卦中动爻所在之卦
    bian_side = bian["lower"] if moving_in_lower else bian["upper"]
    bian_rel, bian_text, bian_score = _relation(ti["element"], bian_side["element"])

    seasonal = 0
    season_text = ""
    if month_el:
        month_rel = _relation(ti["element"], month_el)[0]
        seasonal = {"体用比和":1, "用生体":1, "用克体":-1}.get(month_rel,0)
        season_text = f"月令属{month_el}，体得时" if seasonal>0 else f"月令属{month_el}，体受制" if seasonal<0 else f"月令属{month_el}"
    total = round(rel_score + hu_score + bian_score + seasonal)
    judgment = "用、互、变分看。"
    process = [rel_name] + [x["relation"] for x in mutual]
    # 剥象只在所问对象有相应阴阳取象时作不利断。
    heavy_yin = bits.count("1") == 1 and bits[-1] == "1" and hu_bits == "000000"
    if heavy_yin and any(w in question for w in ("寺", "僧院", "阳居", "純陽", "纯阳")):
        total = -3
        judgment = "所问为纯阳之居，本卦群阴剥阳、两互纯阴，体用虽比和，仍有失衡。"
    elif rel_name == "用克体" and bian_rel == "用生体":
        total = min(total, 1)
        judgment = "先受克，变卦转而生体，有伤有救。"
    elif process.count("用克体") >= 2 and "用生体" not in process + [bian_rel]:
        total = min(total,-5)
        judgment = "过程重克，无生体之援。"
    elif heavy_yin:
        total = min(total,1)
        judgment = "两互纯阴，剥象偏重，须合所占对象辨其得失。"
    if season_text:
        judgment += season_text + "。"
    if total >= 5:
        fortune = "大吉"
    elif total >= 2:
        fortune = "吉"
    elif total >= -1:
        fortune = "平"
    elif total >= -4:
        fortune = "偏凶"
    else:
        fortune = "凶"

    return {
        "ben": {**ben, "lines": _lines_of(bits, moving)},
        "hu": {**hu, "lines": _lines_of(hu_bits)},
        "bian": {**bian, "lines": _lines_of("".join(flipped), moving)},
        "moving_line": moving,
        "ti": {**ti, "position": ti_pos},
        "yong": {**yong, "position": yong_pos},
        "relations": {
            "ti_yong": {"name": rel_name, "text": rel_text, "score": rel_score},
            "hu": {"name": hu_rel, "sides": mutual, "text": f"互卦{hu['name']}主事情中间过程，{hu_text}", "score": hu_score},
            "bian": {"name": bian_rel, "text": f"变卦{bian['name']}主事情最终趋向，{bian_text}", "score": bian_score},
        },
        "judgment": judgment,
        "fortune": fortune,
        "fortune_score": total,
        "ti_element": ti["element"],
        "yong_element": yong["element"],
    }


def calculate(payload: dict[str, Any]) -> dict[str, Any]:
    question = (payload.get("question") or "未说明所问之事").strip()
    method = payload.get("method") or "numbers"
    if method == "time":
        dt_raw = payload.get("datetime")
        if dt_raw:
            try:
                dt = datetime.strptime(str(dt_raw).replace("T", " ")[:16], "%Y-%m-%d %H:%M")
            except ValueError:
                raise ValueError("起卦时间格式应为 年-月-日 时:分")
        else:
            dt = datetime.now()
        fp = cal.get_four_pillars(dt)
        # 梅花时间起卦用农历年月日时；子初换日，二十三时后按次日农历
        lunar_dt = dt + timedelta(days=1) if dt.hour >= 23 else dt
        ld = cal.lunar_date(lunar_dt)
        year_num = cal.BRANCHES.index(ld["year_gz"][1]) + 1
        month_num = ld["month"]
        day_num = ld["day"]
        hour_num = fp["hour"]["branch"] + 1
        n1 = year_num + month_num + day_num
        n2 = n1 + hour_num
        n3 = n2
        moving_sum = n2
        method_label = "时间数起卦"
        numbers = {"year": year_num, "month": month_num, "day": day_num, "hour": hour_num, "lunar": ld["text"]}
        time_text = f"{dt.strftime('%Y年%m月%d日 %H时%M分')}，{ld['text']}"
    else:
        try:
            nums = payload.get("numbers") or []
            n1 = int(nums[0]) if len(nums) > 0 else int(payload.get("num1", 0))
            n2 = int(nums[1]) if len(nums) > 1 else int(payload.get("num2", 0))
            n3 = int(nums[2]) if len(nums) > 2 else int(payload.get("num3", 0))
        except (TypeError, ValueError):
            raise ValueError("起卦数字应为整数")
        if n1 <= 0 or n2 <= 0:
            raise ValueError("请填写两个或三个正整数用于起卦")
        if n3 <= 0:
            n3 = n1 + n2
            moving_sum = n1 + n2
        else:
            moving_sum = n1 + n2 + n3
        method_label = "数字起卦"
        numbers = {"num1": n1, "num2": n2, "num3": n3}
        time_text = datetime.now().strftime("%Y年%m月%d日 %H时%M分")

    month_el = cal.BRANCH_ELEMENTS[fp["month"]["branch"]] if method == "time" else ""
    core = _compute_hexagrams(n1, n2, moving_sum, question, month_el)
    ben, hu, bian = core["ben"], core["hu"], core["bian"]
    rel = core["relations"]
    moving = core["moving_line"]

    summary = f"本卦{ben['name']} 动爻第{moving}爻 体卦{core['ti']['name']}{core['ti']['element']} 断为{core['fortune']}"

    sections = [
        {
            "title": "起卦与卦象",
            "content": (
                f"所问之事：{question}。以{method_label}得本卦{ben['name']}，"
                f"上卦{ben['upper']['name']}{ben['upper']['nature']}，下卦{ben['lower']['name']}{ben['lower']['nature']}，"
                f"第{moving}爻动，变为{bian['name']}，互卦为{hu['name']}。"
            ),
        },
        {
            "title": "卦辞与卦意",
            "content": f"{ben['name']}卦辞：{ben['gua_ci']} 卦意：{ben['meaning']} 卦象总体评为{ben['level']}。",
            "source": "周易",
        },
        {
            "title": "体用生克",
            "content": (
                f"动爻在{'下卦' if moving <= 3 else '上卦'}，故以{core['ti']['position']}{core['ti']['name']}{core['ti']['element']}为体，"
                f"{core['yong']['position']}{core['yong']['name']}{core['yong']['element']}为用。"
                f"体用关系为{rel['ti_yong']['name']}，{rel['ti_yong']['text']}"
                f"{rel['hu']['text']}{rel['bian']['text']}"
            ),
        },
        {
            "title": "综合断语",
            "content": (
                f"本卦示当下之势，互卦示过程之机，变卦示未来之趋。{core['judgment']}综合体用互变，此事总体评为{core['fortune']}。"
                f"本卦卦意重在{ben['meaning']}"
                f"{'宜顺势推进，把握当下机缘。' if core['fortune'] in ('大吉', '吉') else '宜稳中求进，先明其理再动其身。' if core['fortune'] == '平' else '近期阻力较显，宜守正待时，避免仓促决断。'}"
                "梅花易数重在观象取机，体用互变既明，行事自可择机而动。"
            ),
        },
    ]

    return {
        "technique": "meihua",
        "question": question,
        "method": method,
        "method_label": method_label,
        "numbers": numbers,
        "time_text": time_text,
        "moving_line": moving,
        "ben": ben,
        "hu": hu,
        "bian": bian,
        "ti": core["ti"],
        "yong": core["yong"],
        "judgment": core["judgment"],
        "relations": rel,
        "fortune": core["fortune"],
        "fortune_score": core["fortune_score"],
        "summary": summary,
        "sections": sections,
    }
