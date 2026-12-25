from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from ..textutil import sanitize_text
from . import bazi, liuyao, meihua, xingming

TECHNIQUE_LABELS = {
    "bazi": "八字命盘",
    "meihua": "梅花易数",
    "liuyao": "六爻问卦",
    "xingming": "姓名五格",
}


def calculate(technique: str, payload: dict[str, Any]) -> dict[str, Any]:
    if technique == "bazi":
        return bazi.calculate(payload)
    if technique == "meihua":
        return meihua.calculate(payload)
    if technique == "liuyao":
        return liuyao.calculate(payload)
    if technique == "xingming":
        return xingming.calculate(payload)
    raise ValueError(f"暂不支持该推演方式：{technique}")


def reading_title(technique: str, payload: dict[str, Any], result: dict[str, Any]) -> str:
    if technique == "bazi":
        return f"{result.get('name', '命主')}的八字命盘"
    if technique == "xingming":
        return f"{result.get('name', '')}的姓名五格"
    question = (result.get("question") or "").strip()
    if len(question) > 18:
        question = question[:18] + "…"
    if technique == "meihua":
        return f"梅花问占 {result.get('ben', {}).get('name', '')} {question}".strip()
    if technique == "liuyao":
        return f"六爻问占 {result.get('ben', {}).get('name', '')} {question}".strip()
    return f"{TECHNIQUE_LABELS.get(technique, technique)}推演"


def _fmt_sections(sections: list[dict[str, Any]]) -> str:
    parts = []
    for sec in sections:
        parts.append(f"## {sec.get('title', '')}\n{sec.get('content', '')}")
    return "\n\n".join(parts)


def result_context(result: dict[str, Any]) -> str:
    """将结构化推演结果压缩为给大模型参考的上下文。"""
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
            f"调候用神 {result['favorable'].get('tiaohou_stems')} 属 {result['favorable'].get('primary')} 扶抑参考 {result['favorable'].get('fuyi_elements')} 宜避 {result['favorable']['avoid']} 提示 {result['favorable'].get('caution')}",
            f"十神权重 {result['ten_gods']['weights']}",
            f"大运 {result['luck']['direction']} {result['luck']['start_text']} {cycles}",
            f"当前流年 {result['current_year']['year']}年 {result['current_year']['gz']} 主{result['current_year']['ten_god']}",
            "四柱明细 " + hidden,
            f"穷通宝鉴调候原文 {result.get('tiaohou', {}).get('title')} " + "".join(result.get("tiaohou", {}).get("paragraphs", [])[:1])[:500],
        ]
        return "\n".join(lines)
    if tech == "meihua":
        return "\n".join([
            f"所问 {result.get('question')} 起卦方式 {result.get('method_label')}",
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
    return ""


def full_formula_text(result: dict[str, Any]) -> str:
    return sanitize_text(_fmt_sections(result.get("sections", [])))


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
            "事业成败重在积累与选择，命盘只提供性格与节奏上的参照。"
        )
        title = "事业观察"
    elif any(k in q for k in ("感情", "婚姻", "恋爱", "伴侣", "对象", "桃花")):
        day_branch = res["pillars"][2]["branch"]
        body = (
            f"日支为{day_branch}，为命局配偶宫所在，藏干为"
            f"{'、'.join(h['stem'] + h['ten_god'] for h in res['pillars'][2]['hidden'])}。"
            f"{sections.get('十神心性', '')}\n\n"
            "感情之事重在沟通与彼此成全，命理所示仅为相处模式的倾向，不宜据此代替现实中的了解与选择。"
        )
        title = "感情观察"
    elif any(k in q for k in ("健康", "身体", "疾病", "睡眠")):
        fe = res["five_elements"]
        body = (
            f"五行个数为{'、'.join(f'{k}{v}' for k, v in fe['counts'].items())}，"
            f"力量以{fe['strongest']}最盛，{fe['weakest']}相对偏弱。"
            f"{sections.get('五行与喜用', '')}\n\n"
            "日常宜作息规律、饮食有节、适度运动。命理推演不能替代医学诊断，如有不适请及时就医。"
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
    if technique == "meihua":
        nums = [int(x) for x in re.findall(r"\d+", q)][:3]
        payload: dict[str, Any] = {"question": q, "method": "numbers" if len(nums) >= 2 else "time"}
        if len(nums) >= 2:
            payload["numbers"] = nums
        res = meihua.calculate(payload)
        return sanitize_text("以下为本地公式推演结果，当前未配置大模型接口。\n\n" + full_formula_text(res))
    if technique == "liuyao":
        res = liuyao.calculate({"question": q, "gender": (profile or {}).get("gender", "")})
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


def now_text() -> str:
    return datetime.now().strftime("%Y年%m月%d日 %H时%M分")
