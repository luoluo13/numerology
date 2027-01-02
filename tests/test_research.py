import unittest
from unittest.mock import patch

from app import server
from app.core import engine
from app.knowledge import library
from app.knowledge.retrieval import research


class ResearchTest(unittest.TestCase):
    def test_questions(self):
        with patch.object(server.db, "list_profiles", return_value=[]), patch.object(
                server.db, "list_reading_meta", return_value=[]):
            for question in ("查《滴天髓》第416行", "《滴天髓》里水不通根为什么逆其气势？",
                             "《滴天髓》为什么壬戌运反而不利？", "《滴天髓》“水不通根”"):
                data = server._collect_chat_resources(None, "bazi", question)
                self.assertIn(416, [h["line"] for h in data["library_hits"]], question)
                self.assertIn("逆其气势", engine.build_resource_context(data))
        self.assertEqual(library.search("第416行", "滴天髓")[0]["line"], 416)
        self.assertFalse(research("《滴天髓》第99999行"))
        self.assertFalse(research("《未收录的书》格局"))
        self.assertEqual(research("查《滴天髓》“无此引文甲乙丙”"), [])

    def test_scopes(self):
        hits = research("紫微斗数的官禄宫化忌怎么断？", "bazi")
        self.assertTrue(hits)
        self.assertTrue(all(h["book"] == "紫微斗数全书" for h in hits))
        from app.knowledge.evidence import format_hits
        passage = format_hits(hits[:1])
        self.assertIn("忌为多管之神", passage)
        self.assertNotIn("科星上界", passage)
        self.assertEqual(library.search("潜龙勿用", "周易")[0]["snippet"], "初九：潛龍勿用。")
        self.assertTrue(research("《梅花易數》體用生克"))
        self.assertTrue(research("《增删卜易》世应"))
        hits = research("《滴天髓》和《三命通会》里的身弱财多如何取用")
        self.assertEqual({h["book"] for h in hits}, {"滴天髓", "三命通会"})
        self.assertIn("官禄", research("工作升职", "bazi")[0]["concepts"])
        hits = research("《穷通宝鉴》八月丁火如何调候？")
        self.assertEqual({h["line"] for h in hits}, {456, 472})

    def test_cases_and_counterexamples(self):
        from app.knowledge.evidence import format_hits, related
        h = research("《滴天髓》第416行")[0]
        links = related(h)
        self.assertEqual((links[0]["start"], links[0]["end"]), (405, 415))
        context = format_hits([h])
        for text in ["癸酉", "若思按", "逆其气势", "幸而水不通根", "四、知命", "另造对照"]:
            self.assertIn(text, context)
        self.assertNotIn("同邑王姓造", context)
        self.assertIn("十一月癸调候参照", context)
        self.assertIn("《穷通宝鉴》", context)
        for n, phrase in ((1594, "只换一寅字"), (2842, "此火土当权")):
            self.assertIn(phrase, format_hits(research(f"《滴天髓》第{n}行")))
        self.assertNotIn("九月端", format_hits(research("《穷通宝鉴》八月丁火")))
        self.assertIn("庚丙庚丙", format_hits(research("《穷通宝鉴》第178行")))
