"""猫狗的盘面解读。结合本命、运限、当年与所问事项组织内容。"""

from .. import bazi, calendar as cal
from .timeline import month_at


# 每项依次给出起步、进阶、可以继续的表现和暂停条件。
_ACTIONS = {
    "cat": {
        "bond": ("在它能看见你的地方侧身坐下，让它决定是否走近。",
                 "若它自己蹭过来，轻抚一下就停，给它再选择的机会。",
                 "停手后又主动蹭回来", "甩尾或转头避开就收手"),
        "home": ("把旧垫子放在安静的藏身处，留出自由进出的路。",
                 "等它能自在进出，再让它探索相邻房间，原来的角落照常开放。",
                 "探索后能回原处安静休息", "持续躲藏时就缩小开放范围"),
        "play": ("在它视线边缘缓慢拖动逗猫棒，停下来等它回应。",
                 "若它主动追逐，可让玩具在纸箱边缘短暂消失，再露出来让它扑到。",
                 "停顿后仍主动盯住玩具并靠近", "转身走开就收起玩具"),
        "travel": ("把外出包敞开放在家里，铺上它用过的垫子，等它自行靠近。",
                   "等它能自在进出外出包，再试短暂关门，放松后才在室内提起放下。",
                   "离开外出包后仍愿意自己回来", "伏低后退就退回敞包练习"),
    },
    "dog": {
        "bond": ("在安静处用熟悉的声音叫它一次，留出回应的时间。",
                 "若它主动回看你，就回应它，再让它继续嗅闻。",
                 "转开后会自行回到你身边", "转头回避就停下呼唤"),
        "home": ("保留原来的休息位置，先让它从熟悉的垫子附近观察新物件。",
                 "若它能自行接近再离开，可开放一小块相邻区域，保留回到垫子的路。",
                 "探索后能自己回垫子上休息", "来回踱步时先回到熟悉的区域"),
        "play": ("在干扰少的地方请它做一个熟悉的动作，完成就回应它。",
                 "等它主动回来再玩一轮嗅闻寻找，把熟悉的动作穿插其中。",
                 "间歇后仍轻松地回来参与", "动作变得急促或频繁转开就结束这一轮"),
        "travel": ("先沿安静的熟路走一小段，让它停下嗅闻，等它主动回看。",
                   "若它能松弛地跟随，可在熟路旁加一小段新路线，随时回到原路。",
                   "探索后能放松牵引并主动回看", "持续拉紧牵引或停住不走就拉开与刺激源的距离"),
    },
}
_PALACES = {"bond": "交友宫", "home": "田宅宫", "play": "福德宫", "travel": "迁移宫"}


def _elements(gz):
    return cal.STEM_ELEMENTS[cal.STEMS.index(gz[0])], cal.BRANCH_ELEMENTS[cal.BRANCHES.index(gz[1])]


def _relation(a, b):
    if (cal.BRANCHES.index(a) - cal.BRANCHES.index(b)) % 12 == 6:
        return "冲"
    if any({a, b} == {x, y} for x, y, _ in bazi.SIX_HARMONY):
        return "合"
    return ""


