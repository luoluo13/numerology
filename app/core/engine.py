from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from ..textutil import sanitize_text
from . import bazi, daliuren, hepan, liuyao, meihua, qimen, xingming, ziwei

TECHNIQUE_LABELS = {
    "bazi": "八字命盘",
    "meihua": "梅花易数",
    "liuyao": "六爻问卦",
    "xingming": "姓名五格",
    "hepan": "双人合盘",
    "daliuren": "大六壬问卦",
    "ziwei": "紫微斗数",
    "qimen": "奇门遁甲",
}


def calculate(technique: str, payload: dict[str, Any]) -> dict[str, Any]:
    if "pet" in payload:
        from . import pets
        return pets.calculate(technique, payload)
    if technique == "bazi":
        return bazi.calculate(payload)
    if technique == "meihua":
        return meihua.calculate(payload)
    if technique == "liuyao":
        return liuyao.calculate(payload)
    if technique == "xingming":
        return xingming.calculate(payload)
    if technique == "hepan":
        return hepan.calculate(payload)
    if technique == "daliuren":
        return daliuren.calculate(payload)
    if technique == "ziwei":
        return ziwei.calculate(payload)
    if technique == "qimen":
        return qimen.calculate(payload)
    raise ValueError(f"暂不支持该推演方式：{technique}")


def reading_title(technique: str, payload: dict[str, Any], result: dict[str, Any]) -> str:
    if result.get("pet"):
        return f"{result['name']}的{TECHNIQUE_LABELS[technique]} · {result['pet']['label']}"
    if technique == "bazi":
        return f"{result.get('name', '命主')}的八字命盘"
    if technique == "ziwei":
        return f"{result.get('name', '命主')}的紫微命盘"
    if technique == "xingming":
        return f"{result.get('name', '')}的姓名五格"
    if technique == "hepan":
        return result.get("title") or "双人合盘"
    question = (result.get("question") or "").strip()
    if len(question) > 18:
        question = question[:18] + "…"
    if technique == "meihua":
        return f"梅花问占 {result.get('ben', {}).get('name', '')} {question}".strip()
    if technique == "liuyao":
        return f"六爻问占 {result.get('ben', {}).get('name', '')} {question}".strip()
    if technique == "daliuren":
        return f"六壬课 {result.get('keti', {}).get('name', '')} {question}".strip()
    if technique == "qimen":
        return f"奇门遁甲 {result.get('ju', {}).get('label', '')} {question}".strip()
    return f"{TECHNIQUE_LABELS.get(technique, technique)}推演"


def _fmt_sections(sections: list[dict[str, Any]]) -> str:
    parts = []
    for sec in sections:
        parts.append(f"## {sec.get('title', '')}\n{sec.get('content', '')}")
    return "\n\n".join(parts)


