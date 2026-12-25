"""合盘子模块：生成分节报告、相处建议与典籍参证。"""

from __future__ import annotations

from typing import Any

from ...knowledge import library
from ...textutil import sanitize_text


def _pillars_text(person: dict[str, Any]) -> str:
    return " ".join(p.get("gz", "") for p in person.get("pillars", []))


def _pct_text(pct: dict[str, Any]) -> str:
    return "、".join(f"{el}{pct.get(el, 0)}%" for el in ["木", "火", "土", "金", "水"])


def _relation_lines(relations: dict[str, Any], limit: int = 10) -> str:
    items = relations.get("items", [])
    if not items:
        return "双方四柱之间未见明显天干五合、地支六合与冲刑害。"
    ordered = sorted(items, key=lambda it: abs(float(it.get("weight") or 0)), reverse=True)
    lines = [it.get("detail", "") for it in ordered[:limit] if it.get("detail")]
    if len(ordered) > limit:
        lines.append(f"另有{len(ordered) - limit}处次要关系未逐一列出")
    return "；".join(lines) + "。"


def _tips(a: dict[str, Any], b: dict[str, Any], wuxing: dict[str, Any], relations: dict[str, Any], palace: dict[str, Any], fortune: dict[str, Any], relation_type: str) -> list[str]:
    tips: list[str] = []
    if int(wuxing.get("score", 0)) < 65:
        tips.append("双方五行喜用互补偏弱，可多了解对方需要的情绪支持与生活节奏，主动补位而非要求对方改变。")
    else:
        tips.append("双方五行有互补基础，可把各自擅长的事分工，让优势真正落到日常。")
    if int(relations.get("score", 0)) < 65:
        tips.append("四柱合冲较明显，争执时先暂停对抗，等情绪平稳后再讨论具体事项，避免翻旧账。")
    else:
        tips.append("四柱合冲不重，遇到分歧时宜及时说明感受与期待，不让小误会累积。")
    romantic = relation_type in ("情侣", "婚姻", "通用")
    if romantic:
        if int(palace.get("score", 0)) < 65:
            tips.append("日支与配偶宫互动有张力，宜明确边界与期待，避免用猜测代替表达。")
        else:
            tips.append("日支宫位互动较和顺，可多创造共同相处的固定时刻，稳固情感连接。")
    else:
        if int(palace.get("score", 0)) < 65:
            tips.append("日支宫位互动有张力，宜明确分工与相处边界，避免用猜测代替表达。")
        else:
            tips.append("日支宫位互动较和顺，可多创造共同协作的固定节奏，让配合更顺畅。")
    if int(fortune.get("score", 0)) < 65:
        tips.append("当前运势节奏不完全同步，重大决定宜分阶段推进，给彼此留出调整时间。")
    else:
        tips.append("当前运势节奏大体协调，适合把共同目标拆成可执行的小步骤，稳步推进。")
    if relation_type in ("情侣", "婚姻"):
        tips.append("感情经营重在稳定沟通与共同生活细节，合盘只作参照，不能替代现实中的了解与选择。")
    elif relation_type == "合作":
        tips.append("合作共事宜先明确分工、权责与利益分配，再谈默契，重要约定建议落在书面。")
    elif relation_type == "亲子":
        tips.append("亲子相处宜尊重成长节奏与独立空间，避免用命理标签限定孩子的发展。")
    elif relation_type == "朋友":
        tips.append("朋友相处宜保持分寸与互助边界，不必过度绑定，也不必以命理判定缘分深浅。")
    else:
        tips.append("相处之道在于坦诚沟通、尊重差异与共同承担，合盘仅提供传统文化视角的参考。")
    return tips


