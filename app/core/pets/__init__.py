"""只为八字和紫微提供猫狗入口。"""

from .charts import four_pillars, purple_star
from .facts import context
from .report import describe
from .timeline import SPECIES, Timeline


def calculate(technique, payload):
    if technique not in ("bazi", "ziwei"):
        raise ValueError("宠物仅支持八字和紫微斗数")
    time = Timeline.parse(payload)
    name = payload.get("name") or ""
    if not isinstance(name, str) or len(name) > 60:
        raise ValueError("宠物名字请填写 60 字以内")
    name = name.strip() or SPECIES[time.species]
    fn = four_pillars if technique == "bazi" else purple_star
    result = fn(name, time)
    result.update(technique=technique, name=name, gender=time.sex, pet=time.metadata(technique))
    describe(result, time)
    return result


def restore(item):
    """旧记录按原推演时间补齐推理依据，只更新本次读取的副本。"""
    result = item["result"]
    pet = result.get("pet")
    if not pet or "interpretation" in result or not pet.get("as_of"):
        return item
    from ...textutil import sanitize_payload
    payload = dict(item["input"], as_of=pet["as_of"])
    updated = sanitize_payload(calculate(item["technique"], payload))
    return dict(item, result=updated, summary=updated["summary"])
