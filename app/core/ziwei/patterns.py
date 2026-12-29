"""紫微斗数格局识别：按《紫微斗数全书》《骨髓赋》所载条件，分必须、加分与破格三层。"""
from __future__ import annotations

from typing import Any

SHA_ALL = ("擎羊", "陀罗", "火星", "铃星", "地空", "地劫")
SHA_HARD = ("擎羊", "陀罗", "火星", "铃星")
SHA_KONG = ("地空", "地劫")
BRANCH_NAMES = "子丑寅卯辰巳午未申酉戌亥"
LEVEL_LABELS = {"excellent": "上格", "good": "吉格", "neutral": "平格", "caution": "慎格"}


class _Ctx:
    def __init__(self, chart: dict[str, Any]) -> None:
        self.chart = chart
        self.ming = chart["ming_branch"]
        self.shen = chart["shen_branch"]
        self.palaces: list[dict[str, Any]] = chart["palaces_by_branch"]  # type: ignore[assignment]
        self.bright: dict[str, str] = chart["brightness_map"]

    def pal(self, branch: int) -> dict[str, Any]:
        return self.palaces[branch % 12]

    def names(self, branch: int) -> list[str]:
        return [s["name"] for s in self.pal(branch)["stars"]]

    def has(self, branch: int, name: str) -> bool:
        return name in self.names(branch)

    def branch_of(self, name: str) -> int | None:
        for b in range(12):
            if self.has(b, name):
                return b
        return None

    def sanfang_branches(self, branch: int | None = None) -> list[int]:
        m = self.ming if branch is None else branch
        return [m, (m + 4) % 12, (m + 8) % 12, (m + 6) % 12]

    def in_sanfang(self, branch: int) -> bool:
        return branch in self.sanfang_branches()

    def sanfang_names(self) -> set[str]:
        out: set[str] = set()
        for b in self.sanfang_branches():
            out.update(self.names(b))
        return out

    def sanfang_sha_count(self, names: tuple[str, ...] = SHA_HARD) -> int:
        return sum(1 for b in self.sanfang_branches() for s in self.pal(b)["stars"] if s["name"] in names)

    def major_names(self, branch: int) -> list[str]:
        return [s["name"] for s in self.pal(branch)["major"]]

    def sihua_of(self, star: str) -> str:
        return self.chart["star_to_hua"].get(star, "")

    def is_bright(self, star: str) -> bool:
        return self.bright.get(star, "") in ("庙", "旺")

    def is_dim(self, star: str) -> bool:
        return self.bright.get(star, "") in ("陷", "不")

    def pair_around(self, branch: int) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.pal(branch - 1), self.pal(branch + 1)

    def add(self, out: list[dict[str, Any]], name: str, level: str, desc: str, palaces: list[str],
            required: list[str], source: str, bonus: list[str] | None = None, breaking: list[str] | None = None) -> None:
        out.append({
            "name": name,
            "level": level,
            "level_label": LEVEL_LABELS[level],
            "description": desc,
            "palaces": palaces,
            "conditions": {"required": required, "bonus": bonus or [], "breaking": breaking or []},
            "source": source,
        })


