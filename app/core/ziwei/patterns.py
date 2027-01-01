"""紫微斗数格局识别：按《紫微斗数全书》《骨髓赋》所载条件，分必须、加分与破格三层。"""
from __future__ import annotations

from typing import Any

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

    def sanfang_names(self, branch: int | None = None) -> set[str]:
        out: set[str] = set()
        for b in self.sanfang_branches(branch):
            out.update(self.names(b))
        return out

    def obstacles(self, branch, stars=SHA_HARD + SHA_KONG, include_ji=True):
        return [f"{self.pal(b)['name']}{s['name']}" + ("化忌" if s["sihua"] == "忌" else "")
                for b in self.sanfang_branches(branch) for s in self.pal(b)["stars"]
                if s["name"] in stars or (include_ji and s["sihua"] == "忌")]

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
        together = {"左辅", "右弼"} <= set(c.names(c.ming))
        bonus = [s + "会照" for s in ("天相", "武曲", "太阴", "文昌", "文曲", "天魁", "天钺")
                 if s in sanfang and c.sihua_of(s) != "忌"]
        breaking = c.obstacles(c.ming)
        name = "君臣庆会" if together else "辅弼拱主"
        condition = "紫微、左辅、右弼同守命宫" if together else "紫微坐命，辅弼会命，三曜未同守"
        # 同守且有相、武、阴接应，遇煞仍记扶助。仅拱照不套用同守的上格。
        assisted = any(s in sanfang and c.sihua_of(s) != "忌" for s in ("天相", "武曲", "太阴"))
        level = "excellent" if together and assisted else "good"
        if breaking:
            level = "good" if together and assisted and not set(c.names(c.ming)).intersection(SHA_KONG) else "neutral"
        c.add(P, name, level, "紫微得左右相助，宜看协作与分工，兼察煞曜及化忌对助力的影响。",
              ["命宫"], [condition], "《紫微斗数全书》卷一定贵局", bonus, breaking)

    # 紫府同宫
    zw, tf = c.branch_of("紫微"), c.branch_of("天府")
    if zw is not None and tf is not None and zw == tf:
        relation = "同守命宫" if zw == c.ming else ("会照命宫" if c.in_sanfang(zw) else "位于命宫四正外")
        helpers = ["左辅", "右弼", "天魁", "天钺", "文昌", "文曲"]
        local = c.sanfang_names(zw)
        bonus = [s + "会紫府" for s in helpers if s in local]
        breaking = c.obstacles(zw)
        level = "neutral"
        if c.in_sanfang(zw):
            if not breaking:
                aided = {"左辅", "右弼", "天魁", "天钺"} <= local
                level = "excellent" if zw == c.ming and aided else "good"
            elif zw == c.ming and bonus and not set(c.names(zw)).intersection(SHA_HARD + SHA_KONG):
                level = "good"
        label = c.pal(zw)["name"]
        c.add(P, "紫府同宫", level,
              f"紫微天府同在{BRANCH_NAMES[zw]}支{label}，{relation}。以该宫的辅佐和制约看统筹与守成。",
              [label], [f"紫府同在{label}", relation],
              "《紫微斗数全书》点校本卷一第32、34页", bonus, breaking)

    # 府相朝垣
    tf, tx = c.branch_of("天府"), c.branch_of("天相")
    if {tf, tx} == set(c.sanfang_branches()[1:3]):
        breaking = c.obstacles(c.ming)
        bonus = [name + "会照" for name in ("禄存", "左辅", "右弼") if name in sanfang]
        places = [c.pal(tf)["name"], c.pal(tx)["name"]]
        c.add(P, "府相朝垣", "neutral" if breaking else "excellent",
              "府相自财官来朝，见煞忌仅取来朝的位置关系。" if breaking else "府相分守财官来朝，可合看资源管理与职事。",
              places, [f"天府在{places[0]}，天相在{places[1]}"],
              "《紫微斗数全书》点校本卷一第34–35页", bonus, breaking)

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

    # 火贪、铃贪。分别取共同受照的身宫或命宫，优先同守，其次三合。
    tan = c.branch_of("贪狼")
    for sha_name, name in (("火星", "火贪格"), ("铃星", "铃贪格")):
        sb = c.branch_of(sha_name)
        targets = [b for b in dict.fromkeys([c.ming, c.shen])
                   if {tan, sb} <= set(c.sanfang_branches(b))]
        if tan is None or sb is None or not targets:
            continue
        def strength(b):
            if tan == sb == b:
                return 2
            return int({tan, sb} <= set(c.sanfang_branches(b)[:3]))

        target = max(targets, key=strength)
        mode = strength(target)
        where = "命宫" if target == c.ming else "身宫"
        form = ("会照含对宫", "三合会照", "同守")[mode]
        position = f"贪狼在{BRANCH_NAMES[tan]}，{sha_name}在{BRANCH_NAMES[sb]}，{form}{where}"
        bonus = []
        if c.is_bright("贪狼"):
            bonus.append("贪狼" + c.bright["贪狼"])
        if c.sihua_of("贪狼") in ("禄", "权"):
            bonus.append("贪狼化" + c.sihua_of("贪狼"))
        breaking = c.obstacles(target, ("擎羊", "陀罗") + SHA_KONG)
        if c.is_dim("贪狼"):
            breaking.append("贪狼" + c.bright["贪狼"])
        tomb = tan in (1, 4, 7, 10)
        level = "neutral"
        if mode and not breaking and c.is_bright("贪狼"):
            if tomb and mode == 2:
                level = "excellent"
            elif sha_name == "火星" or (tomb and tan == sb):
                level = "good"
        source = ("《紫微斗数全书》点校本第33、34、51、62页" if sha_name == "火星"
                  else "《紫微斗数全书》卷二铃星条、点校本贪狼四墓条")
        c.add(P, name, level,
              ("同守四墓，贪狼庙旺，结合吉化看行动与把握机会的能力。" if level == "excellent" else
               "宜按实际受照位置、贪狼庙陷及空煞，权衡行动机会与反复。"),
              list(dict.fromkeys([c.pal(tan)["name"], c.pal(sb)["name"]])), [position], source, bonus, breaking)

    # 武贪格
    wu = c.branch_of("武曲")
    if wu is not None and tan is not None and (wu - tan) % 6 == 0:
        guarding = wu == tan and wu in (1, 7) and wu in (c.ming, c.shen)
        if guarding or any({wu, tan}.intersection(c.sanfang_branches(b)) for b in (c.ming, c.shen)):
            position = f"武曲在{BRANCH_NAMES[wu]}，贪狼在{BRANCH_NAMES[tan]}"
            if guarding:
                position += "，同守" + ("命宫" if wu == c.ming else "身宫")
                bonus = [s + "会照" for s in ("文昌", "文曲", "左辅", "右弼") if s in c.sanfang_names(wu)]
                breaking = c.obstacles(wu)
                c.add(P, "武贪格", "neutral" if breaking else ("excellent" if bonus else "good"),
                      "武贪同守，可看积累与后劲，兼察昌曲辅弼及运限吉化。",
                      [c.pal(wu)["name"]], [position], "《紫微斗数全书》点校本第31页", bonus, breaking)
            else:
                c.add(P, "武贪同宫" if wu == tan else "武贪相对", "neutral",
                      "两星未同守身命，各按所在宫位参看。",
                      list(dict.fromkeys([c.pal(wu)["name"], c.pal(tan)["name"]])), [position], "武曲贪狼分宫对照")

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
        bonus = [s + "会命" for s in ("文昌", "文曲") if s in sanfang and c.sihua_of(s) != "忌"]
        if any(c.sihua_of(s) == "科" for s in sanfang):
            bonus.append("化科会照")
        breaking = c.obstacles(c.ming)
        if sanfang.intersection(SHA_HARD) and any(c.sihua_of(s) == "忌" for s in sanfang):
            level = "caution"
        elif breaking:
            level = "neutral"
        else:
            level = "excellent" if c.ming in (2, 8) else "good"
        c.add(P, "机月同梁", level, "四星齐会，重筹划与协调。寅申命较合原例，煞忌并见时应兼顾执行阻力。",
              ["命宫三方四正"], [f"{BRANCH_NAMES[c.ming]}命会天机、太阴、天同、天梁"],
              "《紫微斗数全书》点校本第34、167页", bonus, breaking)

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
        if "左辅" in c.sanfang_names(lx):
            bonus.append(f"左辅会照{c.pal(lx)['name']}")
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
        if "文昌" in c.sanfang_names(tl):
            bonus.append(f"文昌会照{c.pal(tl)['name']}")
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
        local_hua = {s["sihua"] for b in c.sanfang_branches(ry) for s in c.pal(b)["stars"]}
        if not local_hua.intersection({"禄", "权", "科"}):
            breaking.append("日月所在宫四正未见吉化")
        if "文昌" in c.sanfang_names(ry) and "文曲" in c.sanfang_names(ry):
            bonus.append(f"昌曲会照{c.pal(ry)['name']}")
        if any(s["name"] in SHA_HARD for s in c.pal(ry)["stars"]):
            breaking.append("日月宫见煞星同坐")
        c.add(P, "日月同宫", "neutral" if breaking else
              ("excellent" if in_ming and {"科", "禄"} <= local_hua else "good"),
              f"太阳太阴同入{BRANCH_NAMES[ry]}宫，须看同宫与会照的科禄能否接应，兼顾煞曜。",
              [c.pal(ry)["name"]], [f"太阳太阴同入{BRANCH_NAMES[ry]}宫"], "《紫微斗数全书》点校本第35页", bonus, breaking)

    jr = same_pair("巨门", "太阳")
    if jr is not None and jr in (2, 8):
        in_ming = jr == c.ming
        bonus, breaking = [], []
        if jr == 2:
            bonus.append("寅宫太阳得地，化解巨门之暗")
        if c.sihua_of("巨门") in ("禄", "权"):
            bonus.append("巨门化禄或化权，口才生财")
        breaking = c.obstacles(jr)
        if jr == 8:
            breaking.append("申宫日偏西")
        level = "neutral" if breaking or not in_ming else "excellent"
        c.add(P, "巨日同宫", level,
              "同宫可看表达与沟通。寅命无四煞空劫时较佳，见煞忌须防言语误会。",
              [c.pal(jr)["name"]], [f"巨门太阳同入{BRANCH_NAMES[jr]}支{c.pal(jr)['name']}"],
              "《紫微斗数全书》点校本第34页", bonus, breaking)

    # 石中隐玉
    if c.has(c.ming, "巨门") and c.ming in (0, 6):
        bonus = []
        hua = {s["sihua"] for b in c.sanfang_branches() for s in c.pal(b)["stars"]}
        if "科" in hua:
            bonus.append("会化科")
        if "禄" in hua:
            bonus.append("会化禄")
        if "禄存" in sanfang:
            bonus.append("会禄存")
        if c.sihua_of("巨门") == "权":
            bonus.append("巨门化权")
        if "文昌" in sanfang and c.sihua_of("文昌") != "忌":
            bonus.append("文昌会照")
        breaking = c.obstacles(c.ming, ("擎羊", "陀罗"))
        strong = "科" in hua and ("禄" in hua or "禄存" in sanfang)
        level = "excellent" if strong else ("good" if bonus else "neutral")
        if breaking:
            level = "neutral" if bonus else "caution"
        c.add(P, "石中隐玉", level, "子午巨门取石中隐玉之象。科禄齐会有助才学显露，遇羊陀或忌则表达易受阻。",
              ["命宫"], [f"巨门守{BRANCH_NAMES[c.ming]}命"], "《紫微斗数全书》卷一论石中隐玉格", bonus, breaking)

    # 明珠出海：命宫在未为空宫，太阳在卯、太阴在亥拱照，对宫丑宫天同巨门
    if c.ming == 7 and not ming_pal["major"]:
        dui = c.pal(1)
        if c.has(3, "太阳") and c.has(11, "太阴"):
            bonus, breaking = [], []
            if "文昌" in sanfang or "文曲" in sanfang:
                bonus.append("再会昌曲")
            if "左辅" in sanfang or "右弼" in sanfang:
                bonus.append("辅弼相助")
            if c.sanfang_sha_count(SHA_HARD) >= 2:
                breaking.append("煞星会照，珠光黯淡")
            c.add(P, "明珠出海", "good" if breaking else "excellent",
                  "命宫在未为空宫，太阳居卯、太阴居亥拱照，对宫丑宫天同巨门，号明珠出海，主后天奋发、宜远行或专业领域出头。",
                  ["命宫", c.pal(3)["name"], c.pal(11)["name"], dui["name"]],
                  ["命宫在未为空宫", "太阳居卯、太阴居亥拱照三合"],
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
        breaking.extend(c.obstacles(c.ming))
        level = "good"
        if set(c.names(c.ming)).intersection(SHA_KONG) or (breaking and not bonus):
            level = "caution"
        elif bonus and not breaking and {"左辅", "右弼"} <= set(c.names(c.ming)):
            level = "excellent"
        elif breaking and not {"左辅", "右弼"} <= set(c.names(c.ming)):
            level = "neutral"
        companion = [s for s in c.major_names(c.ming) if s != "紫微"]
        placement = ("紫微与" + "、".join(companion) + "同守命宫") if companion else "紫微独坐命宫"
        c.add(P, "紫微入命", level,
              placement + "。看主事与统筹能力，兼察同宫星性及辅弼、空劫。",
              ["命宫"], [placement], "《紫微斗数全书》七卷本卷三紫微分宫", bonus, breaking)

    # 日月夹命
    prev, nxt = c.pair_around(c.ming)
    ok_a = (c.has(prev["branch_idx"], "太阳") and c.has(nxt["branch_idx"], "太阴")) or (
        c.has(prev["branch_idx"], "太阴") and c.has(nxt["branch_idx"], "太阳"))
    def clamp_factors():
        bonus = []
        breaking = []
        for s in ming_pal["stars"]:
            name = s["name"]
            if name in ("旬空", "截空", "地空", "地劫", "擎羊", "铃星"):
                breaking.append(name + "坐命")
            if s["sihua"] == "忌":
                breaking.append(name + "化忌")
            elif s["kind"] == "lucky" or s["sihua"] in ("科", "权", "禄") or (
                    name in ("紫微", "天府", "天相", "天梁", "天同") and not c.is_dim(name)):
                bonus.append(name + "守命")
        if not bonus:
            breaking.append("未见本宫吉曜接应")
        return bonus, breaking

    if ok_a:
        bonus, breaking = clamp_factors()
        if c.is_bright("太阳"):
            bonus.append("太阳庙旺")
        if c.is_bright("太阴"):
            bonus.append("太阴庙旺")
        if c.is_dim("太阳") or c.is_dim("太阴"):
            breaking.append("日月落陷，夹命无光")
        c.add(P, "日月夹命", "neutral" if breaking else "excellent",
              "日月分夹，能否借力还须看两曜明暗、命宫吉星与空煞。",
              ["命宫", prev["name"], nxt["name"]], ["太阳太阴分居命宫前后两宫"],
              "《紫微斗数全书》卷一定贵局、点校本第31页", bonus, breaking)

    # 辅弼夹命 / 昌曲夹命 / 魁钺夹命
    def try_jia(left: str, right: str, name: str, desc: str, level: str, source: str, bonus: list[str] | None = None) -> None:
        la, ra = c.has(prev["branch_idx"], left) and c.has(nxt["branch_idx"], right), c.has(prev["branch_idx"], right) and c.has(nxt["branch_idx"], left)
        if la or ra:
            breaking = []
            if name == "昌曲夹命":
                bonus, breaking = clamp_factors()
                if breaking:
                    level = "neutral"
            c.add(P, name, level, desc, ["命宫", prev["name"], nxt["name"]],
                  [f"{left}{right}分居命宫前后两宫"], source, bonus, breaking)

    try_jia("左辅", "右弼", "辅弼夹命", "左辅右弼夹命，有助于协调分工，还需看命宫能否承接。", "excellent",
            "《紫微斗数全书》辅弼夹命", ["再会魁钺"] if ("天魁" in sanfang or "天钺" in sanfang) else [])
    try_jia("文昌", "文曲", "昌曲夹命", "文昌文曲夹命，学业文才的助力须结合命宫吉曜与空煞。", "excellent",
            "《紫微斗数全书》点校本第31页")
    try_jia("天魁", "天钺", "魁钺夹命", "天魁天钺夹命，主一生多贵人提携，考试求职与关键时刻易得助力。", "good",
            "《紫微斗数全书》")

    # 双禄朝垣、夹忌共用实际化禄、化权位置。禄存与化禄分列。
    transforms = {s["sihua"]: b for b in c.sanfang_branches() for s in c.pal(b)["stars"] if s["sihua"]}
    wealth = transforms.get("禄")
    stored = c.branch_of("禄存")
    if wealth is not None and stored is not None and c.in_sanfang(stored):
        relevant = sorted({c.ming, wealth, stored})
        breaking = [c.pal(b)["name"] + "见" + s for b in relevant for s in SHA_KONG if c.has(b, s)]
        if wealth in (0, 6, 8, 9):
            breaking.append(BRANCH_NAMES[wealth] + "宫化禄，按禄弱条减力")
        notes = ["化禄在" + c.pal(wealth)["name"], "禄存在" + c.pal(stored)["name"]]
        c.add(P, "双禄朝垣", "neutral" if breaking else "excellent",
              "双禄会命，宜兼看取得与留存。禄弱或逢空劫，积累易有反复。" if breaking else "双禄会命，可合看收入机会与积累。",
              [c.pal(b)["name"] for b in relevant], notes,
              "《紫微斗数全书》点校本第32页禄弱条、双禄重逢条", [], breaking)

    # 三奇加会。化星落在身宫时也须分别检查本命财官，不把同一宫算两次。
    auspicious = {s["sihua"]: b for b in range(12) for s in c.pal(b)["stars"]
                  if s["sihua"] in ("禄", "权", "科")}
    positions = set(auspicious.values())
    strict = len(positions) == 3 and any(
        positions == {center, (c.ming + 4) % 12, (c.ming + 8) % 12} for center in (c.ming, c.shen))
    if len(auspicious) == 3 and (strict or positions <= set(c.sanfang_branches())):
        notes = [f"化{h}在{c.pal(b)['name']}" + ("兼身宫" if b == c.shen else "")
                 for h, b in sorted(auspicious.items())]
        breaking = c.obstacles(c.ming) if strict else []
        c.add(P, "三奇加会" if strict else "三化会照",
              ("good" if breaking else "excellent") if strict else "neutral",
              "身或命守一化，财帛、官禄各一化来合。" if strict else "三化见于命宫四正，未按身命、财、官分居。",
              [c.pal(b)["name"] for b in sorted(positions)], notes,
              "《紫微斗数全书》点校本第33页科权禄拱" if strict else "生年三化落宫对照", [], breaking)

    # 禄马交驰
    ma, lu = c.branch_of("天马"), c.branch_of("禄存")
    if ma is not None and c.in_sanfang(ma):
        palace = c.pal(ma)["name"]
        if lu is not None and c.in_sanfang(lu):
            distance = (lu - ma) % 12
            name = {0: "禄马交驰", 6: "禄马对拱", 4: "禄马三合", 8: "禄马三合"}.get(distance, "禄马分别会命")
            pos = f"禄存在{BRANCH_NAMES[lu]}，天马在{BRANCH_NAMES[ma]}"
            breaking = c.obstacles(ma, SHA_KONG) if not distance else []
            c.add(P, name, "neutral" if distance else ("good" if breaking else "excellent"),
                  pos + ("。动中求财，兼看空劫及化忌。" if not distance else "。两星位置分开，各依所在宫判断。"),
                  list(dict.fromkeys([palace, c.pal(lu)["name"]])), [pos, name],
                  "《紫微斗数全书》七卷本卷一问天马" if not distance else "禄存、天马落宫对照", [], breaking)
        for star in c.pal(ma)["stars"]:
            if star["sihua"] == "禄":
                c.add(P, "化禄同马", "neutral", f"{star['name']}化禄与天马同在{palace}，动中取利还要看该星庙陷。",
                      [palace], [star["name"] + "化禄与天马同宫"], "生年四化与天马落宫对照")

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
            bonus = [f"化{h}在{c.pal(transforms[h])['name']}" for h in ("权", "禄") if h in transforms]
            prosperity = [b for b in dict.fromkeys([stored, wealth]) if b is not None and c.in_sanfang(b)
                          and c.pal(b)["changsheng"] in ("长生", "帝旺")]
            bonus.extend(c.pal(b)["name"] + "禄逢" + c.pal(b)["changsheng"] for b in prosperity)
            breaking = [c.pal(b)["name"] + s for b in dict.fromkeys([c.ming, wealth, stored])
                        if b is not None for s in SHA_KONG if c.has(b, s)]
            if ok_kj:
                breaking.append("空劫同夹")
            relieved = not breaking and (bool(prosperity) or {"权", "禄"} <= transforms.keys())
            c.add(P, "羊陀夹忌", "neutral" if relieved else "caution",
                  "夹位仍在，权禄齐会或禄居生旺，夹忌减力。" if relieved else "化忌受夹，权禄生旺的助力有限，宜留回旋余地。",
                  ["命宫", prev["name"], nxt["name"]], ["化忌坐命", "擎羊陀罗分居命宫前后两宫"],
                  "《紫微斗数全书》点校本第31页", bonus, breaking)

    # 三合煞格
    if {"廉贞", "七杀", "擎羊"} <= sanfang:
        c.add(P, "廉杀羊", "caution",
              "廉贞、七杀、擎羊三星会照命宫三方，主竞争激烈、变动较大，处事宜理性克制，注意风险与安全。",
              ["命宫三方"], ["廉贞、七杀、擎羊三星会照三方四正"], "《紫微斗数全书》廉杀羊")
    limits = [chart.get("current_daxian"), chart.get("current_xiaoxian")]
    limit_branches = [(x or {}).get("branch_idx") for x in limits]
    limit_notes = [label + ("未起" if b is None else "在" + BRANCH_NAMES[b])
                   for label, b in zip(("大限", "小限"), limit_branches)]
    for b in dict.fromkeys((c.ming, c.shen)):
        if {"巨门", "火星", "擎羊"} <= set(c.names(b)):
            both = all(i is not None and set(c.names(i)).intersection(SHA_HARD + SHA_KONG)
                       for i in limit_branches)
            pos = "命宫" if b == c.ming else "身宫"
            c.add(P, "巨火羊", "caution" if both else "neutral",
                  "本命三星同守，大小限均见煞，言语冲突宜缓处。" if both else "本命三星同守，未同时满足两限再遇煞的条件。",
                  [pos], [f"巨门火星擎羊同守{pos}", *limit_notes], "《紫微斗数全书》点校本第39页")

    quartet = ("铃星", "文昌", "陀罗", "武曲")
    places = {c.branch_of(s) for s in quartet}
    if places <= {4, 10}:
        natal = places == {c.ming}
        by_year = chart["year_gz"][0] in "辛壬己"
        arrived = by_year and all(b in (4, 10) for b in limit_branches)
        state = ("四星同守辰戌命宫。" if natal else "四星聚于辰戌。")
        state += "年干与大小限均合所举条件。" if arrived else "年干与两限并至的条件未齐。"
        c.add(P, "铃昌陀武", "caution" if natal or arrived else "neutral", state,
              [c.pal(b)["name"] for b in sorted(places)],
              [*(s + "在" + BRANCH_NAMES[c.branch_of(s)] for s in quartet),
               chart["year_gz"] + "年生", *limit_notes], "《紫微斗数全书》点校本第39页")

    # 马头带箭。点校本卷一举丙戌，天同与贪狼不能同守午，分别验两星。
    if c.ming == 6 and c.has(6, "擎羊"):
        major = c.major_names(6)
        ausp = [s["name"] + "化" + s["sihua"] for s in ming_pal["stars"] if s["sihua"] in ("禄", "权", "科")]
        conditions = [chart["year_gz"] + "年午命擎羊", "主星" + ("、".join(major) or "空宫")]
        breaks = []
        if chart["year_gz"] != "丙戌":
            breaks.append("年柱未合丙戌例")
        if not set(major).intersection(("天同", "贪狼")):
            breaks.append("同、贪均未守午")
        if not ausp:
            breaks.append("本宫未见吉化")
        c.add(P, "午宫擎羊" if breaks else "马头带箭", "caution" if breaks else "good",
              "午羊宜察刚急与争执。" if breaks else "本宫吉化，刚决可用，仍要看运限能否接续。",
              ["命宫"], conditions, "《紫微斗数全书》点校本第39、47页", ausp, breaks)
    if ma is not None and c.has(ma, "擎羊") and ma in (c.ming, c.shen):
        c.add(P, "马头带剑", "neutral", "马刃同宫，动中兼见锋芒。",
              [c.pal(ma)["name"]], ["天马与擎羊同守身命"], "《紫微斗数全书》点校本第61页马有刃")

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
              ("天马坐命，重行动与变化。" if in_ming else "天马在迁移，关注异地机会。")
              + ("禄存同宫，见禄马交驰。" if ma_b == lu else "另察本宫四化。"),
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
    if any(s["sihua"] == "科" for s in ming_pal["stars"]):
        ke_star = next(s["name"] for s in ming_pal["stars"] if s["sihua"] == "科")
        c.add(P, "化科入命", "good",
              f"{ke_star}化科入命宫，主名声文书与学术之运，宜文教、研究、咨询与文创，以名取利。",
              ["命宫"], [f"{ke_star}化科入命宫"], "《紫微斗数全书》四化论")
    elif c.shen != c.ming and any(s["sihua"] == "科" for s in shen_pal["stars"]):
        ke_star = next(s["name"] for s in shen_pal["stars"] if s["sihua"] == "科")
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
    if {"左辅", "右弼"} <= sanfang and not c.has(c.ming, "紫微"):
        c.add(P, "辅弼同会", "good",
              "左辅右弼同会命宫三方四正，主一生贵人不绝、人缘极佳，宜领导岗位与团队协作。",
              ["命宫"], ["左辅右弼同会命宫三方四正"], "《紫微斗数全书》辅弼论")
    if {"天魁", "天钺"} <= sanfang:
        c.add(P, "魁钺同会", "good",
              "天魁天钺同会命宫三方四正，主关键时刻得贵人提携，考试求职易有助力，宜主动维护人脉。",
              ["命宫"], ["天魁天钺同会命宫三方四正"], "《紫微斗数全书》魁钺论")
    pair = [(b, s) for b in c.sanfang_branches() for s in c.pal(b)["stars"]
            if s["sihua"] in ("科", "权")]
    if {s["sihua"] for _, s in pair} == {"科", "权"}:
        placed = [f"{s['name']}化{s['sihua']}在{c.pal(b)['name']}" for b, s in pair]
        c.add(P, "科权双会", "good",
              "化科、化权并见于命宫三方四正，结合两星所在宫位看声誉与职权如何配合。",
              list(dict.fromkeys(c.pal(b)["name"] for b, _ in pair)), placed,
              "《紫微斗数全书》七卷本卷三四化诀，按四正会合")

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