def _bazi(r):
    dm, fav, annual = r["day_master"], r["favorable"], r["current_year"]
    luck = r["luck"]
    current = luck["current_cycle"]
    summary = f"{dm['stem']}{dm['element']}日主，{r['strength']['level']}，流年{annual['gz']}。"
    phase = (f"正行{current['gz']}运，至{current['end_at']}交运。" if current else
             f"尚未起运，首步{luck['cycles'][0]['gz']}运始于{luck['start_at']}。")
    parts = [("流年", annual["gz"])]
    if current:
        parts.insert(0, ("大运", current["gz"]))
    helps, limits, relations = [], [], []
    clashes, unions = set(), set()
    for label, gz in parts:
        for symbol, el in zip(gz, _elements(gz)):
            if el in fav["elements"]:
                role = "主用" if el in fav["primary"] else "次用"
                helps.append(f"{label}{symbol}{el}为{role}")
            elif el in fav["avoid"]:
                limits.append(f"{label}{symbol}{el}在忌列")
        targets = [(p["label"], p["branch"]) for p in r["pillars"]]
        if label == "流年" and current:
            targets.append(("大运", current["branch"]))
        for point, branch in targets:
            rel = _relation(gz[1], branch)
            if rel:
                (clashes if rel == "冲" else unions).add(point)
                relations.append(f"{label}{gz[1]}与{point}{branch}相{rel}")
    detail = "，".join(helps + limits + relations)
    if detail:
        phase += detail + "。"
    # 支合只作为关联，不以合即吉。岁运与日月支相冲和岁运互冲另列。
    if "大运" in clashes:
        change = "岁运两支相冲"
    elif clashes:
        change = "岁运冲及" + "、".join(p["label"][0] + "支" for p in r["pillars"] if p["label"] in clashes)
    else:
        change = ""
    evidence = list(dict.fromkeys(helps[:1] + limits[:1] + relations[:1]))
    return summary, phase, dict(support=bool(helps), pressure=bool(limits), evidence=evidence,
                                change=change, linked=bool(unions), direct="大运" in clashes)


def _ziwei(r):
    year, current = r["liunian"], r["current_daxian"]
    focus = _PALACES[r["pet"]["focus"]]
    pal = next(p for p in r["palaces"] if p["name"] == focus)
    major = "、".join(s["name"] + s["brightness"] for s in pal["major"])
    placement = f"{focus}在{pal['branch']}，"
    if major:
        placement += f"主星为{major}。"
    else:
        placement += f"本宫无主星，借对宫{pal['borrowed_from']}的{'、'.join(pal['borrowed_major'])}。"
    summary = f"命在{r['ming_branch_name']}，身在{r['shen_branch_name']}，{year['gz']}年。" + placement
    if current:
        phase = f"正行{current['palace']}大限，下次交限在{current['end_at']}。"
    else:
        phase = f"童限在{r['child_limit']}，首限始于{r['first_limit_at']}。"
    area = {p["name"] for p in r["palaces"] if (p["branch_idx"] - pal["branch_idx"]) % 12 in (0, 4, 6, 8)}
    positions = [("大限" if current else "童限", current["palace"] if current else r["child_limit"]),
                 ("小限", r["current_xiaoxian"]["palace"]), ("流年命宫", year["ming_palace"])]
    direct = [label for label, place in positions if place == focus]
    nearby = [f"{label}在{place}" for label, place in positions if place != focus and place in area]
    if direct:
        phase += "、".join(direct) + f"落入{focus}。"
    if nearby:
        phase += "、".join(nearby) + f"，与{focus}会照。"
    local = [s["name"] for s in pal["lucky"] + pal["sha"]]
    evidence = []
    if pal["lucky"]:
        evidence.append(focus + "见" + "、".join(s["name"] for s in pal["lucky"]))
    if pal["sha"]:
        evidence.append(("同宫见" if evidence else focus + "见") + "、".join(s["name"] for s in pal["sha"]))
    if local:
        phase += f"{focus}见" + "、".join(local) + "。"
    supportive = any(s["sihua"] != "忌" for s in pal["lucky"])
    pressure = bool(pal["sha"])
    adverse = set()
    for label, transforms in (("生年", r["sihua"]), ("流年", year["sihua"])):
        hits = [h for h in transforms if h["palace"] in area]
        if not hits:
            continue
        phase += label + "、".join(f"{h['star']}化{h['hua']}在{h['palace']}" for h in hits) + "。"
        for h in hits:
            if h["hua"] == "忌":
                adverse.add(h["palace"])
            elif h["hua"] in ("禄", "科"):
                supportive = True
    active = {place for _, place in positions}
    if focus in adverse:
        change = f"化忌落入{focus}"
    elif adverse & active:
        change = "岁限经过化忌所在的会照宫位"
    elif adverse:
        change = "化忌从三方四正会入"
    else:
        change = ""
    return summary, phase, dict(support=supportive, pressure=pressure, evidence=evidence, focus=focus,
                                change=change, linked=bool(nearby), direct=bool(direct))