def result_context(result: dict[str, Any]) -> str:
    """将结构化推演结果压缩为给大模型参考的上下文。"""
    if result.get("pet"):
        from . import pets
        return pets.context(result)
    tech = result.get("technique")
    if tech == "bazi":
        pillars = " ".join(f"{p['label']}{p['stem']}{p['branch']}" for p in result.get("pillars", []))
        hidden = "；".join(
            f"{p['label']}{p['stem']}{p['branch']} 十神{p['ten_god']} 藏干{' '.join(h['stem'] + h['ten_god'] for h in p['hidden'])} 纳音{p['nayin']}"
            for p in result.get("pillars", [])
        )
        cycles = "；".join(
            f"{c['gz']} {c['start_age']}岁到{c['end_age']}岁 主{c['ten_god']} {c['start_year']}年起"
            for c in result.get("luck", {}).get("cycles", [])[:6]
        )
        lines = [
            f"姓名 {result.get('name')} 性别 {result.get('gender')} 出生 {result.get('birth', {}).get('text')}",
            f"四柱 {pillars}",
            f"日主 {result['day_master']['stem']}{result['day_master']['element']} 旺衰 {result['strength']['level']} 综合得分 {result['strength']['score']} 基础得分 {result['strength'].get('raw_score')}",
            "旺衰依据 " + "；".join(f"{b['label']}加{b['points']}分 {b['note']}" for b in result['strength'].get('basis', [])),
            f"五行个数 {result['five_elements']['counts']} 力量 {result['five_elements']['scores']}",
            f"调候用神 {result['favorable'].get('tiaohou_stems')} 属 {result['favorable'].get('tiaohou_elements')} 全局主用 {result['favorable'].get('primary')} 次用 {result['favorable'].get('secondary')} {result['favorable'].get('reason')} {result['favorable'].get('case_references')} 扶抑参考 {result['favorable'].get('fuyi_elements')} 宜避 {result['favorable']['avoid']} 提示 {result['favorable'].get('caution')}",
            f"十神权重 {result['ten_gods']['weights']}",
            f"大运 {result['luck']['direction']} {result['luck']['start_text']} {cycles}",
            f"当前流年 {result['current_year']['year']}年 {result['current_year']['gz']} 主{result['current_year']['ten_god']}",
            "四柱明细 " + hidden,
            f"调候分工 {result.get('tiaohou', {}).get('roles')}",
            *(f"《穷通宝鉴》{p['title']}第{p['line']}行 {p['text']}"
              for p in result.get("tiaohou", {}).get("passages", [])),
        ]
        return "\n".join(lines)
    if tech == "meihua":
        return "\n".join([
            f"所问 {result.get('question')} 起卦方式 {result.get('method_label')}",
            f"综合路径 {result.get('judgment', '')}",
            f"本卦 {result['ben']['name']} 卦辞 {result['ben']['gua_ci']} 卦意 {result['ben']['meaning']}",
            f"互卦 {result['hu']['name']} 变卦 {result['bian']['name']} 动爻 第{result['moving_line']}爻",
            f"体卦 {result['ti']['name']}{result['ti']['element']} 用卦 {result['yong']['name']}{result['yong']['element']}",
            f"体用关系 {result['relations']['ti_yong']['name']} 过程 {result['relations']['hu']['text']} 结果 {result['relations']['bian']['text']}",
            f"总体吉凶 {result['fortune']}",
        ])
    if tech == "liuyao":
        lines_txt = "；".join(
            f"第{ln['position']}爻 {ln['liushen']} {ln['liuqin']}{ln['stem']}{ln['branch']}{ln['element']}"
            + (" 动" if ln["moving"] else "") + (" 世" if ln["is_shi"] else "") + (" 应" if ln["is_ying"] else "")
            + (f" 化{ln['changed']['liuqin']}{ln['changed']['branch']}{ln['changed']['element']}" if ln.get("changed") else "")
            for ln in result["ben"]["lines"]
        )
        return "\n".join([
            f"所问 {result.get('question')}",
            f"本卦 {result['ben']['name']} 属{result['ben']['palace']}宫{result['ben']['palace_element']} {result['ben']['kind']} 世{result['ben']['shi']}爻 应{result['ben']['ying']}爻 变卦 {result['bian']['name']}",
            f"起卦日 {result['day']['date']} 日干 {result['day']['day_stem']} 月建 {result['day']['month_branch']}月属{result['day']['month_element']}",
            f"用神 {result['yong_shen']['liuqin']} {result['yong_shen']['line']['stem']}{result['yong_shen']['line']['branch']}{result['yong_shen']['element']} 月令状态 {result['yong_shen']['state']}",
            f"六爻 {lines_txt}",
            f"总体吉凶 {result['fortune']}",
        ])
    if tech == "daliuren":
        ke_txt = "；".join(
            f"第{k['idx']}课 {k['top']}乘{k['jiang']}加{'日干' if k['stem'] else k['bottom']} {k['rel']}"
            for k in result["ke"]
        )
        chuan_txt = "；".join(
            f"{c['label']}{c['branch']}乘{c['jiang']} 遁干{c['dun'] or '无'} {c['state']} 六亲{c['qin']}"
            + (" 空亡" if c["kong"] else "")
            for c in result["chuan"]
        )
        extra = "、".join(x["name"] for x in result.get("extra_keti", [])) or "无"
        time_info = result.get("time", {})
        yj = result.get("yuejiang", {})
        guiren = result.get("guiren", {})
        xun = result.get("xun", {})
        pillars_txt = time_info.get("pillars_text") or " ".join(
            f"{label}{time_info.get(key, '')}" for label, key in (("年", "year_gz"), ("月", "month_gz"), ("日", "day_gz"), ("时", "hour_gz"))
        )
        lines = [
            f"所问 {result.get('question')}",
            f"问事时间 {time_info.get('text', '')} 四柱 {pillars_txt} 占时 {time_info.get('hour', '')}时（{time_info.get('hour_source', '')}）",
            f"昼夜 {result.get('daynight', '')}占（{result.get('daynight_source', '')}） 月将 {yj.get('name', '')}（{yj.get('source', '')}）自{yj.get('term', '')}后",
            f"旬首 {xun.get('head', '')} 空亡 {''.join(xun.get('kong') or [])}",
            f"贵人 昼贵{guiren.get('day', '')} 夜贵{guiren.get('night', '')} 用{guiren.get('used', '')} 临{guiren.get('ground', '')} {guiren.get('direction', '')}",
            f"天地盘 {' '.join(g + '上' + t for g, t in result['tianpan'].items())}",
            f"四课 {ke_txt}",
            f"课体 {result['keti']['name']} 兼格 {extra}",
            f"三传 {chuan_txt}",
            f"取课法则 {result['keti']['rule']}",
        ]
        ys = result.get("yongshen") or {}
        if ys:
            lines.append(f"类神与用神 {ys.get('topic', '')} {ys.get('summary', '')}")
            for item in (ys.get("items") or [])[:5]:
                lines.append(f"类神 {item.get('text', '')} 评分{item.get('score', 0)}")
        bm = result.get("benming")
        if bm:
            lines.append(f"本命 {bm.get('ganzhi') or bm.get('branch')} {bm.get('text', '')} 评分{bm.get('score', 0)}")
        xn = result.get("xingnian")
        if xn:
            lines.append(f"行年 {xn.get('ganzhi') or xn.get('branch')} {xn.get('text', '')} 评分{xn.get('score', 0)}")
        wj = result.get("waijing")
        if isinstance(wj, dict) and wj.get("text"):
            lines.append(f"外应 {wj.get('text')} 只作旁证，以四课三传正断为主")
        lines.append(f"总体吉凶 {result.get('fortune')} 得分 {result.get('fortune_score')}")
        return "\n".join(lines)
    if tech == "xingming":
        grids = "；".join(
            f"{k}{v['number']}数 {v['name']} {v['level']} 属{v['element']}"
            for k, v in result["grids"].items()
        )
        return "\n".join([
            f"姓名 {result['name']} 姓 {result['surname']} 名 {result['given']}",
            f"笔画 {'、'.join(s['char'] + str(s['strokes']) + '画' for s in result['strokes'])}",
            f"五格 {grids}",
            f"三才 {result['sancai']['elements']} {result['sancai']['relations']} {result['sancai']['level']}",
            f"综合 {result['fortune']}",
        ])
    if tech == "hepan":
        persons = result.get("persons", {})
        pa = persons.get("a", {})
        pb = persons.get("b", {})
        dims = "；".join(
            f"{d.get('title')} {d.get('score')}分 权重{d.get('weight')}%"
            for d in result.get("dimensions", [])
        )
        def person_line(person: dict[str, Any]) -> str:
            pillars = " ".join(p.get("gz", "") for p in person.get("pillars", []))
            fav = person.get("favorable", {})
            return (
                f"{person.get('name')} {person.get('gender')} 出生{person.get('birth_text')} 四柱{pillars} "
                f"日主{person.get('day_master', {}).get('stem', '')}{person.get('day_master', {}).get('element', '')} "
                f"{person.get('strength', {}).get('level', '')} "
                f"主用{fav.get('primary')} 次用{fav.get('secondary')} 依据{fav.get('reason')} 调候{'、'.join(fav.get('tiaohou_stems') or [])} "
                f"忌{'、'.join(fav.get('avoid') or [])}"
            )
        rel = result.get("relations", {})
        rel_items = sorted(rel.get("items", []), key=lambda it: abs(float(it.get("weight") or 0)), reverse=True)
        items = "；".join(it.get("detail", "") for it in rel_items[:8])
        palace = result.get("palace", {})
        fortune = result.get("fortune", {})
        return "\n".join([
            f"合盘类型 {result.get('relation_type')} 综合得分 {result.get('score')} 等级 {result.get('level')}",
            f"甲主 {person_line(pa)}",
            f"乙主 {person_line(pb)}",
            f"分项 {dims}",
            f"五行互补 {result.get('wuxing', {}).get('summary', '')}",
            f"日主十神 甲视乙为{rel.get('day_master_relation', {}).get('a_sees_b', '')} 乙视甲为{rel.get('day_master_relation', {}).get('b_sees_a', '')} 日干{rel.get('day_stem', {}).get('detail', '')} 日支{rel.get('day_branch', {}).get('detail', '')}",
            f"四柱关系 {items}",
            f"双合与冲破 {rel.get('double', [])} 互补分明细 {result.get('wuxing', {}).get('support_details', [])}",
            f"{palace.get('title', '日支宫位')} {palace.get('summary', '')}",
            f"大运流年 {fortune.get('summary', '')}",
            f"要点 {'；'.join(result.get('highlights') or [])}",
            f"留意 {'；'.join(result.get('cautions') or [])}",
        ])
    if tech == "ziwei":
        palaces = result.get("palaces", [])
        palace_by_name = {p.get("name"): p for p in palaces}

        def pal_text(name: str) -> str:
            p = palace_by_name.get(name) or {}
            major = "、".join(
                s["name"] + (s.get("brightness") or "") + ("化" + s["sihua"] if s.get("sihua") else "")
                for s in p.get("major", [])
            ) or "无"
            lucky = "、".join(s["name"] for s in p.get("lucky", []))
            sha = "、".join(s["name"] for s in p.get("sha", []))
            extra = ""
            if lucky:
                extra += f" 吉星{lucky}"
            if sha:
                extra += f" 煞星{sha}"
            return f"{name}{p.get('stem', '')}{p.get('branch', '')} 主星{major}{extra}"

        sanfang = "；".join(pal_text(n) for n in ("命宫", "财帛宫", "官禄宫", "迁移宫"))
        all_palaces = "；".join(
            f"{p['name']}主星{'、'.join(s['name'] + (s.get('brightness') or '') + ('化' + s['sihua'] if s.get('sihua') else '') for s in p.get('major', [])) or '无'}"
            for p in palaces
        )
        sihua_txt = "；".join(
            f"化{h['hua']} {h['star']}落{h['palace']}{h['branch']}" for h in result.get("sihua", [])
        )
        patterns_txt = "；".join(
            f"{p['name']}（{p.get('level_label', '')}）{p.get('conditions', {})} {p.get('source', '')}"
            for p in result.get("patterns", [])
        ) or "未见常见成格"
        dx = result.get("current_daxian")
        dx_txt = (
            f"第{dx['order'] + 1}限 {dx['start_age']}至{dx['end_age']}岁 {dx['palace']}{dx['branch']}位"
            if dx else "未入大限"
        )
        ln = result.get("liunian", {})
        return "\n".join([
            f"姓名 {result.get('name')} 性别 {result.get('gender')} {result.get('yinyang')} 出生 {result.get('birth', {}).get('text')}",
            f"农历 {result.get('lunar', {}).get('text')} 时辰 {result.get('birth', {}).get('hour_name')} 年干支 {result.get('year_gz')}",
            f"命宫 {result.get('ming_branch_name')}宫 身宫 {result.get('shen_branch_name')}宫 五行局 {result.get('wuxing_ju', {}).get('name')} 命主 {result.get('ming_zhu')} 身主 {result.get('shen_zhu')} 紫微在{result.get('ziwei_branch')} 天府在{result.get('tianfu_branch')} 大限{result.get('direction')}",
            f"命宫三方四正 {sanfang}",
            f"十二宫主星 {all_palaces}",
            f"生年四化 {sihua_txt}",
            f"格局 {patterns_txt}",
            f"当前虚岁 {result.get('current_age')} 当前大限 {dx_txt}",
            f"小限 {result.get('current_xiaoxian')} 童限 {result.get('child_limit')} 流曜 {ln.get('stars')} 流年四化 {ln.get('sihua')}",
            f"当前流年 {ln.get('year')} {ln.get('gz')} 流年命宫在{ln.get('ming_palace', '')}{ln.get('ming_branch', '')}位",
        ])
    if tech == "qimen":
        ju = result.get("ju", {})
        solar = result.get("solar", {})
        xun = result.get("xun", {})
        zhifu = result.get("zhifu", {})
        zhishi = result.get("zhishi", {})
        palaces_txt = "；".join(
            f"{p['name']} 神{p['god']} 星{p['star']}{p.get('star_state', '')} 门{p['gate']} "
            f"天盘{'、'.join(p.get('tian_gan') or []) or '无'} 地盘{p['di_gan']} 评{p['score']}"
            + (f" 见{'、'.join(p['flags'])}" if p.get("flags") else "")
            for p in result.get("palaces", []) if not p.get("is_center")
        )
        patterns_txt = "；".join(
            f"{pat['name']}{pat['kind']}临{pat['palace']}" for pat in result.get("patterns", [])
        ) or "未见显著格局"
        ys = result.get("yongshen", {})
        ys_txt = "；".join(
            x.get("summary") or f"{x.get('name')} {x.get('gate', '')} {x.get('star', '')} 评分{x.get('score')}"
            for x in ys.get("palaces", [])[:3]
        )
        lucky_txt = "；".join(f"{p['name']}{p['direction']}方 {p['gate']}" for p in result.get("lucky", [])[:3])
        lines = [
            f"所问 {result.get('question') or '未填写'} 起局 {result.get('datetime')} {result.get('method')}",
            f"四柱 年{result['pillars']['year']['gz']} 月{result['pillars']['month']['gz']} 日{result['pillars']['day']['gz']} 时{result['pillars']['hour']['gz']}，占时{result['pillars']['hour']['gz']}时，{result.get('hour_source', '')}",
            f"节气 {solar.get('term')} {solar.get('term_time')} 属{solar.get('section')}节 旺门{solar.get('wang_gate')} 月建{solar.get('month_gz')}",
            f"定局 {ju.get('label')} {ju.get('yuan')} 符头{ju.get('futou_gz')} {ju.get('status')}",
            f"旬首 {xun.get('head')} 遁{xun.get('yi')} 空亡{''.join(xun.get('kong') or [])} 日空{''.join(xun.get('day_kong') or [])} 驿马{result.get('horse', {}).get('branch')}在{result.get('horse', {}).get('name')}",
            f"值符 {zhifu.get('star')} 本宫{zhifu.get('home_name')} 落{zhifu.get('landed_name')} 值使 {zhishi.get('gate')} 本宫{zhishi.get('home_name')} 落{zhishi.get('landed_name')}",
            f"九宫 {palaces_txt}",
            f"格局 {patterns_txt}",
            f"用神 {ys.get('topic')} {ys.get('desc')} 用神宫 {ys_txt}",
            f"吉方 {lucky_txt}",
        ]
        bm = result.get("benming")
        if bm:
            lines.append(
                f"本命年干 {bm.get('gan')} 落{bm.get('name')} 门{bm.get('gate')} 星{bm.get('star')} 神{bm.get('god')} "
                f"宫评{bm.get('score')} {bm.get('relation', '')} {bm.get('yongshen_relation', '')}"
            )
        direction = result.get("direction")
        if direction:
            lines.append(
                f"方位 {direction.get('text')} 属{direction.get('name')} 门{direction.get('gate')} 星{direction.get('star')} "
                f"神{direction.get('god')} 宫评{direction.get('score')} {direction.get('yongshen_relation', '')}"
            )
        if result.get("waijing"):
            lines.append(f"外应 {result.get('waijing')} 只作旁证，以正时正局主断")
        lines.extend([
            f"局评 {result.get('fortune', {}).get('label')} 得分 {result.get('fortune', {}).get('score')}",
            f"要点 {'；'.join(result.get('highlights') or [])} 留意 {'；'.join(result.get('cautions') or [])}",
        ])
        return "\n".join(lines)
    return ""


