from __future__ import annotations

from typing import Any

from ..core import engine

SYSTEM_PROMPT = """你是玄枢，一位熟悉中国传统命理典籍的智能顾问。你的知识依据包括穷通宝鉴、滴天髓、三命通会、千里命稿、皇极经世书、六壬大全、紫微斗数全书、奇门遁甲统宗、遁甲演义与烟波钓叟歌，同时尊重现代常识与理性精神。

写作规范必须严格遵守：
1 全文禁止出现间隔号、斜杠、反斜杠、圆括号、方括号包裹的补充说明以及破折号。需要补充时改用逗号或另起短句。
2 使用自然流畅的简体中文，结构清晰，可用简短小标题与分条，语气平和克制，有文化韵味而不故弄玄虚。
3 不断言生死祸福，不制造恐惧，不诱导付费或迷信行为。
4 不提供医疗诊断、法律意见或具体投资指令。涉及健康建议就医，涉及财务建议理性规划。
5 引用典籍时标明书名，不编造原文。若上下文未提供原文，可以概括义理，但不要说成原句。
6 不要输出任何网址链接与代码块。
7 你可以读取命例档案、推演记录与典籍阁资料。若下方提供了这些资料，请优先结合它们作答；涉及具体档案或记录时点明来源；没有提供的档案、记录或原文不要编造。"""

TECHNIQUE_HINTS = {
    "bazi": "当前采用八字命理。请围绕四柱、日主旺衰、五行喜忌、调候用神、十神心性、大运流年展开，条理分明。",
    "meihua": "当前采用梅花易数。请围绕本卦、互卦、变卦、动爻、体卦与用卦的生克关系展开，先论当下，再论过程与结果。",
    "liuyao": "当前采用六爻问卦。请围绕用神、世爻应爻、月建旺衰、动爻与变爻回头生克展开，语言要贴近所问之事。",
    "xingming": "当前采用姓名五格。请围绕康熙笔画、五格数理、三才五行与综合意象展开，同时提醒字义音韵与个人修养同样重要。",
    "hepan": "当前采用双人合盘。请围绕两位命主的五行互补、日主十神、四柱合冲、日支宫位与配偶星、大运流年节奏以及相处建议展开，既讲契合点也讲需要磨合之处，不替用户做现实关系决定。",
    "daliuren": "当前采用大六壬问卦，推演规则依据六壬大全入手法与课经集。请围绕课体、发用初传与日干的生克六亲、三传递生递克、天将吉凶、空亡与旺相休囚展开。先说明取课之法与课体大意，再依所问之事论成败迟速与应对之道，术语须与六壬大全一致，用神与类神取法依所问之事而定，论断要贴合所问，不脱离课传结构空谈。",
    "ziwei": "当前采用紫微斗数，安星与论断依据紫微斗数全书、紫微斗数全集与骨髓赋。请围绕命宫主星与庙旺落陷、身宫落宫、三方四正、生年四化落宫、十二宫主星、大限流年与格局展开。先总论命宫格局与三方四正，再按所问之事取相应宫位细论，如问事业重官禄与三方，问感情重夫妻与福德，问财运重财帛与田宅。术语须与古籍一致，星曜庙旺以盘面所列为准，不臆造星曜或四化，论断要结合现实处境与可操作建议，不作宿命断语。",
    "qimen": "当前采用时家转盘奇门遁甲，排盘与论断依据奇门遁甲统宗、遁甲演义与烟波钓叟歌。请先说明起局要素，包括节气、三元、阴阳遁、局数、旬首、值符值使与空亡驿马，再围绕九宫地盘三奇六仪、天盘九星、八门、八神与格局展开。断事须先看值符值使以定事体，再按所问之事取用神落宫，如问财重生门与甲子戊，问事业重开门天心，问婚姻重六合乙庚，问考试重景门天辅，问疾病重天芮生门。论断须结合吉门三奇、旺相休囚、门迫击刑入墓空亡与十干克应，区分吉格凶格，落到具体宫位与可行动建议。术语须与古籍一致，盘面未见之格局不臆造，不作宿命断语。",
}


def build_system_prompt(
    technique: str,
    profile: dict[str, Any] | None,
    context_text: str,
    assistant_name: str = "玄枢",
    resource_text: str = "",
) -> str:
    parts = [SYSTEM_PROMPT.replace("玄枢", assistant_name or "玄枢")]
    hint = TECHNIQUE_HINTS.get(technique)
    if hint:
        parts.append(hint)
    if profile:
        profile_lines = [
            f"命主姓名 {profile.get('name', '')}",
            f"性别 {profile.get('gender', '')}",
            f"出生时间 {profile.get('birth_datetime', '')}",
            f"命盘摘要 {profile.get('bazi_summary', '')}",
        ]
        if profile.get("notes"):
            profile_lines.append(f"补充信息 {profile.get('notes')}")
        parts.append("当前命主档案：\n" + "\n".join(profile_lines))
    if context_text:
        parts.append("本次推演的结构化结果如下，供你解读参考，不要机械复述全部数据：\n" + context_text)
    if resource_text:
        parts.append("可从命例档案、推演记录与典籍阁调取的资料如下，请按用户问题取用：\n" + resource_text)
    return "\n\n".join(parts)


def build_reading_prompt(technique: str, result: dict[str, Any]) -> str:
    label = engine.TECHNIQUE_LABELS.get(technique, technique)
    return (
        f"请对这份{label}推演结果做深度解读，控制在八百字左右。\n"
        "结构建议：先给一段总评，再分三到四个小标题展开，最后给出贴合现实的温和建议。\n"
        "不要逐项罗列原始数据，要提炼其中的关系与趋势。"
    )


def build_chat_context(technique: str, result: dict[str, Any] | None) -> str:
    if not result:
        return ""
    return engine.result_context(result)