def detect(chart: dict[str, Any]) -> list[dict[str, Any]]:
    c = _Ctx(chart)
    P: list[dict[str, Any]] = []
    ming_pal = c.pal(c.ming)
    sanfang = c.sanfang_names()

    # 君臣庆会
    if c.has(c.ming, "紫微") and {"左辅", "右弼"} <= sanfang:
        bonus, breaking = [], []
        if "文昌" in sanfang or "文曲" in sanfang:
            bonus.append("再会文昌或文曲")
        if "天魁" in sanfang or "天钺" in sanfang:
            bonus.append("魁钺贵人加照")
        if c.sihua_of("紫微") == "权":
            bonus.append("紫微化权")
        if c.sanfang_sha_count(SHA_KONG) >= 2:
            breaking.append("地空地劫双夹会照，紫微忌空劫")
        c.add(P, "君臣庆会", "good" if breaking else "excellent",
              "紫微入命，左辅右弼同会三方四正，帝星得贤臣辅佐，主统御之才与贵人扶持，宜任要职或统筹全局。",
              ["命宫"], ["紫微入命", "左辅右弼同会三方四正"],
              "《紫微斗数全书》君臣庆会格", bonus, breaking)

    # 紫府同宫
    zw, tf = c.branch_of("紫微"), c.branch_of("天府")
    if zw is not None and tf is not None and zw == tf:
        in_ming = zw == c.ming
        bonus, breaking = [], []
        if {"左辅", "右弼"} <= sanfang:
            bonus.append("左辅右弼同会")
        if "文昌" in sanfang or "文曲" in sanfang:
            bonus.append("再会昌曲")
        if any(c.has(zw, s) for s in SHA_KONG):
            breaking.append("紫府宫坐空劫，损其贵气")
        if sum(1 for s in c.pal(zw)["stars"] if s["name"] in SHA_HARD) >= 2:
            breaking.append("紫府宫见双煞同坐")
        c.add(P, "紫府同宫", "excellent" if in_ming and not breaking else "good",
              "紫微天府同入寅申，帝库并临，主稳重尊贵、衣食丰足，有领导与守成之才，得左右辅弼则格局更全。"
              if in_ming else "紫微天府同宫而未坐命，命带贵气依托，吉力较坐命稍减，仍须参看三方四正。",
              [c.pal(zw)["name"]],
              ["紫微天府同入命宫"] if in_ming else ["紫微天府同宫，未坐命，会照减力"],
              "《紫微斗数全书》紫府同宫格", bonus, breaking)

    # 府相朝垣
    tf, tx = c.branch_of("天府"), c.branch_of("天相")
    if tf is not None and tx is not None and tf != tx and c.in_sanfang(tf) and c.in_sanfang(tx):
        bonus, breaking = [], []
        if c.has(c.ming, "禄存") or any(s["sihua"] == "禄" for s in ming_pal["stars"]):
            bonus.append("命宫见禄")
        if "左辅" in sanfang:
            bonus.append("再会左辅")
        if any(s["name"] in SHA_HARD for s in ming_pal["stars"]):
            breaking.append("命宫坐煞星")
        if c.sanfang_sha_count(SHA_HARD) >= 3:
            breaking.append("三方四正煞星过多")
        c.add(P, "府相朝垣", "good" if breaking else "excellent",
              "天府天相分守命宫三方四正，府库与印星相朝，主衣食丰足、处事稳妥，宜管理、行政与稳健经营。",
              [c.pal(tf)["name"], c.pal(tx)["name"]],
              ["天府坐命三方", "天相坐命三方", "两星不同宫"],
              "《紫微斗数全书》府相朝垣格", bonus, breaking)

    # 阳梁昌禄
    if {"太阳", "天梁", "文昌", "禄存"} <= sanfang:
        bonus, breaking = [], []
        if c.is_bright("太阳"):
            bonus.append("太阳庙旺")
        if c.is_bright("天梁"):
            bonus.append("天梁庙旺")
        if any(s["sihua"] == "科" for b in c.sanfang_branches() for s in c.pal(b)["stars"]):
            bonus.append("再会化科")
        if c.is_dim("太阳"):
            breaking.append("太阳落陷，阳梁失辉")
        if c.sanfang_sha_count(SHA_HARD) >= 2:
            breaking.append("三方煞重")
        c.add(P, "阳梁昌禄", "good" if breaking else "excellent",
              "太阳、天梁、文昌、禄存四星齐会命宫三方，古称科举之星，主聪明清贵、考运与文教专业之才。",
              ["命宫三方四正"], ["太阳会命宫三方", "天梁会命宫三方", "文昌会命宫三方", "禄存会命宫三方"],
              "《紫微斗数全书》阳梁昌禄格", bonus, breaking)

    # 火贪、铃贪
    tan = c.branch_of("贪狼")
    if tan is not None and c.in_sanfang(tan):
        for sha_name in ("火星", "铃星"):
            sb = c.branch_of(sha_name)
            if sb is None:
                continue
            if sb not in ((tan + 0) % 12, (tan + 4) % 12, (tan + 8) % 12, (tan + 6) % 12):
                continue
            bonus, breaking = [], []
            if c.is_bright("贪狼"):
                bonus.append("贪狼庙旺")
            if c.sihua_of("贪狼") in ("禄", "权"):
                bonus.append("贪狼化禄或化权")
            if c.has(tan, "擎羊") or c.has(tan, "陀罗"):
                breaking.append("贪狼宫又见羊陀，横发之力打折")
            if any(c.has(tan, s) for s in SHA_KONG):
                breaking.append("贪狼遇空劫，财来财去")
            same = tan == sb
            c.add(P, "火贪格" if sha_name == "火星" else "铃贪格", "good" if breaking else "excellent",
                  f"贪狼遇{sha_name}{'同宫' if same else '三方会照'}，古云贪狼遇火铃必发横财，主机遇突发、进取得财，宜见好就收。",
                  [c.pal(tan)["name"], c.pal(sb)["name"]],
                  [f"贪狼{'同宫' if same else '会照'}{sha_name}", "贪狼会照命宫三方"],
                  "《紫微斗数骨髓赋》", bonus, breaking)

    # 武贪格
    wu, tan2 = c.branch_of("武曲"), c.branch_of("贪狼")
    if wu is not None and tan2 is not None and (wu == tan2 or (wu + 6) % 12 == tan2):
        if c.in_sanfang(wu) or c.in_sanfang(tan2):
            bonus, breaking = [], []
            if "火星" in sanfang or "铃星" in sanfang:
                bonus.append("再遇火星或铃星，火贪铃贪叠加")
            if c.sihua_of("武曲") == "禄":
                bonus.append("武曲化禄")
            if c.has(wu, "擎羊") or c.has(wu, "陀罗"):
                breaking.append("武贪宫见羊陀")
            if any(c.has(wu, s) for s in SHA_KONG):
                breaking.append("武贪宫遇空劫")
            c.add(P, "武贪格", "good" if breaking else "excellent",
                  "武曲贪狼同宫或对拱会命，财星与欲望之星交辉，古云武贪不发少年人，主中晚年厚积薄发。",
                  [c.pal(wu)["name"], c.pal(tan2)["name"]],
                  ["武曲贪狼同宫于丑未" if wu == tan2 else "武曲贪狼对宫拱照", "会照命宫三方"],
                  "《紫微斗数骨髓赋》", bonus, breaking)

    # 杀破狼
    if {"七杀", "破军", "贪狼"} <= sanfang:
        bonus, breaking = [], []
        if any(s["sihua"] in ("禄", "权") for b in c.sanfang_branches() for s in c.pal(b)["stars"]):
            bonus.append("三方有化禄或化权，动得有力")
        if {"左辅", "右弼"} <= sanfang:
            bonus.append("辅弼同会，变动中得贵人")
        if c.sanfang_sha_count(SHA_HARD) >= 3:
            breaking.append("煞星过重，动而无成")
        if any(c.has(c.ming, s) for s in SHA_KONG):
            breaking.append("命坐空劫，动得辛苦")
        c.add(P, "杀破狼", "caution" if breaking else "good",
              "七杀、破军、贪狼三星会命，主开创闯荡、不甘平凡，一生变动较多，宜在变动中积累专长，中年后渐趋稳定。",
              [c.pal(b)["name"] for b in c.sanfang_branches() if any(s in c.major_names(b) for s in ("七杀", "破军", "贪狼"))] or ["命宫三方"],
              ["七杀、破军、贪狼三星齐入命宫三方四正"],
              "《紫微斗数全书》杀破狼", bonus, breaking)

    # 机月同梁
    if {"天机", "太阴", "天同", "天梁"} <= sanfang:
        bonus, breaking = [], []
        if "文昌" in sanfang or "文曲" in sanfang:
            bonus.append("再会昌曲")
        if any(s["sihua"] == "科" for b in c.sanfang_branches() for s in c.pal(b)["stars"]):
            bonus.append("再会化科")
        if c.sanfang_sha_count(SHA_HARD) >= 3:
            breaking.append("煞星过多，机月同梁忌煞")
        if any(s["name"] in SHA_HARD for s in ming_pal["stars"]):
            breaking.append("命宫坐煞")
        c.add(P, "机月同梁", "good" if breaking else "excellent",
              "天机、太阴、天同、天梁四星齐会命宫三方，主聪慧善谋、文质彬彬，宜公职、学术、文艺、医疗与服务等稳健行业。",
              ["命宫三方四正"], ["天机、太阴、天同、天梁四星齐入命宫三方四正"],
              "《紫微斗数全书》机月同梁格", bonus, breaking)

    # 同宫类
    def same_pair(a: str, b: str) -> int | None:
        ba, bb = c.branch_of(a), c.branch_of(b)
        return ba if ba is not None and ba == bb else None

    lx = same_pair("廉贞", "天相")
    if lx is not None:
        in_ming = lx == c.ming
        bonus, breaking = [], []
        if c.has(lx, "禄存") or c.sihua_of("廉贞") == "禄":
            bonus.append("见禄存或廉贞化禄")
        if "左辅" in sanfang:
            bonus.append("左辅会照")
        if c.has(lx, "擎羊"):
            breaking.append("廉相宫坐擎羊")
        if c.sihua_of("廉贞") == "忌":
            breaking.append("廉贞化忌")
        c.add(P, "廉贞天相格", "caution" if breaking else ("good" if in_ming else "neutral"),
              "廉贞天相同宫，印星与次桃花同度，主秉公处事、重形象秩序，宜公职、行政、法务与企划；忌见擎羊化忌。",
              [c.pal(lx)["name"]], ["廉贞天相同宫"], "《紫微斗数全书》", bonus, breaking)

    wq = same_pair("武曲", "七杀")
    if wq is not None:
        in_ming = wq == c.ming
        bonus, breaking = [], []
        if c.sihua_of("武曲") in ("权", "禄"):
            bonus.append("武曲化权或化禄")
        if c.sihua_of("武曲") == "忌":
            breaking.append("武曲化忌，财劫之象")
        if any(c.has(wq, s) for s in ("擎羊", "陀罗", "火星", "铃星")):
            breaking.append("武杀宫见煞星")
        c.add(P, "武曲七杀", "caution" if breaking else ("excellent" if in_ming else "good"),
              "武曲七杀同宫，财星配将星，主果决刚毅、执行力与理财力强，宜金融、军警、实业与创业，忌煞忌交侵。",
              [c.pal(wq)["name"]], ["武曲七杀同宫"], "《紫微斗数全书》", bonus, breaking)

    tl = same_pair("天同", "天梁")
    if tl is not None:
        bonus, breaking = [], []
        if "文昌" in sanfang:
            bonus.append("文昌会照")
        if c.sihua_of("天同") == "禄":
            bonus.append("天同化禄")
        if any(s["name"] in SHA_HARD for s in c.pal(tl)["stars"]):
            breaking.append("煞星同坐")
        c.add(P, "天同天梁格", "neutral" if breaking else "good",
              "天同天梁同宫，福星与荫星共会，主宽厚和善、乐于助人，宜医疗、教育、公益与服务，性偏温和保守。",
              [c.pal(tl)["name"]], ["天同天梁同宫"], "《紫微斗数全书》", bonus, breaking)

    ry = same_pair("太阳", "太阴")
    if ry is not None and ry in (1, 7):
        in_ming = ry == c.ming
        bonus, breaking = [], []
        if ry == 7:
            bonus.append("未宫日月同辉，古以未宫为佳")
        if "文昌" in sanfang and "文曲" in sanfang:
            bonus.append("昌曲会照")
        if any(s["name"] in SHA_HARD for s in c.pal(ry)["stars"]):
            breaking.append("日月宫见煞星同坐")
        c.add(P, "日月同宫", "good" if breaking else ("excellent" if in_ming else "good"),
              f"太阳太阴同入{BRANCH_NAMES[ry]}宫，阴阳并济，主内外兼修、异性缘佳、名声与事业并进。",
              [c.pal(ry)["name"]], [f"太阳太阴同入{BRANCH_NAMES[ry]}宫"], "《紫微斗数全书》", bonus, breaking)

    jr = same_pair("巨门", "太阳")
    if jr is not None and jr in (2, 8):
        in_ming = jr == c.ming
        bonus, breaking = [], []
        if jr == 2:
            bonus.append("寅宫太阳得地，化解巨门之暗")
        if c.sihua_of("巨门") in ("禄", "权"):
            bonus.append("巨门化禄或化权，口才生财")
        if c.sihua_of("巨门") == "忌":
            breaking.append("巨门化忌，易生口舌是非")
        if jr == 8:
            breaking.append("申宫太阳偏西，巨门暗曜更显")
        c.add(P, "巨日同宫", "caution" if breaking else ("excellent" if in_ming and jr == 2 else "good"),
              f"巨门太阳同{BRANCH_NAMES[jr]}宫，太阳化解巨门暗曜，主以口才、传媒、外语与专业立业，寅宫胜于申宫。",
              [c.pal(jr)["name"]], [f"巨门太阳同入{BRANCH_NAMES[jr]}宫"], "《紫微斗数全书》巨日同宫", bonus, breaking)

    # 石中隐玉
    if c.has(c.ming, "巨门") and c.ming in (0, 6):
        bonus, breaking = [], []
        if c.sihua_of("巨门") in ("禄", "权"):
            bonus.append("巨门化禄或化权")
        if "文昌" in sanfang:
            bonus.append("文昌会照，石中隐玉得明")
        if c.sihua_of("巨门") == "忌":
            breaking.append("巨门化忌，玉藏深泥")
        if any(s["name"] in SHA_HARD for s in ming_pal["stars"]):
            breaking.append("命坐煞星")
        c.add(P, "石中隐玉", "caution" if breaking else "excellent",
              "巨门坐命子午，外表平实而内蕴才学，早年多磨、中年显达，宜专业研究、口才与传媒，需禄权或文昌相助。",
              ["命宫"], [f"巨门入命于{BRANCH_NAMES[c.ming]}宫"], "《紫微斗数骨髓赋》石中隐玉", bonus, breaking)

    # 明珠出海
    if c.ming == 7 and not ming_pal["major"]:
        dui = c.pal(1)
        if c.has(1, "太阳") and c.has(1, "太阴"):
            bonus, breaking = [], []
            if "文昌" in sanfang or "文曲" in sanfang:
                bonus.append("再会昌曲")
            if "左辅" in sanfang or "右弼" in sanfang:
                bonus.append("辅弼相助")
            if c.sanfang_sha_count(SHA_HARD) >= 2:
                breaking.append("煞星会照，珠光黯淡")
            c.add(P, "明珠出海", "good" if breaking else "excellent",
                  "命宫在未为空宫，对宫丑宫太阳太阴同度拱照，号明珠出海，主后天奋发、宜远行或专业领域出头。",
                  ["命宫", dui["name"]], ["命宫在未为空宫", "对宫丑宫为太阳太阴同度"],
                  "《紫微斗数全集》明珠出海", bonus, breaking)

    # 紫微入命
    if c.has(c.ming, "紫微") and not c.has(c.ming, "天府"):
        bonus, breaking = [], []
        if {"左辅", "右弼"} <= sanfang:
            bonus.append("左辅右弼同会")
        if {"文昌", "文曲"} <= sanfang:
            bonus.append("文昌文曲同会")
        if "左辅" not in sanfang and "右弼" not in sanfang:
            breaking.append("无辅弼相会，孤君失佐")
        if any(c.has(c.ming, s) for s in SHA_KONG):
            breaking.append("紫微遇空劫")
        c.add(P, "紫微入命", "caution" if breaking else ("excellent" if bonus else "good"),
              "紫微独坐命宫，帝星临命，主自尊稳重、有领导魅力，最喜左右辅弼相会，若无辅佐则易孤高。",
              ["命宫"], ["紫微独坐命宫，无天府同坐"], "《紫微斗数全书》", bonus, breaking)

    # 日月夹命
    prev, nxt = c.pair_around(c.ming)
    ok_a = (c.has(prev["branch_idx"], "太阳") and c.has(nxt["branch_idx"], "太阴")) or (
        c.has(prev["branch_idx"], "太阴") and c.has(nxt["branch_idx"], "太阳"))
    if ok_a:
        bonus, breaking = [], []
        if c.is_bright("太阳"):
            bonus.append("太阳庙旺")
        if c.is_bright("太阴"):
            bonus.append("太阴庙旺")
        if c.is_dim("太阳") or c.is_dim("太阴"):
            breaking.append("日月落陷，夹命无光")
        c.add(P, "日月夹命", "good" if breaking else "excellent",
              "太阳太阴分居命宫前后两宫夹照，主光明磊落、贵人相助，日月不陷方为真夹。",
              ["命宫", prev["name"], nxt["name"]], ["太阳太阴分居命宫前后两宫"],
              "《紫微斗数全书》日月夹命", bonus, breaking)

    # 辅弼夹命 / 昌曲夹命 / 魁钺夹命
    def try_jia(left: str, right: str, name: str, desc: str, level: str, source: str, bonus: list[str] | None = None) -> None:
        la, ra = c.has(prev["branch_idx"], left) and c.has(nxt["branch_idx"], right), c.has(prev["branch_idx"], right) and c.has(nxt["branch_idx"], left)
        if la or ra:
            c.add(P, name, level, desc, ["命宫", prev["name"], nxt["name"]], [f"{left}{right}分居命宫前后两宫"], source, bonus or [])

    try_jia("左辅", "右弼", "辅弼夹命", "左辅右弼夹命，主贵人扶持、组织协调力佳，古云左辅右弼终身福厚。", "excellent",
            "《紫微斗数全书》辅弼夹命", ["再会魁钺"] if ("天魁" in sanfang or "天钺" in sanfang) else [])
    try_jia("文昌", "文曲", "昌曲夹命", "文昌文曲夹命，主聪敏秀发、文采与考运俱佳，宜文教、学术、艺术与写作。", "excellent",
            "《紫微斗数全书》")
    try_jia("天魁", "天钺", "魁钺夹命", "天魁天钺夹命，主一生多贵人提携，考试求职与关键时刻易得助力。", "good",
            "《紫微斗数全书》")

    # 双禄朝垣
    has_hualu = any(s["sihua"] == "禄" for b in c.sanfang_branches() for s in c.pal(b)["stars"])
    has_lucun = any(c.has(b, "禄存") for b in c.sanfang_branches())
    if has_hualu and has_lucun:
        breaking = ["命坐空劫，双禄遇空则财来财去"] if any(c.has(c.ming, s) for s in SHA_KONG) else []
        c.add(P, "双禄朝垣", "excellent",
              "化禄与禄存同会命宫三方四正，主财源丰足、衣食无忧，古云双禄朝垣富比陶朱，仍须防空劫耗散。",
              [c.pal(b)["name"] for b in c.sanfang_branches()],
              ["化禄会照三方四正", "禄存会照三方四正"], "《紫微斗数全书》双禄朝垣", [], breaking)

    # 三奇加会
    hua_set = {s["sihua"] for b in c.sanfang_branches() for s in c.pal(b)["stars"] if s["sihua"]}
    if {"禄", "权", "科"} <= hua_set:
        c.add(P, "三奇加会", "excellent",
              "化禄、化权、化科三吉化齐会命宫三方四正，主功名、财禄、贵人三者兼得，为紫微斗数上吉之格。",
              [c.pal(b)["name"] for b in c.sanfang_branches()],
              ["化禄、化权、化科三吉化齐会命宫三方四正"], "《紫微斗数全书》三奇加会")

    # 禄马交驰
    ma = c.branch_of("天马")
    if ma is not None and c.in_sanfang(ma) and has_lucun:
        c.add(P, "禄马交驰", "excellent",
              "禄存与天马同会命宫三方四正，禄马相随，主奔波生财、动中得利，宜异地发展或流动性行业。",
              [c.pal(b)["name"] for b in c.sanfang_branches()],
              ["禄存会照三方四正", "天马会照三方四正"], "《紫微斗数全书》禄马交驰")

    # 化禄入命
    lu_star = next((s["name"] for s in ming_pal["major"] if s["sihua"] == "禄"), None)
    if lu_star:
        c.add(P, f"{lu_star}化禄入命", "good",
              f"{lu_star}化禄坐命，主机缘顺遂、人缘佳，求财较易得助，仍须看三方吉煞配合。",
              ["命宫"], [f"{lu_star}化禄坐命宫"], "《紫微斗数全书》")

    # 化忌入命或迁移
    qian_branch = (c.ming + 6) % 12
    for b in (c.ming, qian_branch):
        ji_star = next((s["name"] for s in c.pal(b)["stars"] if s["sihua"] == "忌"), None)
        if ji_star:
            in_ming = b == c.ming
            c.add(P, f"{ji_star}化忌入{'命' if in_ming else '迁'}", "caution",
                  f"{ji_star}化忌坐{'命宫' if in_ming else '迁移宫'}，此星能量需格外留心，宜以理性与修养化解执念，行事宜留余地。",
                  [c.pal(b)["name"]], [f"{ji_star}化忌坐{'命' if in_ming else '迁'}宫"], "《紫微斗数全书》")
            break

    # 四煞夹命、空劫夹命
    def try_sha_jia(a: str, b: str, name: str, desc: str, source: str) -> None:
        ok = (c.has(prev["branch_idx"], a) and c.has(nxt["branch_idx"], b)) or (
            c.has(prev["branch_idx"], b) and c.has(nxt["branch_idx"], a))
        if ok:
            c.add(P, name, "caution", desc, ["命宫", prev["name"], nxt["name"]],
                  [f"{a}{b}分居命宫前后两宫"], source)

    ok_hl = (c.has(prev["branch_idx"], "火星") and c.has(nxt["branch_idx"], "铃星")) or (
        c.has(prev["branch_idx"], "铃星") and c.has(nxt["branch_idx"], "火星"))
    if ok_hl:
        c.add(P, "火铃夹命", "caution",
              "火星铃星分居命宫前后两宫，主性情急切、易冲动，宜培养耐性与情绪管理。",
              ["命宫", prev["name"], nxt["name"]], ["火星铃星分居命宫前后两宫"], "《紫微斗数全书》")
    ok_kj = (c.has(prev["branch_idx"], "地空") and c.has(nxt["branch_idx"], "地劫")) or (
        c.has(prev["branch_idx"], "地劫") and c.has(nxt["branch_idx"], "地空"))
    if ok_kj:
        c.add(P, "空劫夹命", "caution",
              "地空地劫夹命，主财来财去、思虑超脱，宜重精神学问与专业技艺，理财宜稳。",
              ["命宫", prev["name"], nxt["name"]], ["地空地劫分居命宫前后两宫"], "《紫微斗数全书》")

    # 羊陀夹忌
    ji_in_ming = any(s["sihua"] == "忌" for s in ming_pal["stars"])
    if ji_in_ming:
        ok_yt = (c.has(prev["branch_idx"], "擎羊") and c.has(nxt["branch_idx"], "陀罗")) or (
            c.has(prev["branch_idx"], "陀罗") and c.has(nxt["branch_idx"], "擎羊"))
        if ok_yt:
            c.add(P, "羊陀夹忌", "caution",
                  "化忌坐命，擎羊陀罗分居前后夹命，主行事多阻、劳心费力，宜谨慎守成、以德行化解。",
                  ["命宫", prev["name"], nxt["name"]], ["化忌坐命", "擎羊陀罗分居命宫前后两宫"],
                  "《紫微斗数骨髓赋》羊陀夹忌")

    # 三合煞格
    if {"廉贞", "七杀", "擎羊"} <= sanfang:
        c.add(P, "廉杀羊", "caution",
              "廉贞、七杀、擎羊三星会照命宫三方，主竞争激烈、变动较大，处事宜理性克制，注意风险与安全。",
              ["命宫三方"], ["廉贞、七杀、擎羊三星会照三方四正"], "《紫微斗数全书》廉杀羊")
    if {"巨门", "火星", "擎羊"} <= sanfang:
        c.add(P, "巨火羊", "caution",
              "巨门、火星、擎羊三星会照命宫三方，主言辞易激、情绪起伏较大，宜练习温和表达与情绪觉察。",
              ["命宫三方"], ["巨门、火星、擎羊三星会照三方四正"], "《紫微斗数骨髓赋》巨火羊")
    if {"铃星", "文昌", "陀罗", "武曲"} <= sanfang:
        c.add(P, "铃昌陀武", "caution",
              "铃星、文昌、陀罗、武曲四星齐会命宫三方，逢大限流年触发时宜理性决策、留意情绪与财务风险。",
              ["命宫三方"], ["铃星、文昌、陀罗、武曲四星会照三方四正"], "《紫微斗数骨髓赋》铃昌陀武")

    # 马头带箭
    if c.ming == 6 and c.has(c.ming, "擎羊"):
        bonus = []
        if "七杀" in sanfang or "破军" in sanfang:
            bonus.append("再会七杀或破军，武职之贵")
        if "天魁" in sanfang or "天钺" in sanfang:
            bonus.append("魁钺加照")
        c.add(P, "马头带箭", "good" if bonus else "caution",
              "擎羊于午宫坐命，号马头带箭，主果决行动与竞争精神，宜执行、军警、竞技等需魄力之业。",
              ["命宫"], ["擎羊于午宫坐命"], "《紫微斗数骨髓赋》马头带箭", bonus, [])

    # 禄存守命或守身
    lu_b = c.branch_of("禄存")
    if lu_b is not None and (lu_b == c.ming or lu_b == c.shen):
        c.add(P, "禄存守命" if lu_b == c.ming else "禄存守身", "good",
              "禄存坐命宫或身宫，主为人谨慎、重财禄，一生衣食有靠，亦偏保守。",
              [c.pal(lu_b)["name"]], ["禄存入命宫" if lu_b == c.ming else "禄存入身宫"], "《紫微斗数全书》")

    # 天马入命或在迁移
    ma_b = c.branch_of("天马")
    if ma_b is not None and ma_b in (c.ming, (c.ming + 6) % 12):
        in_ming = ma_b == c.ming
        c.add(P, "天马入命" if in_ming else "天马在迁", "neutral",
              "天马坐命，主一生奔波、动中得财，宜商旅外勤与跨界发展，会禄存或化禄则成禄马交驰。"
              if in_ming else "天马在迁移宫，主外出有利、远行得财，宜异地发展，逢禄更佳。",
              [c.pal(ma_b)["name"]], ["天马入命宫" if in_ming else "天马入迁移宫"],
              "《紫微斗数全书》天马星")

    # 化禄入财、化权入官、化科入命身
    cai_pal = next((p for p in c.palaces if p["name"] == "财帛宫"), None)
    if cai_pal:
        lu_star = next((s["name"] for s in cai_pal["major"] if s["sihua"] == "禄"), None)
        if lu_star:
            c.add(P, "化禄入财", "good",
                  f"{lu_star}化禄入财帛宫，主财源畅通、收入稳定，所化之星特质为求财主轴，配禄存天马财源更广。",
                  [cai_pal["name"]], [f"{lu_star}化禄入财帛宫"], "《紫微斗数全书》四化论")
    guan_pal = next((p for p in c.palaces if p["name"] == "官禄宫"), None)
    if guan_pal:
        quan_star = next((s["name"] for s in guan_pal["major"] if s["sihua"] == "权"), None)
        if quan_star:
            c.add(P, "化权入官", "good",
                  f"{quan_star}化权入官禄宫，主事业有掌控力，能担当独当一面之职，宜管理或技术权威路线。",
                  [guan_pal["name"]], [f"{quan_star}化权入官禄宫"], "《紫微斗数全书》四化论")
    shen_pal = c.pal(c.shen)
    if any(s["sihua"] == "科" for s in ming_pal["major"]):
        ke_star = next(s["name"] for s in ming_pal["major"] if s["sihua"] == "科")
        c.add(P, "化科入命", "good",
              f"{ke_star}化科入命宫，主名声文书与学术之运，宜文教、研究、咨询与文创，以名取利。",
              ["命宫"], [f"{ke_star}化科入命宫"], "《紫微斗数全书》四化论")
    elif c.shen != c.ming and any(s["sihua"] == "科" for s in shen_pal["major"]):
        ke_star = next(s["name"] for s in shen_pal["major"] if s["sihua"] == "科")
        c.add(P, "化科入身", "good",
              f"{ke_star}化科入身宫，主中年后名声文书之运显，宜以专业与信誉立身。",
              [shen_pal["name"]], [f"{ke_star}化科入身宫"], "《紫微斗数全书》四化论")

    # 昌曲、辅弼、魁钺同会与科权双会
    if {"文昌", "文曲"} <= sanfang:
        both_in_ming = c.has(c.ming, "文昌") and c.has(c.ming, "文曲")
        c.add(P, "昌曲坐命" if both_in_ming else "昌曲同会", "good",
              "文昌文曲同入命宫，主聪明俊秀、文采斐然，宜文教写作与咨询，忌昌曲化忌。" if both_in_ming
              else "文昌文曲同会命宫三方四正，主才华横溢、口才文笔俱佳，化科加持更显名声。",
              ["命宫"], ["文昌文曲同会命宫三方四正"], "《紫微斗数全书》文星论")
    if {"左辅", "右弼"} <= sanfang:
        c.add(P, "辅弼同会", "good",
              "左辅右弼同会命宫三方四正，主一生贵人不绝、人缘极佳，宜领导岗位与团队协作。",
              ["命宫"], ["左辅右弼同会命宫三方四正"], "《紫微斗数全书》辅弼论")
    if {"天魁", "天钺"} <= sanfang:
        c.add(P, "魁钺同会", "good",
              "天魁天钺同会命宫三方四正，主关键时刻得贵人提携，考试求职易有助力，宜主动维护人脉。",
              ["命宫"], ["天魁天钺同会命宫三方四正"], "《紫微斗数全书》魁钺论")
    major_ke = any(s["sihua"] == "科" for b in c.sanfang_branches() for s in c.pal(b)["major"])
    major_quan = any(s["sihua"] == "权" for b in c.sanfang_branches() for s in c.pal(b)["major"])
    if major_ke and major_quan:
        c.add(P, "科权双会", "good",
              "化科化权同会命宫三方四正，主名权双美，既有学识名声又有掌控力，宜走专业权威路线。",
              ["命宫"], ["化科、化权同会命宫三方四正"], "《紫微斗数全书》四化会照")

    # 机月同梁三星会：四星不全，力量减一档
    jytl = [s for s in ("天机", "太阴", "天同", "天梁") if s in sanfang]
    if len(jytl) == 3:
        missing = [s for s in ("天机", "太阴", "天同", "天梁") if s not in sanfang]
        c.add(P, "机月同梁三星会", "neutral",
              f"三方四正仅会{jytl[0]}、{jytl[1]}、{jytl[2]}，缺{missing[0]}，并非机月同梁完整真格，力量减一档，仍宜稳健积累型行业。",
              ["命宫三方"], [f"三方四正会{jytl[0]}、{jytl[1]}、{jytl[2]}，缺{missing[0]}"],
              "《紫微斗数全书》机月同梁格")

    # 去重并排序：上格、吉格、平格、慎格
    order = {"excellent": 0, "good": 1, "neutral": 2, "caution": 3}
    uniq: dict[str, dict[str, Any]] = {}
    for item in P:
        uniq.setdefault(item["name"], item)
    return sorted(uniq.values(), key=lambda it: order[it["level"]])
