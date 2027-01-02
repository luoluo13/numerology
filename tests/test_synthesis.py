import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import database as db, server
from app.ai.citations import verify
from app.ai.synthesis import brief
from app.core import engine
from app.knowledge.corpus import corpus


class SynthesisTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(db, "DATA_DIR", root))
        stack.enter_context(patch.object(db, "DB_PATH", root / "subjects.db"))
        self.api = stack.enter_context(TestClient(server.app))
        self.a = db.create_profile(dict(name="虚构甲", notes="刚到新岗位", gender="女",
                                        birth_datetime="1990-03-13 10:00"))
        self.b = db.create_profile(dict(name="虚构乙", notes="准备异地搬家", gender="男",
                                        birth_datetime="1994-02-20 13:00"))
        self.sid = db.create_chat_session({"technique": "bazi", "profile_id": self.a["id"]})["id"]
        self.sent = []
        self.replies = []

        async def capture(settings, messages):
            self.sent.append((settings["_study"].books, json.dumps(messages, ensure_ascii=False)))
            body = self.replies.pop(0) if self.replies else "已综合核对。"
            for i in range(0, len(body), 2):
                yield body[i:i+2]

        stack.enter_context(patch.object(server.ai_client, "is_configured", return_value=True))
        stack.enter_context(patch.object(server.ai_client, "chat_stream", capture))

    def ask(self, text):
        resp = self.api.post(f"/api/chats/{self.sid}/messages", json={"content": text})
        self.assertIn('"type": "done"', resp.text, resp.text[-320:])
        return self.sent[-1][1]

    def test_context_switch(self):
        system = self.ask("工作上现在该怎么判断？")
        self.assertIn("刚到新岗位", system)
        self.assertNotIn("虚构乙", system)
        self.assertIn("岁运干支分别对照", system)
        system = self.ask("请看虚构乙的紫微事业")
        self.assertIn("准备异地搬家", system)
        self.assertIn("事项宫与三方对宫", system)
        self.assertIn("官禄宫", system)
        self.assertNotIn("虚构甲", system)
        self.assertNotIn("工作上现在", system)
        system = self.ask("还有什么限制？")
        self.assertIn("准备异地搬家", system)
        self.assertNotIn("虚构甲", system)
        system = self.ask("切回我的八字")
        self.assertIn("虚构甲", system)
        self.assertNotIn("虚构乙", system)

    def test_reading_and_followup(self):
        r = self.api.post("/api/readings/calculate", json={"technique": "ziwei",
                          "profile_id": self.b["id"], "input": {"year": 2032}}).json()["item"]
        self.api.post(f"/api/readings/{r['id']}/ai")
        books, system = self.sent[-1]
        self.assertIn("紫微斗数全书", books)
        self.assertIn("原文", system)
        for body in [self.ask("分析记录1"), self.ask("那这一年的变动呢")]:
            self.assertIn("2032", body)
            self.assertIn("虚构乙", body)
            self.assertNotIn("虚构甲", body)
            self.assertIn("格局条件与破格", body)
            self.assertNotIn("岁运干支分别对照", body)

    def test_correct_before_display(self):
        self.replies = ["《滴天髓》第999行“水不通根，逆其气势”"]
        self.ask("《滴天髓》水不通根")
        self.assertIn("第416行", db.list_chat_messages(self.sid)[-1]["content"])
        self.replies = ["《滴天髓》第416行“伪造断语”", "应先看月令和运支。"]
        s = self.api.post(f"/api/chats/{self.sid}/messages", json={"content": "查《滴天髓》第416行"}).text
        self.assertNotIn("伪造断语", s)
        self.assertIn("应先看月令", s)
        with self.assertRaises(ValueError):
            verify("《紫微斗数全书》第324行“问化忌星所主若何？”", ["滴天髓"])
        for quote in ("", "伪造断语" * 401, "水不通根逆其气势", "壬戌"):
            with self.subTest(quote=quote[:12]), self.assertRaises(ValueError):
                verify(f"《滴天髓》第99999行“{quote}”", ["滴天髓"])
        raw = corpus.passage("千里命稿", 2433, 2433)["lines"][0]["text"].strip()
        ref = f"《千里命稿》第2433行“{raw}”"
        self.assertEqual(verify(ref, ["千里命稿"]), ref)

    def test_target_year(self):
        system = self.ask("看看我2012年的工作变动")
        self.assertIn("丁丑", system)
        self.assertIn("丙子", system)
        self.assertIn("2012-08-08 19:26:00", system)
        self.assertIn("指定流年", system)
        system = self.ask("按紫微看2032年事业")
        self.assertIn("2032 壬子", system)
        self.assertIn("2032 壬子", self.ask("那一年的收入呢"))

    def test_all_methods(self):
        birth = dict(name="虚构丙", gender="男", birth_datetime="1995-02-15 08:00")
        question = dict(datetime="2024-03-01 04:00", date="2024-03-01", question="合作")
        from app.ai.study import initial_hits
        for tech, data in [("bazi", birth), ("ziwei", birth),
                           ("hepan", dict(profile_a=birth, profile_b=self.a)),
                           ("qimen", question), ("daliuren", question),
                           ("meihua", dict(question, numbers=[5, 6])),
                           ("liuyao", dict(question, sums=[6, 7, 7, 8, 7, 7])),
                           ("xingming", dict(name="张明"))]:
            r = engine.calculate(tech, data)
            self.assertIn("核对", brief(r))
            self.assertTrue(initial_hits(r), tech)
