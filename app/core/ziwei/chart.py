"""紫微斗数排盘核心：定命身、五行局、安十四主星与辅煞杂曜、四化、大限与流年。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .. import calendar as cal
from . import constants as C


def parse_birth(raw: Any) -> datetime:
    if not raw:
        raise ValueError("请填写出生时间")
    text = str(raw).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d":
            dt = dt.replace(hour=12, minute=0)
        if not (1900 <= dt.year <= 2100):
            raise ValueError("紫微斗数目前支持 1900 至 2100 年之间的出生时间")
        return dt
    raise ValueError("出生时间格式应为 年-月-日 时:分")


def hour_index_of(dt: datetime) -> int:
    """由北京时间取时辰地支序号，二十三时后按次日子时论。"""
    return ((dt.hour + 1) // 2) % 12


def _wuxing_ju(ming_stem: int, ming_branch: int) -> int:
    stem_num = ming_stem // 2 + 1
    branch_num = (ming_branch % 6) // 2 + 1
    idx = stem_num + branch_num
    while idx > 5:
        idx -= 5
    return {1: 3, 2: 4, 3: 2, 4: 6, 5: 5}[idx]


def _ziwei_branch(ju: int, lunar_day: int) -> int:
    offset = 0
    while (lunar_day + offset) % ju != 0:
        offset += 1
    quotient = (lunar_day + offset) // ju
    idx = 2 + (quotient - 1)
    idx += offset if offset % 2 == 0 else -offset
    return idx % 12


def _palace_stem(year_stem: int, branch: int) -> int:
    """五虎遁定十二宫天干：甲己丙起寅，乙庚戊起寅，丙辛庚起寅，丁壬壬起寅，戊癸甲起寅。"""
    yin_stem = ((year_stem % 5) * 2 + 2) % 10
    return (yin_stem + (branch - 2) % 12) % 10


def _star(name: str, kind: str, branch: int, brightness: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "name": name,
        "kind": kind,
        "branch_idx": branch,
        "brightness": (brightness or {}).get(name, ""),
        "sihua": "",
    }


def build_chart(name: str, gender: str, birth_dt: datetime, current_year: int | None = None) -> dict[str, Any]:
    # 晚子时（23:00 后）换日，沿用项目的整子时界线
    chart_dt = birth_dt + timedelta(days=1) if birth_dt.hour >= 23 else birth_dt
    hour_idx = hour_index_of(birth_dt)
    lunar = cal.lunar_date(chart_dt)

    ly_stem = (lunar["year"] - 4) % 10
    ly_branch = (lunar["year"] - 4) % 12
    year_gz = C.STEMS[ly_stem] + C.BRANCHES[ly_branch]
    year_yang = ly_stem % 2 == 0
    gender_is_male = gender == "男"
    shun = (year_yang and gender_is_male) or (not year_yang and not gender_is_male)
    yinyang_label = ("阳" if year_yang else "阴") + gender

    # 闰月前十五日归本月，后十六日起按下月论
    eff_month = lunar["month"] + (1 if lunar["is_leap"] and lunar["day"] > 15 else 0)
    month_idx = eff_month - 1

    ming_branch = (2 + month_idx - hour_idx) % 12
    shen_branch = (2 + month_idx + hour_idx) % 12
    ming_stem = _palace_stem(ly_stem, ming_branch)
    ju = _wuxing_ju(ming_stem, ming_branch)
    ju_name, ju_element = C.WUXING_JU[ju]

    ziwei_branch = _ziwei_branch(ju, lunar["day"])
    tianfu_branch = (4 - ziwei_branch) % 12

    # 十四主星落宫
    main_pos: dict[str, int] = {}
    for star, delta in zip(C.ZIWEI_MAIN, (0, -1, -3, -4, -5, -8)):
        main_pos[star] = (ziwei_branch + delta) % 12
    for star, delta in zip(C.TIANFU_MAIN, (0, 1, 2, 3, 4, 5, 6, 10)):
        main_pos[star] = (tianfu_branch + delta) % 12

    bright_map = {s: C.MAIN_BRIGHTNESS[s][b] for s, b in main_pos.items()}
    stars: list[dict[str, Any]] = []
    for star, branch in main_pos.items():
        stars.append(_star(star, "major", branch, bright_map))

    # 六吉与禄马
    lu_branch = C.LU_CUN[ly_stem]
    lucky_pos = {
        "文昌": (10 - hour_idx) % 12,
        "文曲": (4 + hour_idx) % 12,
        "左辅": (4 + month_idx) % 12,
        "右弼": (10 - month_idx) % 12,
        "天魁": C.KUI_YUE[ly_stem][0],
        "天钺": C.KUI_YUE[ly_stem][1],
        "禄存": lu_branch,
        "天马": C.TIAN_MA[ly_branch],
    }
    for star, branch in lucky_pos.items():
        stars.append(_star(star, "lucky", branch))

    # 六煞
    huo_start, ling_start = C.HUO_LING_START[ly_branch]
    sha_pos = {
        "擎羊": (lu_branch + 1) % 12,
        "陀罗": (lu_branch - 1) % 12,
        "火星": (huo_start + hour_idx) % 12,
        "铃星": (ling_start + hour_idx) % 12,
        "地空": (11 - hour_idx) % 12,
        "地劫": (11 + hour_idx) % 12,
    }
    for star, branch in sha_pos.items():
        stars.append(_star(star, "sha", branch))

    # 杂曜：年支系
    hongluan = (3 - ly_branch) % 12
    misc_pos: dict[str, int] = {
        "红鸾": hongluan,
        "天喜": (hongluan + 6) % 12,
        "天哭": (6 - ly_branch) % 12,
        "天虚": (6 + ly_branch) % 12,
        "龙池": (4 + ly_branch) % 12,
        "凤阁": (10 - ly_branch) % 12,
        "华盖": C.HUAGAI[ly_branch],
        "咸池": C.XIANCHI[ly_branch],
        "蜚廉": C.FEILIAN[ly_branch],
        "破碎": [5, 1, 9][ly_branch % 3],
        "年解": C.NIANJIE[ly_branch],
        "大耗": C.DAHAO[ly_branch],
        "天空": (ly_branch + 1) % 12,
        "天才": (ming_branch + ly_branch) % 12,
        "天寿": (shen_branch + ly_branch) % 12,
        "天德": (9 + ly_branch) % 12,
        "月德": (5 + ly_branch) % 12,
        "天伤": (ming_branch + 5) % 12,
        "天使": (ming_branch + 7) % 12,
    }
    if ly_branch in (2, 3, 4):
        misc_pos["孤辰"], misc_pos["寡宿"] = 5, 1
    elif ly_branch in (5, 6, 7):
        misc_pos["孤辰"], misc_pos["寡宿"] = 8, 4
    elif ly_branch in (8, 9, 10):
        misc_pos["孤辰"], misc_pos["寡宿"] = 11, 7
    else:
        misc_pos["孤辰"], misc_pos["寡宿"] = 2, 10
    # 截空与副截：甲己申酉、乙庚午未、丙辛辰巳、丁壬寅卯、戊癸子丑；
    # 阳干截空落阳宫、副截落阴宫，阴干则二星对调。
    if ly_stem % 2 == 0:
        jiekong, fujie = C.JIELU[ly_stem % 5], C.KONGWANG[ly_stem % 5]
    else:
        jiekong, fujie = C.KONGWANG[ly_stem % 5], C.JIELU[ly_stem % 5]
    misc_pos["截空"] = jiekong
    misc_pos["副截"] = fujie
    # 旬空与副旬：以年柱旬首查空亡二支，阳年旬空居阳支，阴年旬空居阴支，副旬居另一支
    xun_head = (ly_branch - ly_stem) % 12
    if ly_branch % 2 == 0:
        xunkong, fuxun = (xun_head + 10) % 12, (xun_head + 11) % 12
    else:
        xunkong, fuxun = (xun_head + 11) % 12, (xun_head + 10) % 12
    misc_pos["旬空"] = xunkong
    misc_pos["副旬"] = fuxun

    # 杂曜：年干系、月系、日系、时系
    misc_pos.update({
        "天官": C.TIANGUAN[ly_stem],
        "天福": C.TIANFU[ly_stem],
        "天厨": C.TIANCHU[ly_stem],
        "天姚": (1 + month_idx) % 12,
        "天刑": (9 + month_idx) % 12,
        "阴煞": C.BRANCHES.index(C.YINSHA[month_idx % 6]),
        "天巫": C.BRANCHES.index(C.TIANWU[month_idx % 4]),
        "天月": C.BRANCHES.index(C.YUEXING_YAO[month_idx % 12]),
        "解神": C.BRANCHES.index(C.YUJIE[(month_idx // 2) % 6]),
        "三台": (lucky_pos["左辅"] + lunar["day"] - 1) % 12,
        "八座": (lucky_pos["右弼"] - (lunar["day"] - 1)) % 12,
        "恩光": (lucky_pos["文昌"] + lunar["day"] - 2) % 12,
        "天贵": (lucky_pos["文曲"] + lunar["day"] - 2) % 12,
        "台辅": (6 + hour_idx) % 12,
        "封诰": (2 + hour_idx) % 12,
    })
    for star, branch in misc_pos.items():
        stars.append(_star(star, "misc", branch))

    sihua_map = dict(zip(C.SIHUA_KEYS, C.SIHUA[C.STEMS[ly_stem]]))
    star_to_hua = {star: hua for hua, star in sihua_map.items()}
    for item in stars:
        if item["name"] in star_to_hua:
            item["sihua"] = star_to_hua[item["name"]]

    # 十二宫
    palace_by_branch: list[dict[str, Any] | None] = [None] * 12
    for i in range(12):
        branch = i
        k = (ming_branch - branch) % 12
        stem_idx = _palace_stem(ly_stem, branch)
        palace_by_branch[branch] = {
            "palace_index": k,
            "name": C.PALACE_NAMES[k],
            "short": C.PALACE_SHORT[k],
            "meaning": C.PALACE_MEANINGS[C.PALACE_NAMES[k]],
            "branch_idx": branch,
            "branch": C.BRANCHES[branch],
            "stem_idx": stem_idx,
            "stem": C.STEMS[stem_idx],
            "is_ming": branch == ming_branch,
            "is_shen": branch == shen_branch,
            "major": [],
            "lucky": [],
            "sha": [],
            "misc": [],
            "stars": [],
        }
    for item in stars:
        pal = palace_by_branch[item["branch_idx"]]
        assert pal is not None
        pal["stars"].append(item)
        pal[item["kind"]].append(item)

    # 十二神煞
    changsheng_start = C.CHANGSHENG_START[ju]
    boshi_start = lu_branch
    jiangqian_start = C.JIANGQIAN_START[ly_branch]
    for i in range(12):
        cs_branch = (changsheng_start + i) % 12 if gender_is_male else (changsheng_start - i) % 12
        bs_branch = (boshi_start + i) % 12 if shun else (boshi_start - i) % 12
        sq_branch = (ly_branch + i) % 12
        jq_branch = (jiangqian_start + i) % 12
        palace_by_branch[cs_branch]["changsheng"] = C.CHANGSHENG[i]  # type: ignore[index]
        palace_by_branch[bs_branch]["boshi"] = C.BOSHI[i]  # type: ignore[index]
        palace_by_branch[sq_branch]["suiqian"] = C.SUIQIAN[i]  # type: ignore[index]
        palace_by_branch[jq_branch]["jiangqian"] = C.JIANGQIAN[i]  # type: ignore[index]

    # 大限：命宫起，阳男阴女顺行，阴男阳女逆行，每限十年，起运岁数同五行局数
    step = 1 if shun else -1
    da_xian: list[dict[str, Any]] = []
    for i in range(12):
        branch = (ming_branch + step * i) % 12
        start_age = ju + i * 10
        entry = {
            "order": i,
            "branch_idx": branch,
            "branch": C.BRANCHES[branch],
            "palace": palace_by_branch[branch]["name"],  # type: ignore[index]
            "start_age": start_age,
            "end_age": start_age + 9,
        }
        da_xian.append(entry)
        palace_by_branch[branch]["da_xian"] = {  # type: ignore[index]
            "start_age": start_age,
            "end_age": start_age + 9,
            "order": i,
        }

    # 命宫空宫借对宫主星
    for pal in palace_by_branch:
        assert pal is not None
        opposite = palace_by_branch[(pal["branch_idx"] + 6) % 12]
        assert opposite is not None
        if not pal["major"]:
            pal["borrowed_from"] = opposite["name"]
            pal["borrowed_major"] = [s["name"] for s in opposite["major"]]

    # 生年四化落宫
    def locate_star(star_name: str) -> dict[str, Any] | None:
        for pal in palace_by_branch:
            assert pal is not None
            for s in pal["stars"]:
                if s["name"] == star_name:
                    return {
                        "star": star_name,
                        "palace": pal["name"],
                        "branch": pal["branch"],
                        "brightness": s.get("brightness", ""),
                    }
        return None

    sihua_list = []
    for hua, star in sihua_map.items():
        loc = locate_star(star)
        if loc:
            sihua_list.append({"hua": hua, **loc})

    # 流年
    year_now = current_year or datetime.now().year
    ln_stem, ln_branch, ln_gz = cal.year_ganzhi(year_now)
    ln_sihua = dict(zip(C.SIHUA_KEYS, C.SIHUA[C.STEMS[ln_stem]]))
    ln_sihua_locs = []
    for hua, star in ln_sihua.items():
        loc = locate_star(star)
        if loc:
            ln_sihua_locs.append({"hua": hua, **loc})
    ln_palace = palace_by_branch[ln_branch]
    assert ln_palace is not None

    # 虚岁与当前大限
    current_age = year_now - lunar["year"] + 1
    current_daxian = next((d for d in da_xian if d["start_age"] <= current_age <= d["end_age"]), None)

    # 《全书》卷二安小限、安童限。虚岁一岁从起支本位数起。
    minor = None
    child = None
    if current_age >= 1:
        first = (10, 7, 4, 1)[ly_branch % 4]
        branch = (first + (current_age - 1) * (1 if gender_is_male else -1)) % 12
        minor = {"branch_idx": branch, "branch": C.BRANCHES[branch],
                 "palace": palace_by_branch[branch]["name"]}
        if current_age < ju:
            child = ("命宫", "财帛宫", "疾厄宫", "夫妻宫", "福德宫", "官禄宫")[current_age - 1]

    palaces = [palace_by_branch[(ming_branch - k) % 12] for k in range(12)]
    return {
        "name": name or "命主",
        "gender": gender,
        "birth": {
            "datetime": birth_dt.strftime("%Y-%m-%d %H:%M"),
            "solar": birth_dt.strftime("%Y年%m月%d日 %H:%M"),
            "text": birth_dt.strftime("%Y年%m月%d日 %H时%M分"),
            "hour_branch": C.BRANCHES[hour_idx],
            "hour_name": C.BRANCHES[hour_idx] + "时",
        },
        "lunar": {
            "year": lunar["year"],
            "month": lunar["month"],
            "day": lunar["day"],
            "is_leap": lunar["is_leap"],
            "month_name": lunar["month_name"],
            "day_name": lunar["day_name"],
            "year_gz": year_gz,
            "text": lunar["text"],
            "effective_month": eff_month,
        },
        "year_gz": year_gz,
        "yinyang": yinyang_label,
        "direction": "顺行" if shun else "逆行",
        "ming_branch": ming_branch,
        "shen_branch": shen_branch,
        "ming_gong": C.BRANCHES[ming_branch] + "宫",
        "shen_gong": C.BRANCHES[shen_branch] + "宫",
        "ming_branch_name": C.BRANCHES[ming_branch],
        "shen_branch_name": C.BRANCHES[shen_branch],
        "wuxing_ju": {"name": ju_name, "number": ju, "element": ju_element},
        "ming_zhu": C.MING_ZHU[ming_branch],
        "shen_zhu": C.SHEN_ZHU[ly_branch],
        "ziwei_branch": C.BRANCHES[ziwei_branch],
        "tianfu_branch": C.BRANCHES[tianfu_branch],
        "ziwei_pos": ziwei_branch,
        "tianfu_pos": tianfu_branch,
        "sihua": sihua_list,
        "da_xian": da_xian,
        "current_age": current_age,
        "current_daxian": current_daxian,
        "child_limit": child,
        "current_xiaoxian": minor,
        "liunian": {
            "stars": {s: C.BRANCHES[(ln_branch + off) % 12] for s, off in
                      (("天德", 9), ("月德", 0), ("丧门", 2), ("吊客", -2))},
            "year": year_now,
            "gz": ln_gz,
            "ming_palace": ln_palace["name"],
            "ming_branch": C.BRANCHES[ln_branch],
            "sihua": ln_sihua_locs,
        },
        "palaces_out": palaces,
        "palaces_by_branch": palace_by_branch,
        "stars_all": stars,
        "star_to_hua": star_to_hua,
        "brightness_map": {s: bright_map[s] for s in bright_map},
    }
