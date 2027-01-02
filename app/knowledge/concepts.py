"""检索概念。关联词用于找原文，不代表取用相同或可以互换。"""
import re

# 每组首词为索引标签。反向材料也应进入候选，交给原文条件判别。
_GROUPS = """
旺衰 身旺 身强 身弱 日主强 日主弱 强弱 太旺 旺极 衰弱 得令 失令
根气 通根 不通根 无根 有根 根浅 根深 虚浮 浮而 枯浮
逆势 逆其气势 逆其性 逆其势 不利 反受 反成 反为 反凶 刑耗 反而不顺
顺势 顺其流 顺其势 从势 顺其气 顺逆 可顺不可逆
取用 用神 取用 喜用 用什么 用何 忌神 为用 为病 为药
调候 寒暖 燥湿 寒湿 燥烈 暖局 解冻 炎热 严寒
财星 求财 钱财 收入 赚钱 财运 正财 偏财 财多 身弱财多 担财 任财
官禄 事业 工作 职业 升职 仕途 功名 官职 官星 正官 官禄宫 官禄主
婚配 婚姻 婚恋 配偶 夫妻 夫星 妻星 婚事 嫁娶 感情 姻缘
子息 子女 儿女 子嗣 子孙
迁移 搬家 迁居 外出 出门 远行 出行 行人 驿马
考试 科举 科甲 学业 求学 文昌 读书
七杀 七煞 偏官 制杀 杀印 杀重
伤官 伤官见官 伤官佩印 伤官配印 伤官生财
会照 三方四正 三合 对宫 拱照 夹拱 冲照
星曜 庙旺 庙陷 入庙 落陷
四化 化禄 化权 化科 化忌 禄权科忌
行限 大限 小限 限运 岁限 限行
岁运 大运 交运 岁运 运程 行运 运途 流年 太岁
动爻 爻动 变爻 变卦 动变 回头克 回头生
旬空 空亡 落空 填实 出空
卦气 体用 体卦 用卦 生体 克体 比和
课传 三传 初传 中传 末传 发用 四课
九宗门 贼克 比用 涉害 遥克 昴星 别责 八专 伏吟 反吟
起局 定局 置闰 超神 接气 拆补 阴遁 阳遁
奇门 八门 九星 值符 直符 值使 直使 三奇 六仪
"""
GROUPS = {row.split()[0]: tuple(row.split()) for row in _GROUPS.strip().splitlines()}
_LABEL = {word: name for name, words in GROUPS.items() for word in words}
_PATTERN = re.compile("|".join(sorted(_LABEL, key=len, reverse=True)))
_PAIR = re.compile(r"[\u3400-\u9fff0-9a-z]{2,}")


def concepts(text: str) -> set[str]:
    return {_LABEL[m[0]] for m in _PATTERN.finditer(text)}


def pairs(text: str) -> list[str]:
    return [word[i:i+2] for word in _PAIR.findall(text) for i in range(len(word)-1)]


def tokens(text: str) -> str:
    return " ".join(pairs(text) + ["义" + tag for tag in sorted(concepts(text))])