def full_formula_text(result: dict[str, Any]) -> str:
    return sanitize_text(_fmt_sections(result.get("sections", [])))


def build_resource_context(resources: dict[str, Any]) -> str:
    """把命例档案、推演记录与典籍阁检索结果整理为对话可用的资料上下文。"""
    parts: list[str] = []
    books = resources.get("books") or []
    if books:
        parts.append("典籍阁可查书目：" + "、".join(books))

    profiles = resources.get("profiles") or []
    profile_seq = {p["id"]: p.get("seq", index + 1) for index, p in enumerate(profiles)}
    if profiles:
        lines = []
        for p in profiles[:20]:
            note = f" 备注{sanitize_text(p['notes'])[:80]}" if p.get("notes") else ""
            lines.append(
                f"档案{p.get('seq', profile_seq.get(p['id'], p['id']))} 姓名{p.get('name', '')} 性别{p.get('gender', '')} "
                f"出生{p.get('birth_datetime', '')} 城市{p.get('city') or '未填'} "
                f"摘要{sanitize_text(p.get('bazi_summary') or '')[:120]}{note}"
            )
        parts.append("命例档案目录，可据此识别用户提到的档案：\n" + "\n".join(lines))

    focus = resources.get("focus_profile")
    focus_ctx = resources.get("focus_bazi_context") or ""
    if focus and focus_ctx and not resources.get("focus_bazi_is_session"):
        parts.append(
            f"用户提到的档案 {focus.get('name', '')} 的完整命盘资料：\n{focus_ctx}"
        )

    readings = resources.get("readings") or []
    if readings:
        lines = []
        for r in readings[:20]:
            linked = profile_seq.get(r.get("profile_id"), r.get("profile_id")) if r.get("profile_id") else "无"
            lines.append(
                f"记录{r.get('seq', r['id'])} 类型{TECHNIQUE_LABELS.get(r.get('technique', ''), r.get('technique', ''))} "
                f"标题{sanitize_text(r.get('title') or '')} 关联档案{linked} "
                f"摘要{sanitize_text(r.get('summary') or '')[:140]} 时间{r.get('created_at', '')}"
            )
        parts.append("推演记录目录，可据此定位用户提到的历史记录：\n" + "\n".join(lines))

    for r in resources.get("focus_readings") or []:
        ctx = r.get("context") or ""
        parts.append(
            f"已调取推演记录{r.get('seq', r['id'])}，类型{TECHNIQUE_LABELS.get(r.get('technique', ''), r.get('technique', ''))}，"
            f"标题{sanitize_text(r.get('title') or '')}，时间{r.get('created_at', '')}：\n{ctx}"
        )

    hits = resources.get("library_hits") or []
    if hits:
        lines = []
        for h in hits:
            lines.append(f"《{h.get('book', '')}》{h.get('title', '')} 第{h.get('line', '未标')}行 {h.get('snippet', '')}")
        parts.append("典籍阁检索到的相关原文，可据此引用并标明书名：\n" + "\n".join(lines))

    return "\n\n".join(parts)


