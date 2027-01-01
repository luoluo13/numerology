"""聊天中的宠物选盘。显示序号只在用户指定的当轮解析，追问沿用稳定的记录 ID。"""
from dataclasses import dataclass
import re

from ... import database as db
from . import restore
from .timeline import SPECIES

_NUMBER = re.compile(r"(?:记录|编号|#)\s*第?\s*(\d{1,9})|第\s*(\d{1,9})\s*(?:条|个)?(?:记录|推演|卦例)")
_HUMAN = re.compile(r"个人档案|档案\s*\d|人盘|我自己|我本人的?|我的(?:八字|命盘|紫微|事业|财运|婚姻|大运)|给我(?:算|看)|换回人")
_YEAR = re.compile(r"属狗|狗年|生肖狗|戌狗|狗生肖|天狗")
_METHODS = {"bazi": r"八字|四柱|大运", "ziwei": r"紫微|斗数|大限|四化"}
_UNCLEAR = "请指定要看的猫狗推演记录编号。"
_NAMED = re.compile(r"(?:猫|狗|犬|宠物)(?:名叫|叫做|叫|名字是)?[“「]?([\w·]{1,20}?)(?:[”」]|的(?:命盘|记录|八字|紫微|大运|大限)|算的|这只)")
_CALLED = re.compile(r"(?:猫|狗|犬|宠物)(?:名叫|叫做|叫|名字是)[“「]?([\w·]{1,20}?)(?:[”」，。！？\s]|$)")


@dataclass
class Selection:
    item: dict | None = None
    question: str = ""

    @property
    def id(self):
        return self.item["id"] if self.item else None


def _choose(content, technique, previous, was_pet):
    text = re.sub("宠物(?=[猫狗])", "", _YEAR.sub("", content))
    text = text.replace("猫咪", "猫").replace("狗狗", "狗")
    species = {key for key, word in SPECIES.items() if word in text}
    if "犬" in text:
        species.add("dog")
    explicit_pet = bool(species or re.search("宠物|毛孩子|毛孩|多宠", text))
    numbers = {int(a or b) for a, b in _NUMBER.findall(text)}
    named = _NAMED.search(text) or _CALLED.search(text)
    given = named[1] if named and named[1] not in ("之前", "上次", "最近", "它", "它们", "算", "排") else None
    if given and given.startswith("的"):
        given = None
    if was_pet and re.fullmatch(r"\s*\d{1,9}\s*", text):
        numbers = {int(text)}
    if numbers:
        items = [db.get_reading_by_number(n) for n in numbers]
        pets = [item for item in items if item and item["result"].get("pet")]
        if pets:
            if (len(numbers) != 1 or (species and pets[0]["result"]["pet"]["species"] not in species)
                    or (given and pets[0]["result"]["name"] != given)):
                return Selection(question=_UNCLEAR)
            return Selection(pets[0])
        if explicit_pet or (was_pet and not any(items)):
            return Selection(question="这个编号没有对应的宠物命盘，请核对记录编号。")
        return None
    if not explicit_pet and _HUMAN.search(text) and "它" not in text:
        return None
    if re.search("适合养|想养|能不能养|能养|适不适合养", text) and not re.search("记录|它的|这只", text):
        return None
    if not (explicit_pet or was_pet or re.search("上次|记录|命盘|八字|紫微|它的", text)):
        return None

    candidates = db.list_reading_meta(limit=-1, pets_only=True)
    names = {row["input"].get("name") for row in candidates if row["input"].get("name")}
    matches = {s for s in names if s not in ("猫", "狗") and s in text and (len(s) > 1 or explicit_pet)}
    if given:
        matches = {given}
    if matches and not explicit_pet and not was_pet and any(p["name"] in matches for p in db.list_profiles()):
        return Selection(question="这个名字同时对应个人和宠物，请指定档案或推演记录编号。")
    if not was_pet and not explicit_pet and not matches:
        return None
    methods = {key for key, pat in _METHODS.items() if re.search(pat, text)}
    if len(methods) > 1 or len(species) > 1:
        return Selection(question=_UNCLEAR)
    if was_pet and not previous and not explicit_pet and not matches:
        return Selection(question=_UNCLEAR)
    if previous and not (matches or species or "上次" in text or "最近" in text):
        if not methods or previous["technique"] in methods:
            return Selection(previous)
        species = {previous["result"]["pet"]["species"]}
        matches = {previous["input"].get("name")}
    if not methods and technique in _METHODS:
        preferred = technique
    else:
        preferred = None
    choices = [r for r in candidates
               if (not species or r["input"]["pet"]["species"] in species)
               and (not matches or r["input"].get("name") in matches)
               and (not methods or r["technique"] in methods)]
    if not choices:
        return Selection(question="没有找到匹配的猫狗命盘，请提供推演记录编号。")
    identities = {(r["input"].get("name"), r["input"]["pet"]["species"],
                   r["input"]["pet"]["sex"], r["input"]["birth_datetime"]) for r in choices}
    if len(identities) > 1:
        return Selection(question=_UNCLEAR)
    if preferred and any(r["technique"] == preferred for r in choices):
        choices = [r for r in choices if r["technique"] == preferred]
    if len(choices) > 1 and not re.search("上次|最近|最新|刚才", text):
        if previous and any(r["id"] == previous["id"] for r in choices):
            return Selection(previous)
        return Selection(question=_UNCLEAR)
    item = db.get_reading(choices[0]["id"])
    return Selection(item) if item else Selection(question=_UNCLEAR)


def select(session_id, history, technique):
    turns = db.pet_chat_turns(session_id)
    last = next((m["id"] for m in reversed(history[:-1]) if m["role"] == "user"), None)
    previous = db.get_reading(turns[last]) if turns.get(last) else None
    chosen = _choose(history[-1]["content"], technique, previous, last in turns)
    if chosen:
        db.link_pet_turn(history[-1]["id"], chosen.id)
        if chosen.item:
            chosen.item = restore(chosen.item)
    # 只把同一对象连续的问答提供给模型。切回人盘也清空以前的宠物对话。
    start = 0
    for msg in reversed(history[:-1]):
        if msg["role"] != "user":
            continue
        other = msg["id"] in turns
        if other != bool(chosen) or (other and turns[msg["id"]] != chosen.id):
            break
        start = msg["id"]
    return chosen, [m for m in history if m["id"] >= (start or history[-1]["id"])]
