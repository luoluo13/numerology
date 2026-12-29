from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any

from .. import calendar as cal
from . import constants as C

FUTOU_STEMS = {"甲", "己"}
UP_HEAD_GZ = {"甲子", "己卯", "甲午", "己酉"}
YUAN_LABELS = ("上元", "中元", "下元")


def parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return datetime.now()
    text = text.replace("T", " ").replace("年", "-").replace("月", "-").replace("日", " ")
    text = text.replace("/", "-").replace(".", "-").replace("：", ":")
    text = " ".join(text.split())
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError("起局时间格式应为 年-月-日 时:分")


def _all_terms(year_from: int, year_to: int) -> list[tuple[str, datetime]]:
    items: list[tuple[str, datetime]] = []
    for y in range(year_from, year_to + 1):
        items.extend(cal.solar_terms_of_year(y))
    items.sort(key=lambda item: item[1])
    return items


def _term_at(dt: datetime) -> tuple[str, datetime]:
    terms = _all_terms(dt.year - 1, dt.year + 1)
    current = terms[0]
    for name, tdt in terms:
        if tdt <= dt:
            current = (name, tdt)
        else:
            break
    return current


def _futou_date(d: date) -> date:
    for offset in range(10):
        dd = d - timedelta(days=offset)
        if cal.day_ganzhi(dd)[2][0] in FUTOU_STEMS:
            return dd
    return d


def _up_head_date(d: date) -> date:
    f = _futou_date(d)
    while cal.day_ganzhi(f)[2] not in UP_HEAD_GZ:
        f -= timedelta(days=5)
    return f


def _yuan_of_branch(branch: str) -> str:
    if branch in "子午卯酉":
        return "上元"
    if branch in "寅申巳亥":
        return "中元"
    return "下元"


def _effective_date(dt: datetime) -> date:
    return dt.date() + timedelta(days=1) if dt.hour >= 23 else dt.date()


def _dingju_chaibu(dt: datetime, ed: date) -> dict[str, Any]:
    name, tdt = _term_at(dt)
    fu = _futou_date(ed)
    fu_gz = cal.day_ganzhi(fu)[2]
    yuan = _yuan_of_branch(fu_gz[1])
    row = C.JU_TABLE[name]
    ju = row[YUAN_LABELS.index(yuan)]
    yinyang = "阳遁" if name in C.YANG_TERMS else "阴遁"
    return {
        "method": "chaibu",
        "method_label": "拆补法",
        "term": name,
        "term_time": tdt.strftime("%Y-%m-%d %H:%M"),
        "yuan": yuan,
        "futou": fu.isoformat(),
        "futou_gz": fu_gz,
        "sanyuan_head": _up_head_date(ed).isoformat(),
        "yin_yang": yinyang,
        "number": ju,
        "label": f"{yinyang}{ju}局",
        "status": "拆补定局",
        "status_kind": "chaibu",
        "run": False,
        "term_diff": (tdt.date() - fu).days,
    }


@lru_cache(maxsize=512)
def _dingju_zhirun_cached(ed: date) -> dict[str, Any] | None:
    s_target = _up_head_date(ed)
    terms = _all_terms(s_target.year - 14, s_target.year + 2)
    anchors: list[tuple[int, datetime]] = []
    for i, (_, tdt) in enumerate(terms):
        td = tdt.date()
        if td <= s_target and cal.day_ganzhi(td)[2] in UP_HEAD_GZ:
            anchors.append((i, tdt))
    if not anchors:
        return None
    i, t0 = anchors[-1]
    s_cur = t0.date()
    run = False
    assignments: dict[date, tuple[int, bool]] = {}
    while s_cur <= s_target and i < len(terms):
        assignments[s_cur] = (i, run)
        nxt = s_cur + timedelta(days=15)
        nxt_i = i + 1
        if (
            not run
            and nxt_i < len(terms)
            and terms[nxt_i][0] in ("夏至", "冬至")
            and (terms[nxt_i][1].date() - nxt).days >= 8
        ):
            assignments[nxt] = (i, True)
            s_cur = nxt + timedelta(days=15)
            i = nxt_i
            run = False
            continue
        s_cur = nxt
        i = nxt_i
        run = False
    if s_target not in assignments:
        return None
    term_idx, is_run = assignments[s_target]
    term_name, term_dt = terms[term_idx]
    term_date = term_dt.date()
    diff = (term_date - s_target).days
    fu = _futou_date(ed)
    fu_gz = cal.day_ganzhi(fu)[2]
    yuan = _yuan_of_branch(fu_gz[1])
    row = C.JU_TABLE[term_name]
    ju = row[YUAN_LABELS.index(yuan)]
    yinyang = "阳遁" if term_name in C.YANG_TERMS else "阴遁"
    if is_run:
        status = "闰奇"
        status_kind = "run"
    elif diff > 0:
        status = f"超神{diff}日"
        status_kind = "chaoren"
    elif diff < 0:
        status = f"接气{-diff}日"
        status_kind = "jieqi"
    else:
        status = "正授"
        status_kind = "zhengshou"
    return {
        "method": "zhirun",
        "method_label": "置闰法",
        "term": term_name,
        "term_time": term_dt.strftime("%Y-%m-%d %H:%M"),
        "yuan": yuan,
        "futou": fu.isoformat(),
        "futou_gz": fu_gz,
        "sanyuan_head": s_target.isoformat(),
        "yin_yang": yinyang,
        "number": ju,
        "label": f"{yinyang}{ju}局",
        "status": status,
        "status_kind": status_kind,
        "run": is_run,
        "term_diff": diff,
        "anchor": f"{terms[anchors[-1][0]][0]}{anchors[-1][1].strftime('%Y-%m-%d')}正授",
    }