def resource_reply(question: str, resources: dict[str, Any], profile: dict[str, Any] | None, technique: str) -> str | None:
    """本地推演模式下，根据问题从档案、记录、典籍三类资料中直接调取回答。"""
    q = (question or "").strip()
    profile_intent = any(k in q for k in ("档案", "命例", "命主资料", "我的资料", "我是谁", "有哪些人"))
    reading_intent = any(k in q for k in ("记录", "上次", "之前", "算过", "推演结果", "卦例", "那次", "最近算", "我的卦"))
    library_intent = any(k in q for k in (
        "典籍", "古籍", "原文", "书中", "查书", "穷通宝鉴", "滴天髓", "三命通会", "千里命稿",
        "皇极经世", "六壬大全", "奇门遁甲统宗", "遁甲演义", "烟波钓叟歌",
    ))
    if not (profile_intent or reading_intent or library_intent):
        return None

    blocks: list[str] = []
    if profile_intent:
        profiles = resources.get("profiles") or []
        if profiles:
            lines = ["以下为命例档案中查到的资料："]
            for p in profiles[:10]:
                lines.append(
                    f"档案{p.get('seq', p['id'])}，{p.get('name', '')}，{p.get('gender', '')}，"
                    f"出生{p.get('birth_datetime', '')}，城市{p.get('city') or '未填'}，"
                    f"{p.get('bazi_summary') or ''}"
                )
            focus = resources.get("focus_profile")
            if focus and resources.get("focus_bazi_context"):
                lines.append(f"{focus.get('name', '')}的完整命盘：\n{resources['focus_bazi_context']}")
            blocks.append("\n".join(lines))
        else:
            blocks.append("命例档案中还没有记录，可以先在命例档案页建立档案。")

    if reading_intent:
        focus_readings = resources.get("focus_readings") or []
        if focus_readings:
            lines = ["以下为从推演记录中调取的资料："]
            for r in focus_readings[:2]:
                lines.append(
                    f"记录{r.get('seq', r['id'])}，{TECHNIQUE_LABELS.get(r.get('technique', ''), r.get('technique', ''))}，"
                    f"{r.get('title', '')}。\n{r.get('context', '')}"
                )
            blocks.append("\n".join(lines))
        else:
            readings = resources.get("readings") or []
            if readings:
                lines = ["推演记录目录如下："]
                for r in readings[:10]:
                    lines.append(
                        f"记录{r.get('seq', r['id'])}，{TECHNIQUE_LABELS.get(r.get('technique', ''), r.get('technique', ''))}，"
                        f"{r.get('title', '')}，{r.get('created_at', '')}"
                    )
                blocks.append("\n".join(lines))
            else:
                blocks.append("目前还没有推演记录，可以先在推演台完成一次排盘或起卦。")

    if library_intent:
        hits = resources.get("library_hits") or []
        if any(k in q for k in ("哪些书", "有什么书", "书目", "典籍目录", "书单")):
            books = resources.get("books") or []
            if books:
                blocks.append("典籍阁现藏典籍如下：" + "、".join(books))
            else:
                blocks.append("典籍阁暂未加载到典籍文本。")
        elif hits:
            lines = ["以下为典籍阁检索到的相关原文："]
            for h in hits:
                lines.append(f"《{h.get('book', '')}》{h.get('title', '')} 第{h.get('line', '未标')}行 {h.get('snippet', '')}")
            blocks.append("\n".join(lines))
        else:
            blocks.append("典籍阁中未检索到与问题直接相关的段落，可以换一个关键词再试，或在典籍阁页面按书名检索。")

    if not blocks:
        return None
    return sanitize_text("\n\n".join(blocks))