def _plan(signals):
    """把不同证据的组合落实为一次可撤回的尝试，不把盘面当作观察结果。"""
    change = signals["change"]
    support = signals["support"]
    if change and (signals["pressure"] or signals["direct"]):
        return "pause", change + ("，虽有助力，先按熟悉的节奏来。" if support else "，先减少同时出现的变化。")
    if support and (signals["pressure"] or change):
        return "compare", (change + "，" if change else "") + "助力与制约并见，适合在原有安排上只改一项。"
    if signals["pressure"] or change:
        return "reduce", (change + "，" if change else "") + "有牵制，宜缩短首轮，留下恢复的时间。"
    if support and (signals["direct"] or signals["linked"]):
        return "extend", "有助力且与当前岁运相连，可以在它主动参与时小幅推进。"
    if support:
        return "try", "有助力，可以保留熟悉的开头，试一项新的互动。"
    return "observe", "先看它在日常环境中的反应，再决定下一步。"


def describe(r, time):
    summary, phase, signals = _bazi(r) if r["technique"] == "bazi" else _ziwei(r)
    plan, basis = _plan(signals)
    start, advance, ready, stop = _ACTIONS[time.species][time.focus]
    young = time.now < month_at(time.birth, 12)
    notes = []
    if time.reaction != "unknown":
        notes.append(f"你记录的是遇到新事物时{r['pet']['reaction_label']}。")
    if time.reaction == "retreat":
        notes.append("先拉开距离，留出能自行离开的路。")
    elif time.reaction == "watch":
        notes.append("让它看够再靠近，等待时先别催促。")
    elif time.reaction == "approach":
        notes.append("可以让它自己发起，先看它能否从探索中平静下来。")
    if young:
        notes.append("出生还不到一年，先把开始和结束的动作固定下来。")
    if time.size in ("large", "giant") and time.focus in ("home", "travel"):
        notes.append("选能让它从容转身的宽敞位置。")
    notes.append(start)
    if time.reaction == "retreat" or young:
        if plan in ("extend", "try", "compare"):
            basis = ("虽有助力，仍优先照顾你观察到的回避反应。" if time.reaction == "retreat" else
                     "虽有助力，幼年先以熟悉环境为主。")
        notes.append(f"这次只看它是否{ready}，先不增加难度。")
    elif plan in ("pause", "reduce", "observe"):
        notes.append({"pause": "先保持地点和时长不变，下一次对照同一情境。",
                      "reduce": "第一轮提前结束，等它自己再发起。",
                      "observe": "在相同情境里多看几次，别凭一次反应定性。"}[plan])
        notes.append(f"等它{ready}，再考虑下一步。")
    else:
        if plan == "compare":
            notes.append("先试原来的做法，再对照下面这一步，其他条件尽量不变。")
        notes.append(advance)
        notes.append(f"留意它是否{ready}，" + ("有这样的回应再延长一轮。" if plan == "extend" else "下次据此决定是否继续。"))
    notes.append("如果" + stop.replace("就", "，就", 1) + "。")
    if time.multi:
        notes.append("给同住的宠物各留一条退路和独立休息点。" if time.species == "cat" else
                     "先和它单独练习，等它能放松回应，再让同住的其他宠物在远处出现。")
    r["summary"] = f"{r['pet']['age']}。{summary}"
    r["interpretation"] = dict(signals=signals, basis=basis, plan=plan)
    r["sections"] = [{"title": "岁运合看", "content": phase + basis},
                     {"title": r["pet"]["topic"], "content": "".join(notes)}]
