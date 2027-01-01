"""由排盘器给出可核对的事实，模型负责针对实际处境作解释。"""
from datetime import datetime, timedelta
import json

from .. import calendar as cal
from .charts import hidden_gods


def periods(r):
    if r["technique"] == "bazi":
        rows, current = r["luck"]["cycles"], r["luck"]["current_cycle"]
    else:
        rows, current = r["da_xian"], r["current_daxian"]
    following = next((p for p in rows if not current or p["start_at"] == current["end_at"]), None)
    return current, following


def _year(r):
    now = datetime.fromisoformat(r["pet"]["as_of"])
    spring = cal.lichun(now.year)
    solar = cal.year_ganzhi(now.year - int(now < spring))[2]
    lunar = cal.year_ganzhi(cal.lunar_date(now + timedelta(days=int(now.hour == 23)))["year"])[2]
    method = "八字按立春换年" if r["technique"] == "bazi" else "紫微按农历正月初一换年，晚子时按次日计"
    return dict(本盘年界=method, 当年立春=spring.isoformat(" "), 节气年=solar, 农历年=lunar)


def _gods(r, period):
    if not period:
        return None
    # 兼容保存时尚未附带大运藏干的记录。
    return dict(period, hidden=hidden_gods(r["day_master"]["stem"], period["gz"][1]))


def context(r):
    pet = r["pet"]
    current, following = periods(r)
    data = {"排盘对象": r["name"], "pet": pet, "出生": r["birth"], "历法": _year(r),
            "主人填写": {"遇到新事物": pet.get("reaction_label", "未观察"),
                        "其他宠物同住": "有，数量和种类未知" if pet.get("multi") else "未勾选"},
            "本地分析与建议，不能用作观察证据": r["sections"]}
    if r["technique"] == "bazi":
        data["八字本命"] = {k: r[k] for k in ("pillars", "day_master", "five_elements", "strength",
                                           "favorable", "ten_gods", "shensha")}
        data.update(大运方向=r["luck"]["direction"], 首运=r["luck"]["start_at"],
                    当前大运=_gods(r, current), 下一步大运=_gods(r, following),
                    节气流年=_gods(r, r["current_year"]))
    else:
        data["紫微本命"] = {k: r[k] for k in ("lunar", "ming_gong", "shen_gong", "wuxing_ju", "patterns")}
        data.update(生年四化=r["sihua"], 大限方向=r["direction"], 首限=r["first_limit_at"],
                    当前大限=current, 下一步大限=following, 童限=r["child_limit"], 小限=r["current_xiaoxian"],
                    流年四化=r["liunian"]["sihua"],
                    农历流年={k:v for k,v in r["liunian"].items() if k != "sihua"})
        data["十二宫"] = {p["name"] + p["branch"]: [s["name"] + (s.get("brightness") or "")
                        for s in p["stars"]] for p in r["palaces"]}
    return ("猫狗命盘。运限已换算，起止按实历。只以主人填写和当轮补充为观察证据。"
            "公母用于排盘顺逆。运限折算与宠物取象是本项目的规则。\n"
            + json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def _branch(r, period):
    gz = period["gz"]
    hidden = _gods(r, period)["hidden"]
    stem = f"{gz[0]}为{period['ten_god']}"
    return stem + "，" + gz[1] + "藏" + "、".join(h["stem"] + "为" + h["ten_god"] for h in hidden)


def _hua(items):
    return "、".join(h["star"] + "化" + h["hua"] for h in items)


def chart_text(r, query=""):
    """限定模型不能重算的部分。追问时按需给出当前盘面的时间与星位。"""
    pet = r["pet"]
    current, following = periods(r)
    years = _year(r)
    who = pet["sex"] + ("犬" if pet["species"] == "dog" else "猫")
    size = "，体型为" + pet["size_label"].removesuffix("犬") if pet.get("size_label") else ""
    lines = [f"{r['name']}是{who}{size}，推演时{pet['age']}。"]
    if r["technique"] == "bazi":
        dm = r["day_master"]
        lines.append("四柱为" + "、".join(p["gz"] for p in r["pillars"]) +
                     f"，{dm['stem']}{dm['element']}日主，{r['strength']['level']}。")
        if current:
            lines.append(f"当前行{current['gz']}运，{_branch(r, current)}。")
        else:
            lines.append("尚未起运。")
        if following:
            lines.append(f"{following['start_at']}进入{following['gz']}运。")
        annual = r["current_year"]
        lines.append(f"按立春换年，流年{annual['gz']}，{_branch(r, annual)}。")
        if any(x in query for x in ("喜用", "用神", "调候", "喜忌")):
            f = r["favorable"]
            lines.extend(label + "为" + "、".join(f[key]) + "。" for key, label in
                         (("primary","主用"), ("secondary","次用"), ("avoid","忌"), ("tiaohou_stems","调候")) if f[key])
    else:
        lines.append(f"命在{r['ming_branch_name']}，身在{r['shen_branch_name']}，{r['wuxing_ju']['name']}。")
        focus = r.get("interpretation", {}).get("signals", {}).get("focus")
        for palace in r["palaces"]:
            if palace["name"] not in query and palace["name"] != focus:
                continue
            stars = "、".join(s["name"] + s["brightness"] for s in palace["major"])
            if not stars:
                stars = "借对宫" + palace["borrowed_from"] + "的" + "、".join(palace["borrowed_major"])
            lines.append(palace["name"] + "在" + palace["branch"] + "，" + stars + "。")
        lines.append(f"生年{r['year_gz']}，{_hua(r['sihua'])}。")
        lines.append(f"按农历换年，流年{r['liunian']['gz']}，{_hua(r['liunian']['sihua'])}。")
        if years["节气年"] != years["农历年"]:
            lines.append(f"此时节气年为{years['节气年']}，农历年为{years['农历年']}。")
        lines.append(("当前大限在" + current["palace"] if current else "童限在" + r["child_limit"]) +
                     "，小限在" + r["current_xiaoxian"]["palace"] + "。")
        if following:
            lines.append(f"{following['start_at']}进入{following['palace']}大限。")
        for pattern in r["patterns"]:
            if pattern["name"] in query or "格局" in query:
                lines.append(pattern["name"] + "，" + pattern.get("level_label", "") +
                             "，" + "，".join(pattern["required"]) + "。")
                for key, title in (("bonus", "助力"), ("breaking", "制约")):
                    if pattern.get(key):
                        lines.append(title + "有" + "、".join(pattern[key]) + "。")
    if r.get("interpretation"):
        evidence = r["interpretation"]["signals"].get("evidence")
        if evidence:
            lines.append("，".join(evidence) + "。")
        lines.append(r["interpretation"]["basis"])
    return "".join(lines)