# ---------- 无 API 时的本地对话推演 ----------

def _extract_birth(text: str) -> dict[str, Any] | None:
    m = re.search(r"(\d{4})\s*[年\-\.]\s*(\d{1,2})\s*[月\-\.]\s*(\d{1,2})\s*日?\s*(\d{1,2})?\s*[时点:：]?\s*(\d{1,2})?", text)
    if not m:
        return None
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hour = int(m.group(4)) if m.group(4) else 12
    minute = int(m.group(5)) if m.group(5) else 0
    if not (1900 <= year <= 2100 and 1 <= month <= 12 and 0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    try:
        datetime(year, month, day, hour, minute)
    except ValueError:
        return None
    gender = "女" if "女" in text else "男"
    name_m = re.search(r"(?:叫|姓名是|名字是|我是)\s*([\u4e00-\u9fff]{2,4})", text)
    name = name_m.group(1) if name_m and name_m.group(1) not in ("女生", "男生") else "命主"
    return {"name": name, "gender": gender, "birth_datetime": f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}"}


def _bazi_offline_answer(profile: dict[str, Any] | None, question: str) -> str:
    payload = None
    if profile:
        payload = {
            "name": profile.get("name"),
            "gender": profile.get("gender"),
            "birth_datetime": profile.get("birth_datetime"),
            "calendar": profile.get("calendar"),
            "city": profile.get("city", ""),
        }
    else:
        payload = _extract_birth(question)
    if not payload:
        return sanitize_text(
            "当前处于本地推演模式，尚未配置大模型接口。\n\n"
            "若要推演八字，请先在命例档案中建立出生档案，或直接告诉我出生年月日时与性别，"
            "例如 1990年6月15日10点30分 男。\n\n"
            "也可以切换到梅花易数、六爻问卦或姓名五格，直接进行公式化快速推演。"
        )
    try:
        res = bazi.calculate(payload)
    except ValueError as exc:
        return sanitize_text(f"出生信息无法排盘：{exc}")
    sections = {s["title"]: s["content"] for s in res["sections"]}
    q = question or ""
    if any(k in q for k in ("性格", "脾气", "心性", "个性", "特点")):
        body = sections.get("十神心性", "") + "\n\n" + sections.get("命局总览", "")
        title = "十神与心性"
    elif any(k in q for k in ("财运", "钱", "财", "收入", "理财")):
        gods = res["ten_gods"]["weights"]
        cai = round(gods.get("正财", 0) + gods.get("偏财", 0), 2)
        fav = "、".join(res["favorable"].get("primary") or res["favorable"]["elements"])
        body = (
            f"命局中财星力量合计约{cai}分。{sections.get('五行与喜用', '')}\n\n"
            f"结合取用{fav}来看，求财宜顺势而为，选择与自身所长相符的方向，稳中积累。"
            "命理中的财星只示资源与机会的倾向，现实中的收入仍取决于能力、选择与努力。"
        )
        title = "财运观察"
    elif any(k in q for k in ("事业", "工作", "职业", "官", "升职", "创业")):
        gods = res["ten_gods"]["weights"]
        guan = round(gods.get("正官", 0) + gods.get("七杀", 0), 2)
        body = (
            f"命局中官杀力量合计约{guan}分。{sections.get('命局总览', '')}\n\n"
            f"取用五行为{'、'.join(res['favorable'].get('primary') or res['favorable']['elements'])}，职业环境与行事方式可多参考这一方向。"
            "事业成败重在积累与选择，宜依命局节奏顺势布局。"
        )
        title = "事业观察"
    elif any(k in q for k in ("感情", "婚姻", "恋爱", "伴侣", "对象", "桃花")):
        day_branch = res["pillars"][2]["branch"]
        body = (
            f"日支为{day_branch}，为命局配偶宫所在，藏干为"
            f"{'、'.join(h['stem'] + h['ten_god'] for h in res['pillars'][2]['hidden'])}。"
            f"{sections.get('十神心性', '')}\n\n"
            "感情之事重在沟通与彼此成全，可依命局所示相处模式择善而从。"
        )
        title = "感情观察"
    elif any(k in q for k in ("健康", "身体", "疾病", "睡眠")):
        fe = res["five_elements"]
        body = (
            f"五行个数为{'、'.join(f'{k}{v}' for k, v in fe['counts'].items())}，"
            f"力量以{fe['strongest']}最盛，{fe['weakest']}相对偏弱。"
            f"{sections.get('五行与喜用', '')}\n\n"
            "日常宜作息规律、饮食有节、适度运动，顺应五行偏枯调养身心。"
        )
        title = "身心调养"
    elif any(k in q for k in ("大运", "流年", "运势", "今年", "明年", "未来")):
        body = sections.get("大运走势", "")
        title = "大运与流年"
    else:
        body = "\n\n".join([
            sections.get("命局总览", ""),
            sections.get("五行与喜用", ""),
            sections.get("十神心性", ""),
            sections.get("大运走势", ""),
        ])
        title = "命局概览"
    return sanitize_text(
        f"以下为本地公式推演结果，当前未配置大模型接口，内容依据传统命理规则生成。\n\n## {title}\n{body}\n\n"
        + full_formula_text({"sections": [s for s in res["sections"] if s["title"] in ("调候用神", "典籍参证")]})
    )


def offline_reply(question: str, profile: dict[str, Any] | None, technique: str) -> str:
    q = (question or "").strip()
    if technique == "bazi":
        return _bazi_offline_answer(profile, q)
    if technique == "ziwei":
        payload = None
        if profile:
            payload = {
                "name": profile.get("name"),
                "gender": profile.get("gender"),
                "birth_datetime": profile.get("birth_datetime"),
            }
        else:
            payload = _extract_birth(q)
        if not payload:
            return sanitize_text(
                "当前处于本地推演模式，尚未配置大模型接口。\n\n"
                "若要推演紫微斗数，请先指定命主档案，或直接告诉我出生年月日时与性别，"
                "例如 1990年6月15日10点30分 男。"
            )
        try:
            res = ziwei.calculate(payload)
        except ValueError as exc:
            return sanitize_text(f"出生信息无法排盘：{exc}")
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "hepan":
        return sanitize_text(
            "合盘分析需要同时读取两位命主档案。请前往快速推演，选择合盘分析，分别选定甲主与乙主后即可生成本地公式合盘。"
            "若已配置大模型接口，也可以在合盘结果页点击请玄枢解读，获得更细腻的相处建议。"
        )
    if technique == "meihua":
        ask = q
        payload: dict[str, Any] = {"question": q, "method": "time"}
        m = re.search(r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?\s*(?:(\d{1,2})[:时点](\d{1,2})?)?", q)
        matched = False
        if m:
            y, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4)) if m.group(4) else 12
            mi = int(m.group(5)) if m.group(5) else 0
            try:
                payload["datetime"] = datetime(y, mo, dd, hh, mi).strftime("%Y-%m-%d %H:%M")
                ask = (q[: m.start()] + q[m.end():]).strip(" ，,。、") or q
                matched = True
            except ValueError:
                matched = False
        if not matched:
            nums = [int(x) for x in re.findall(r"\d+", q)][:3]
            payload = {"question": q, "method": "numbers" if len(nums) >= 2 else "time"}
            if len(nums) >= 2:
                payload["numbers"] = nums
        else:
            payload["question"] = ask
        res = meihua.calculate(payload)
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "liuyao":
        res = liuyao.calculate({"question": q, "gender": (profile or {}).get("gender", "")})
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "daliuren":
        payload: dict[str, Any] = {"question": q}
        if profile:
            if profile.get("birth_datetime"):
                payload["birth_datetime"] = profile["birth_datetime"]
            if profile.get("gender"):
                payload["gender"] = profile["gender"]
            if profile.get("name"):
                payload["name"] = profile["name"]
        ask = q
        m = re.search(r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?\s*(?:(\d{1,2})[:时点](\d{1,2})?)?", q)
        if m:
            y, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4)) if m.group(4) else 12
            mi = int(m.group(5)) if m.group(5) else 0
            try:
                payload["datetime"] = datetime(y, mo, dd, hh, mi).strftime("%Y-%m-%d %H:%M")
                ask = (q[: m.start()] + q[m.end():]).strip(" ，,。、") or q
                payload["question"] = ask
            except ValueError:
                pass
        try:
            res = daliuren.calculate(payload)
        except ValueError as exc:
            return sanitize_text(f"起课信息有误：{exc}")
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "qimen":
        ask = q
        payload = {"question": q, "method": "chaibu" if "拆补" in q else "zhirun"}
        if profile:
            if profile.get("birth_datetime"):
                payload["birth_datetime"] = profile["birth_datetime"]
            if profile.get("name"):
                payload["name"] = profile["name"]
        m = re.search(r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?\s*(?:(\d{1,2})[:时点](\d{1,2})?)?", q)
        if m:
            y, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4)) if m.group(4) else 12
            mi = int(m.group(5)) if m.group(5) else 0
            try:
                payload["datetime"] = datetime(y, mo, dd, hh, mi).strftime("%Y-%m-%d %H:%M")
                ask = (q[: m.start()] + q[m.end():]).strip(" ，,。、") or q
                payload["question"] = ask
            except ValueError:
                pass
        try:
            res = qimen.calculate(payload)
        except ValueError as exc:
            return sanitize_text(f"起局信息有误：{exc}")
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "xingming":
        name = ""
        m = re.search(r"(?:叫|姓名是?|名字是?|名为|测算|算一下|看看)\s*([\u4e00-\u9fff]{2,4})", q)
        if m:
            name = m.group(1)
        elif re.fullmatch(r"[\u4e00-\u9fff]{2,4}", q):
            name = q
        elif profile and len(profile.get("name") or "") >= 2:
            name = profile["name"]
        if not name:
            return sanitize_text("请告诉我需要推演的姓名，例如 王明轩，并可在快速推演中补充生僻字的康熙笔画。")
        try:
            res = xingming.calculate({"name": name})
        except ValueError as exc:
            return sanitize_text(str(exc))
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    return sanitize_text("当前未配置大模型接口，请前往设置填写兼容 OpenAI 的接口地址与密钥，或使用快速推演进行公式化排盘。")