def build_sections(
    a: dict[str, Any],
    b: dict[str, Any],
    wuxing: dict[str, Any],
    relations: dict[str, Any],
    palace: dict[str, Any],
    fortune: dict[str, Any],
    scoring: dict[str, Any],
    relation_type: str,
) -> list[dict[str, Any]]:
    dims_text = "；".join(
        f"{d['title']}得分{d['score']}分，权重{d['weight']}%" for d in scoring.get("dimensions", [])
    )
    overview = (
        f"{scoring.get('summary', '')}{dims_text}。"
        f"本次合盘类型为{relation_type}，重点观察五行互补、日主十神、四柱合冲、日支宫位与当前运势节奏。"
        "合盘结论属于传统文化视角，仅供理解彼此差异与相处模式，不应替代现实中的沟通与选择。"
    )

    chart_text = (
        f"{a['name']}，{a['gender']}，{a['birth_text']}，四柱为{_pillars_text(a)}。"
        f"日主{a['day_master']['stem']}{a['day_master']['element']}，{a['strength']['level']}，"
        f"喜用{'、'.join(a['favorable']['elements'])}，调候取{'、'.join(a['favorable']['tiaohou_stems']) or '扶抑喜用'}。"
        f"{b['name']}，{b['gender']}，{b['birth_text']}，四柱为{_pillars_text(b)}。"
        f"日主{b['day_master']['stem']}{b['day_master']['element']}，{b['strength']['level']}，"
        f"喜用{'、'.join(b['favorable']['elements'])}，调候取{'、'.join(b['favorable']['tiaohou_stems']) or '扶抑喜用'}。"
    )

    shared_fav = "、".join(wuxing.get("shared_favorable") or []) or "无重叠"
    shared_avoid = "、".join(wuxing.get("shared_avoid") or [])
    avoid_text = f"双方无共同所忌。" if not shared_avoid else f"双方共同所忌为{shared_avoid}。"
    wuxing_text = (
        f"{wuxing.get('summary', '')}"
        f"{a['name']}五行分布为{_pct_text(wuxing.get('pct_a', {}))}；"
        f"{b['name']}五行分布为{_pct_text(wuxing.get('pct_b', {}))}。"
        f"共同喜用为{shared_fav}，{avoid_text}"
    )

    relations_text = f"{relations.get('summary', '')}{_relation_lines(relations)}"
    palace_text = f"{palace.get('summary', '')}"
    fortune_text = f"{fortune.get('summary', '')}"

    tips = _tips(a, b, wuxing, relations, palace, fortune, relation_type)
    tips_text = "\n".join(f"{i + 1} {tip}" for i, tip in enumerate(tips))

    sections: list[dict[str, Any]] = [
        {"title": "合盘总览", "content": overview},
        {"title": "双方命局要点", "content": chart_text},
        {"title": "五行互补", "content": wuxing_text},
        {"title": "日主与四柱合冲", "content": relations_text},
        {"title": palace.get("title") or "日支宫位", "content": palace_text},
        {"title": "大运流年同步", "content": fortune_text},
        {"title": "相处建议", "content": tips_text},
    ]

    romantic = relation_type in ("情侣", "婚姻", "通用")
    try:
        if romantic:
            hits = library.search("夫妻聚会", limit=1)
            if not hits:
                hits = library.search("夫妻", limit=1)
        else:
            hits = library.search("论支元六合", limit=1)
            if not hits:
                hits = library.search("六合", limit=1)
    except Exception:
        hits = []
    if hits:
        refs = []
        for hit in hits[:1]:
            snippet = sanitize_text(hit.get("snippet", ""))
            if len(snippet) > 220:
                snippet = snippet[:220] + "…"
            refs.append(f"《{hit.get('book', '')}》{hit.get('title', '')}：{snippet}")
        principle = "合冲情性与夫妻宫位之理" if romantic else "合冲情性与日支宫位之理"
        sections.append({
            "title": "典籍参证",
            "content": "；".join(refs) + f"。典籍所论重在{principle}，可作观察参考，不宜机械套断。",
            "source": hits[0].get("book", "三命通会"),
        })
    return sections