def dingju(dt: datetime, method: str = "zhirun") -> dict[str, Any]:
    ed = _effective_date(dt)
    if method == "chaibu":
        return _dingju_chaibu(dt, ed)
    res = _dingju_zhirun_cached(ed)
    if res is None:
        res = _dingju_chaibu(dt, ed)
        res["method_label"] = "拆补法 置闰无锚点回退"
    return res


def _xun_of_gz(gz: str) -> tuple[str, str, int]:
    idx = next(i for i in range(60) if cal.ganzhi_of_index(i) == gz)
    start = idx - idx % 10
    head = cal.ganzhi_of_index(start)
    return head, C.JIA_XUN[head], idx - start


def _star_state(star: str, month_branch: str) -> str:
    element = C.STAR_ELEMENT.get(star, "土")
    table = C.STAR_STATE_BRANCHES[element]
    for state, branches in table.items():
        if month_branch in branches:
            return state
    return "休"


def _palace_of_branch(branch: str) -> int:
    return C.BRANCH_PALACE[branch]


def build_chart(dt: datetime, question: str = "", method: str = "zhirun", hour_branch: str | None = None) -> dict[str, Any]:
    fp = cal.get_four_pillars(dt)
    hour_source = "按起局时间"
    if hour_branch:
        text = str(hour_branch).strip()
        if text not in C.BRANCHES:
            raise ValueError("占时应为十二地支之一")
        hour_idx = C.BRANCHES.index(text)
        hour_stem_idx = (fp["day"]["stem"] % 5 * 2 + hour_idx) % 10
        fp = {
            **fp,
            "hour": {"stem": hour_stem_idx, "branch": hour_idx, "gz": C.STEMS[hour_stem_idx] + text},
        }
        hour_source = "手动指定"
    ju_info = dingju(dt, method)
    sign = 1 if ju_info["yin_yang"] == "阳遁" else -1
    ju = ju_info["number"]

    # 地盘三奇六仪
    di_gan: dict[int, str] = {}
    for k, stem in enumerate(C.YI_ORDER):
        palace = ((ju - 1) + sign * k) % 9 + 1
        di_gan[palace] = stem

    hour_gz = fp["hour"]["gz"]
    day_gz = fp["day"]["gz"]
    xun_head, xun_yi, hour_in_xun = _xun_of_gz(hour_gz)
    day_xun_head, _, _ = _xun_of_gz(day_gz)
    xun_palace = next(p for p, g in di_gan.items() if g == xun_yi)
    hour_stem = C.STEMS[fp["hour"]["stem"]]

    # 值符与值使
    if xun_palace == 5:
        zhifu_star = "天禽"
        zhishi_gate = "死门"
        anchor_ring_palace = 2
        zhifu_home = 5
        zhishi_home = 2
    else:
        zhifu_star = C.PALACES[xun_palace]["star"]
        zhishi_gate = C.PALACES[xun_palace]["gate"]
        anchor_ring_palace = xun_palace
        zhifu_home = xun_palace
        zhishi_home = xun_palace

    target_stem = xun_yi if hour_stem == "甲" else hour_stem
    target_raw = next(p for p, g in di_gan.items() if g == target_stem)
    target_palace = 2 if target_raw == 5 else target_raw

    # 九星转盘：阳阴皆依蓬任冲辅英芮禽柱心顺时针转，值符随时干
    anchor_idx = C.RING_INDEX[anchor_ring_palace]
    target_idx = C.RING_INDEX[target_palace]
    star_offset = (target_idx - anchor_idx) % 8
    star_at: dict[int, dict[str, Any]] = {}
    for j, home_palace in enumerate(C.RING):
        new_palace = C.RING[(j + star_offset) % 8]
        home_star = C.PALACES[home_palace]["star"]
        if home_palace == 2:
            if xun_palace == 5:
                # 旬首落中五，值符为天禽，寄坤二宫同转，天禽居主星位
                stars = ["天禽", "天芮"]
                tian_gans = [di_gan[5], di_gan[2]]
            else:
                stars = ["天芮", "天禽"]
                tian_gans = [di_gan[2], di_gan[5]]
        else:
            stars = [home_star]
            tian_gans = [di_gan[home_palace]]
        star_at[new_palace] = {"stars": stars, "tian_gan": tian_gans}

    # 八门转盘：值使随时支飞宫，阳顺阴逆，落中五寄坤二，余门顺时针布
    pos = (zhishi_home - 1 + sign * hour_in_xun) % 9 + 1
    if pos == 5:
        pos = 2
    gate_anchor_idx = C.RING_INDEX[zhishi_home]
    gate_target_idx = C.RING_INDEX[pos]
    gate_offset = (gate_target_idx - gate_anchor_idx) % 8
    gate_at: dict[int, str] = {}
    for j, home_palace in enumerate(C.RING):
        new_palace = C.RING[(j + gate_offset) % 8]
        gate_at[new_palace] = C.PALACES[home_palace]["gate"]

    # 八神：小值符随大值符，阳顺阴逆布八宫
    god_at: dict[int, str] = {}
    for k, god in enumerate(C.GODS):
        idx = (target_idx + sign * k) % 8
        god_at[C.RING[idx]] = god

    month_branch = C.BRANCHES[fp["month"]["branch"]]
    term_section = C.TERM_SECTION[ju_info["term"]]
    wang_gate = C.SECTION_WANG_GATE[term_section]
    hour_kong = C.XUN_KONG[xun_head]
    day_kong = C.XUN_KONG[day_xun_head]
    hour_kong_palaces = {_palace_of_branch(b) for b in hour_kong}
    day_kong_palaces = {_palace_of_branch(b) for b in day_kong}
    horse_branch = C.HORSE_BRANCH[C.BRANCHES[fp["hour"]["branch"]]]
    horse_palace = _palace_of_branch(horse_branch)

    palaces: list[dict[str, Any]] = []
    for p in range(1, 10):
        info = C.PALACES[p]
        is_center = p == 5
        star_slot = star_at.get(p, {"stars": [], "tian_gan": []})
        star_name = star_slot["stars"][0] if star_slot["stars"] else ""
        state = _star_state(star_name, month_branch) if star_name else ""
        gate = gate_at.get(p, "")
        palace_item: dict[str, Any] = {
            "gong": p,
            "name": info["name"],
            "trigram": info["trigram"],
            "direction": info["direction"],
            "element": info["element"],
            "di_gan": di_gan.get(p, ""),
            "tian_gan": star_slot["tian_gan"],
            "star": star_name,
            "stars": star_slot["stars"],
            "gate": gate,
            "god": god_at.get(p, ""),
            "is_center": is_center,
            "note": "天禽寄坤二宫，地盘干随天禽同转" if is_center else "",
            "star_state": state,
            "star_luck": C.STAR_LUCK.get(star_name, "") if star_name else "",
            "gate_luck": C.GATE_LUCK.get(gate, "") if gate else "",
            "gate_wang": bool(gate and gate == wang_gate),
            "kong": p in hour_kong_palaces,
            "day_kong": p in day_kong_palaces,
            "horse": p == horse_palace,
        }
        palaces.append(palace_item)

    return {
        "datetime": dt.strftime("%Y-%m-%d %H:%M"),
        "question": (question or "").strip(),
        "hour_source": hour_source,
        "pillars": {
            "year": fp["year"],
            "month": fp["month"],
            "day": fp["day"],
            "hour": fp["hour"],
        },
        "ju": ju_info,
        "sign": sign,
        "di_gan": di_gan,
        "xun": {
            "head": xun_head,
            "yi": xun_yi,
            "hour_in_xun": hour_in_xun,
            "palace": xun_palace,
            "kong": list(hour_kong),
            "day_kong": list(day_kong),
            "day_head": day_xun_head,
        },
        "zhifu": {
            "star": zhifu_star,
            "home_palace": zhifu_home,
            "home_name": C.PALACES[zhifu_home]["name"],
            "landed_palace": target_palace,
            "landed_name": C.PALACES[target_palace]["name"],
            "hour_gan": hour_stem,
            "target_stem": target_stem,
            "target_raw_palace": target_raw,
            "note": "时干落中五宫，寄坤二宫" if target_raw == 5 else "",
        },
        "zhishi": {
            "gate": zhishi_gate,
            "home_palace": zhishi_home,
            "home_name": C.PALACES[zhishi_home]["name"],
            "landed_palace": pos,
            "landed_name": C.PALACES[pos]["name"],
            "note": "旬首落中五宫，寄坤二宫" if xun_palace == 5 else ("值使飞临中五宫，寄坤二宫" if pos == 2 and ((zhishi_home - 1 + sign * hour_in_xun) % 9 + 1) == 5 else ""),
        },
        "solar": {
            "term": ju_info["term"],
            "term_time": ju_info["term_time"],
            "section": term_section,
            "wang_gate": wang_gate,
            "month_branch": month_branch,
            "month_gz": fp["month"]["gz"],
        },
        "horse": {"branch": horse_branch, "palace": horse_palace, "name": C.PALACES[horse_palace]["name"]},
        "palaces": palaces,
    }
