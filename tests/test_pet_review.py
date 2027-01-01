"""宠物排盘复核后新增的回归用例。所有请求使用临时数据库和本地模型替身。"""
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import database as db, server
from app.ai import prompts, pet_reply
from app.core.pets.facts import periods
from app.core import engine


def sample(species="cat", **options):
    info = {"species": species, "sex": "母", "focus": "travel",
            "reaction": "retreat" if species == "cat" else "approach", "multi": species == "dog"}
    if species == "dog":
        info.update(size="large", pace="growth")
    info.update(options)
    return dict(name="栗子", birth_datetime="2020-05-12 08:32", as_of="2026-02-07 10:30", pet=info)


class PetFacts(unittest.TestCase):
    def test_observation_overrides_chart(self):
        for tech in ("bazi", "ziwei"):
            for species in ("cat", "dog"):
                for focus in ("play", "home", "travel", "bond"):
                    cautious = engine.calculate(tech, sample(species, focus=focus, reaction="retreat"))
                    unknown = engine.calculate(tech, sample(species, focus=focus, reaction="unknown"))
                    self.assertEqual(periods(cautious), periods(unknown))
                    self.assertIn("不增加难度", cautious["sections"][-1]["content"])
                    self.assertNotIn("你记录", unknown["sections"][-1]["content"])
                    self.assertIn("如果", unknown["sections"][-1]["content"])
                    self.assertEqual(cautious["interpretation"]["signals"], unknown["interpretation"]["signals"])

    def test_luck_next_at_twelfth_and_before_first(self):
        for tech in ("bazi", "ziwei"):
            payload = dict(sample(), as_of="2020-05-12 08:32")
            r = engine.calculate(tech, payload)
            active, following = periods(r)
            self.assertIsNone(active)
            self.assertIsNotNone(following)
            twelfth = (r["luck"]["cycles"] if tech == "bazi" else r["da_xian"])[-1]
            r = engine.calculate(tech, dict(payload, as_of=twelfth["start_at"]))
            active, following = periods(r)
            self.assertEqual(active["end_at"], following["start_at"])
            self.assertIn(following["start_at"], engine.result_context(r))
            self.assertIn(following["gz" if tech == "bazi" else "palace"], pet_reply.compose(r, ""))

    def test_verified_facts(self):
        cat = engine.calculate("bazi", sample())
        dog = engine.calculate("ziwei", sample("dog"))
        cat_text = pet_reply.compose(cat, "亥水为偏印。当前甲子大运，2026年2月交运。")
        self.assertIn("亥藏壬为正印", cat_text)
        self.assertIn("2026-08-05 04:44:24进入甲戌运", cat_text)
        self.assertIn("流年丙午", cat_text)
        self.assertNotIn("偏印", cat_text)
        self.assertNotIn("甲子", cat_text)
        dog_text = pet_reply.compose(dog, "流年天同化忌。节气仍属乙巳。")
        self.assertIn("节气年为丙午，农历年为乙巳", dog_text)
        self.assertIn("生年庚子，太阳化禄、武曲化权、太阴化科、天同化忌", dog_text)
        self.assertIn("流年乙巳，天机化禄、天梁化权、紫微化科、太阴化忌", dog_text)
        self.assertNotIn("流年天同化忌", dog_text)

    def test_ziwei_restrictions_in_chart_and_context(self):
        r = engine.calculate("ziwei", dict(sample(), birth_datetime="2024-02-16 00:00"))
        pattern = next(p for p in r["patterns"] if p["name"] == "府相朝垣")
        self.assertEqual(pattern["level"], "neutral")
        self.assertEqual(pattern["required"], ["天府在官禄宫，天相在财帛宫"])
        self.assertEqual(pattern["breaking"], ["命宫火星", "财帛宫铃星"])
        self.assertEqual(pattern["bonus"], ["禄存会照", "右弼会照"])
        self.assertNotIn("description", pattern)
        for text in pattern["breaking"] + pattern["bonus"]:
            self.assertIn(text, engine.result_context(r))
        self.assertNotIn("变动中得贵人", engine.result_context(engine.calculate("ziwei", sample())))


