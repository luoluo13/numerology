"""把运限在原年龄轴上的位置换算为实际日历时刻。"""

from bisect import bisect_right
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re

BEIJING = timezone(timedelta(hours=8))
SPECIES = {"cat": "猫", "dog": "狗"}
SIZES = {"small": "小型犬", "medium": "中型犬", "large": "大型犬", "giant": "巨型犬"}
PACES = {"annual": "一年一运", "growth": "按成长换算"}
FOCUS = {"bond": "相处互动", "home": "环境适应", "play": "玩耍训练", "travel": "外出适应"}
REACTIONS = {"unknown": "未观察", "approach": "主动探索", "watch": "先看再靠近", "retreat": "后退躲避"}

# AAHA 站点所载 My Pet’s Physiological Age，犬按成年体重分组。
# https://aaha.org/wp-content/uploads/globalassets/02-guidelines/canine-life-stage-2019/canine_and_feline_age_chart_poster.pdf
# 时刻插值与将年龄映射到术数运限均为本模块的计算约定。
_DOG = {
    "small":  (0, 15, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76, 80, 84, 88, 92, 96),
    "medium": (0, 15, 24, 28, 33, 37, 42, 47, 51, 56, 60, 65, 69, 74, 78, 83, 87, 92, 96, 101, 105),
    "large":  (0, 15, 24, 30, 35, 40, 45, 50, 55, 61, 66, 72, 77, 82, 88, 93, 99, 104, 109, 115, 120),
    "giant":  (0, 15, 24, 32, 37, 42, 49, 56, 64, 71, 78, 86, 93, 101, 108, 115, 123),
}
_CAT = (0, 10, 15, 24, 28)  # 出生、半岁、1、2、3 岁，后续每周年加 4。


def _date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d)?", value):
        raise ValueError(f"请填写{label}的日期和时刻")
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label}无效") from None
    if not 1900 <= dt.year <= 2100:
        raise ValueError(f"{label}支持 1900 至 2100 年")
    return dt


def month_at(base, months):
    year, month = divmod(base.month - 1 + months, 12)
    year += base.year
    month += 1
    return base.replace(year=year, month=month, day=min(base.day, monthrange(year, month)[1]))


def age_text(birth, when):
    months = (when.year - birth.year) * 12 + when.month - birth.month
    if month_at(birth, months) > when:
        months -= 1
    years, rest = divmod(months, 12)
    days = (when - month_at(birth, months)).days
    return ((f"{years}岁" if years else "") + (f"{rest}个月" if rest else "")
            + (f"{days}天" if days else "")) or "出生当日"


def _between(left, right, fraction):
    return left + timedelta(seconds=round((right - left).total_seconds() * fraction))


@dataclass(frozen=True)
class Timeline:
    birth: datetime
    now: datetime
    species: str
    sex: str
    pace: str
    size: str
    focus: str
    reaction: str
    multi: bool

    @classmethod
    def parse(cls, payload):
        pet = payload.get("pet")
        if not isinstance(pet, dict) or pet.get("species") not in ("cat", "dog"):
            raise ValueError("宠物仅支持猫和狗")
        species = pet["species"]
        sex = pet.get("sex")
        if sex not in ("公", "母"):
            raise ValueError("请选择公母")
        pace = pet.get("pace", "annual")
        focus = pet.get("focus", "bond")
        if pace not in tuple(PACES) or focus not in tuple(FOCUS):
            raise ValueError("运限或关注事项无效")
        reaction = pet.get("reaction", "unknown")
        if reaction not in tuple(REACTIONS):
            raise ValueError("日常反应无效")
        size = pet.get("size", "")
        if size != "" and (species != "dog" or size not in tuple(SIZES)):
            raise ValueError("犬型无效")
        if species == "dog" and pace == "growth" and not size:
            raise ValueError("请选择成年犬型")
        birth = _date(payload.get("birth_datetime"), "出生时间")
        now = (_date(payload["as_of"], "推演时间") if payload.get("as_of") else
               datetime.now(BEIJING).replace(tzinfo=None, microsecond=0))
        if now < birth:
            raise ValueError("推演时间不能早于出生时间")
        multi = pet.get("multi", False)
        if not isinstance(multi, bool):
            raise ValueError("同住信息无效")
        return cls(birth, now, species, sex, pace, size, focus, reaction, multi)

    @property
    def gender(self):
        return "男" if self.sex == "公" else "女"

    def metadata(self, technique):
        label = "一年一限" if self.pace == "annual" and technique == "ziwei" else PACES[self.pace]
        return dict(species=self.species, label=SPECIES[self.species], sex=self.sex,
                    size=self.size, pace=self.pace, pace_label=label,
                    size_label=SIZES.get(self.size, ""), focus=self.focus, topic=FOCUS[self.focus],
                    reaction=self.reaction, reaction_label=REACTIONS[self.reaction],
                    multi=self.multi, age=age_text(self.birth, self.now), as_of=self.now.isoformat(" "))

    def at(self, years):
        """原盘经过的年数映射到宠物的实历时刻，年龄节点之间按秒插值。"""
        if self.pace == "annual":
            whole, offset = divmod(years, 10)
            months = int(whole) * 12
            return _between(month_at(self.birth, months), month_at(self.birth, months + 12), offset / 10)
        cat = self.species == "cat"
        anchors = _CAT if cat else _DOG[self.size]
        i = bisect_right(anchors, years) - 1
        if i == len(anchors) - 1:
            # 超出年龄表时，延用末段斜率，按后续真实周年逐段换算。
            rate = anchors[-1] - anchors[-2]
            whole, offset = divmod(years - anchors[-1], rate)
            months = (i - int(cat) + int(whole)) * 12
            return _between(month_at(self.birth, months), month_at(self.birth, months + 12), offset / rate)
        start = (0, 6, 12, 24)[i] if cat else i * 12
        end = (6, 12, 24, 36)[i] if cat else start + 12
        ratio = (years - anchors[i]) / (anchors[i + 1] - anchors[i])
        return _between(month_at(self.birth, start), month_at(self.birth, end), ratio)

    def original_age(self, when):
        """从原盘精确交运时刻恢复整周年与不足一年的比例，避免用已舍入的岁数。"""
        n = when.year - self.birth.year
        if month_at(self.birth, n * 12) > when:
            n -= 1
        a, b = month_at(self.birth, n * 12), month_at(self.birth, (n + 1) * 12)
        return n + (when - a) / (b - a)

    def periods(self, first):
        """起点计入本期，终点计入下一期。按十二步展示，超出后继续顺逆推。"""
        start = self.at(first)

        def boundary(i):
            return month_at(start, i * 12) if self.pace == "annual" else self.at(first + 10 * i)

        current = -1
        while boundary(current + 1) <= self.now:
            current += 1
        # 保留当前之前最多十步和至少下一步，十二宫仍各占一次。
        base = max(0, current - 10)
        for n in range(base, base + 12):
            a, b = boundary(n), boundary(n + 1)
            yield n, dict(start_at=a.isoformat(" "), end_at=b.isoformat(" "),
                          start_age=age_text(self.birth, a), end_age=age_text(self.birth, b),
                          active=n == current)