class PetRequests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(db, "DATA_DIR", root))
        stack.enter_context(patch.object(db, "DB_PATH", root / "pet_tests.db"))
        self.api = stack.enter_context(TestClient(server.app))
        self.profile = db.create_profile(dict(name="虚构人甲", birth_datetime="1990-03-13 11:00", gender="男"))
        self.sent = []
        self.reply = "先让它在熟悉的位置观察。"

        async def capture(settings, messages):
            self.sent.append(messages)
            for i in range(0, len(self.reply), 5):
                yield self.reply[i:i+5]

        stack.enter_context(patch.object(server.ai_client, "chat_stream", capture))
        stack.enter_context(patch.object(server.ai_client, "is_configured", return_value=True))

    def record(self, tech, data):
        return self.api.post("/api/readings/calculate", json={"technique": tech, "input": data}).json()["item"]

    def session(self, tech="bazi", bind=True):
        return db.create_chat_session({"technique": tech, "profile_id": self.profile["id"] if bind else None})["id"]

    def ask(self, sid, text):
        return self.api.post(f"/api/chats/{sid}/messages", json={"content": text}).text

    def test_only_pet_context_for_number_and_name(self):
        for tech, name in (("bazi", "八字"), ("ziwei", "紫微")):
            item = self.record(tech, sample())
            for q in (f"分析记录{item['seq']}", f"请解读我上次给猫栗子算的{name}记录"):
                sid = self.session(tech, bind="上次" in q)
                self.ask(sid, q)
                self.ask(sid, "那它接下来呢")
                for messages in self.sent[-2:]:
                    system = messages[0]["content"]
                    self.assertIn(prompts.TECHNIQUE_HINTS["pet"], system)
                    self.assertIn("栗子", system)
                    self.assertNotIn(prompts.TECHNIQUE_HINTS[tech], system)
                    self.assertNotIn("虚构人甲", system)
                    self.assertNotIn("1990", system)

    def test_no_bad_fragments_in_display_history_or_followup(self):
        self.reply = ("家中同住不止一位伙伴。让同住伙伴一起发口令。它的习性来自陀罗。"
                      "节气仍属乙巳年。流年天同化忌。请先在熟悉的路线练习回看。"
                      "仅供娱乐。以上不替代兽医或专业训练师的现场判断。")
        item = self.record("ziwei", sample("dog"))
        route = f"/api/readings/{item['id']}"
        answer = self.api.post(route + "/ai").text
        stored = self.api.get(route).json()["item"]["ai_text"]
        sid = self.session()
        follow = self.ask(sid, "记录1，流年四化怎么看")
        for text in (answer, stored, follow, db.list_chat_messages(sid)[-1]["content"]):
            self.assertIn("练习回看", text)
            self.assertIn("流年乙巳", text)
            for bad in ("不止一位", "一起发口令", "习性来自", "仍属乙巳", "流年天同", "娱乐", "不替代"):
                self.assertNotIn(bad, text)
        chunks = [json.loads(line[6:]) for line in answer.splitlines() if line.startswith("data: ")]
        self.assertEqual(stored, "".join(x["content"] for x in chunks if x["type"] == "delta"))
        self.assertEqual(stored, chunks[-1]["content"])

    def test_no_carryover_after_switch_or_delete(self):
        first = self.record("bazi", sample())
        self.record("bazi", dict(sample(), name="团团"))
        sid = self.session()
        self.ask(sid, "我的八字，用神怎么看")
        self.ask(sid, "记录1的猫栗子呢")
        self.assertNotIn("我的八字", str(self.sent[-1]))
        db.delete_reading(first["id"])
        n = len(self.sent)
        self.assertIn("编号", self.ask(sid, "那它呢"))
        self.assertEqual(n, len(self.sent))
        self.ask(sid, "回到我的八字")
        self.assertIn("虚构人甲", str(self.sent[-1]))
        self.assertNotIn("栗子", str(self.sent[-1]))
        self.assertNotIn("团团", str(self.sent[-1]))
        db.delete_chat_session(sid)
        self.assertFalse(db.pet_chat_turns(sid))

    def test_ambiguous_and_zodiac(self):
        self.record("bazi", sample())
        self.record("bazi", dict(sample(), birth_datetime="2019-01-01 09:00"))
        sid = self.session()
        self.assertIn("编号", self.ask(sid, "看看上次猫栗子的命盘"))
        self.assertFalse(self.sent)
        self.ask(sid, "第2条记录")
        self.assertIn("2019", str(self.sent[-1]))
        self.ask(sid, "我属狗，我的八字呢")
        self.assertNotIn("栗子", str(self.sent[-1]))
        self.assertIn("虚构人甲", str(self.sent[-1]))

    def test_no_wrong_name_or_technique(self):
        self.record("bazi", sample())
        sid = self.session()
        self.assertIn("记录编号", self.ask(sid, "看看猫小花的八字"))
        self.assertIn("记录编号", self.ask(sid, "家里有只猫叫小花，它的八字"))
        self.assertIn("记录编号", self.ask(sid, "看看猫栗子的紫微"))
        self.assertFalse(self.sent)
        self.ask(sid, "1")
        self.assertIn("栗子", str(self.sent[-1]))
        self.ask(self.session(), "看看猫咪的八字")
        self.assertIn("栗子", str(self.sent[-1]))

    def test_restore_old_snapshot_without_mutating_record(self):
        data = dict(sample(), birth_datetime="2024-02-16 00:00")
        old = engine.calculate("ziwei", data)
        del old["interpretation"]
        del data["as_of"]
        for pattern in old["patterns"]:
            del pattern["breaking"]
        row = db.save_reading(dict(input=data, result=old, title="旧宠物盘", technique="ziwei"))
        route = f"/api/readings/{row['id']}"
        reread = self.api.get(route).json()["item"]["result"]
        self.assertEqual(old["pet"]["as_of"], reread["pet"]["as_of"])
        self.assertIn("命宫火星", str(reread["patterns"]))
        self.api.post(route + "/ai")
        self.assertIn("命宫火星", self.sent[-1][0]["content"])
        self.assertEqual(db.get_reading(row["id"])["result"], old)
        self.ask(self.session(), "分析记录1府相朝垣是否成格")
        self.assertIn("命宫火星", self.sent[-1][0]["content"])
