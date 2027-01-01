import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import database as db, server
from app.ai import prompts
from app.core import bazi, calendar, engine, ziwei
from app.core.pets.timeline import Timeline, month_at


def example(species="cat", sex="母", *, birth="2020-05-12 08:32", now="2026-06-01 09:00", **pet):
    return dict(name="橘子", birth_datetime=birth, as_of=now, pet=dict(species=species, sex=sex, **pet))


def periods(r):
    if r["technique"] == "bazi":
        return r["luck"]["cycles"], r["luck"]["current_cycle"]
    return r["da_xian"], r["current_daxian"]


class PetPeriods(unittest.TestCase):
    def test_growth_anchors(self):
        cat = Timeline.parse(example(birth="2020-08-31 10:25", pace="growth"))
        self.assertEqual(cat.at(10), datetime(2021, 2, 28, 10, 25))
        for age, expected in [(15, 1), (24, 2), (44, 7), (100, 21)]:
            self.assertEqual(cat.at(age), month_at(cat.birth, 12 * expected))
        for size, age in zip(["small", "medium", "large", "giant"], [56, 60, 66, 78]):
            dog = Timeline.parse(example("dog", pace="growth", size=size))
            self.assertEqual(dog.at(age), month_at(dog.birth, 120))
            self.assertEqual(dog.at(15), month_at(dog.birth, 12))
            self.assertEqual(dog.at(24), month_at(dog.birth, 24))

    def test_bazi_and_ziwei_birth_data(self):
        for sex, gender in [("母", "女"), ("公", "男")]:
            payload = example("dog", sex, pace="growth", size="medium")
            person = {**payload, "gender": gender}
            del person["pet"]
            human = bazi.calculate(person)
            pet = engine.calculate("bazi", payload)
            for key in ("pillars", "day_master", "strength", "five_elements", "current_year"):
                self.assertEqual(pet[key], human[key])
            self.assertEqual(pet["luck"]["direction"], human["luck"]["direction"])
            self.assertEqual([p["gz"] for p in pet["luck"]["cycles"][:10]],
                             [p["gz"] for p in human["luck"]["cycles"]])
            human = ziwei.calculate({**person, "year": 2026})
            pet = engine.calculate("ziwei", payload)
            for key in ("lunar", "sihua", "ming_branch", "shen_branch", "wuxing_ju", "liunian", "current_xiaoxian"):
                self.assertEqual(pet[key], human[key])
            for a, b in zip(pet["palaces"], human["palaces"]):
                self.assertEqual(a["stars"], b["stars"])
                self.assertNotIn("meaning", a)
            self.assertEqual([p["branch"] for p in pet["da_xian"]], [p["branch"] for p in human["da_xian"]])

    def test_exact_age_and_boundary(self):
        for tech in ("bazi", "ziwei"):
            for pace in ("annual", "growth"):
                with self.subTest(tech=tech, pace=pace):
                    payload = example("dog", "公", birth="2024-02-29 23:08", pace=pace,
                                      size="large", now="2024-02-29 23:08")
                    result = engine.calculate(tech, payload)
                    rows, cur = periods(result)
                    self.assertIsNone(cur)
                    if tech == "ziwei":
                        self.assertEqual(result["child_limit"], "命宫")
                        ju = result["wuxing_ju"]["number"]
                        self.assertEqual(rows[0]["start_at"], Timeline.parse(payload).at(ju - 1).isoformat(" "))
                    for i in (0, 1, 10, 11):
                        row = rows[i]
                        start = datetime.fromisoformat(row["start_at"])
                        if i:
                            self.assertEqual(rows[i - 1]["end_at"], row["start_at"])
                        if pace == "annual":
                            self.assertEqual(start, month_at(datetime.fromisoformat(rows[0]["start_at"]), 12*i))
                        for delta in (-1, 0, 1):
                            now = (start + timedelta(seconds=delta)).isoformat()
                            chart = engine.calculate(tech, dict(payload, as_of=now))
                            seq, active = periods(chart)
                            before = i == 0 and delta < 0
                            self.assertEqual(sum(p["active"] for p in seq), 0 if before else 1)
                            if not before:
                                self.assertEqual(active["start_at"], rows[i - (delta < 0)]["start_at"])
                                if tech == "ziwei":
                                    self.assertIsNone(chart["child_limit"])
                                    self.assertEqual(sum(p["da_xian"]["active"] for p in chart["palaces"]), 1)

    def test_over_twelve_and_leap_anniversary(self):
        time = Timeline.parse(example(birth="2004-02-29 13:00"))
        self.assertEqual(month_at(time.birth, 12), datetime(2005, 2, 28, 13))
        self.assertEqual(month_at(time.birth, 48), datetime(2008, 2, 29, 13))
        for tech in ("bazi", "ziwei"):
            pet = example(birth="2004-02-29 13:00")
            r = engine.calculate(tech, pet)
            seq, active = periods(r)
            self.assertTrue(active["active"])
            self.assertEqual(len(seq), 12)
            self.assertEqual(len({p["start_at"] for p in seq}), 12)
            if tech == "ziwei":
                self.assertEqual(len({p["branch_idx"] for p in seq}), 12)
                self.assertLess(r["first_limit_at"], seq[0]["start_at"])
                self.assertIn(r["first_limit_at"], engine.result_context(r))
                self.assertEqual(active["branch_idx"], (r["ming_branch"] + active["order"] *
                                 (1 if r["direction"] == "顺行" else -1)) % 12)
            else:
                self.assertGreater(active["index"], 12)
                self.assertTrue(r["luck"]["start_at"] < seq[0]["start_at"])

    def test_actual_flow_year(self):
        spring = calendar.lichun(2024)
        for sec, year in ((-1, 2023), (0, 2024)):
            now = (spring + timedelta(seconds=sec)).isoformat()
            self.assertEqual(engine.calculate("bazi", example(now=now))["current_year"]["year"], year)
        for t, year in (("09 22:59", 2023), ("09 23:00", 2024), ("10 00:00", 2024)):
            r = engine.calculate("ziwei", example(now="2024-02-" + t))
            self.assertEqual(r["liunian"]["year"], year)
            self.assertEqual(r["liunian"]["gz"], calendar.year_ganzhi(year)[2])

    def test_report_and_model_context(self):
        for tech in ("bazi", "ziwei"):
            a = engine.calculate(tech, example(focus="home"))
            b = engine.calculate(tech, example(focus="travel", multi=True))
            self.assertNotEqual(a["sections"][-1], b["sections"][-1])
            self.assertIn("同住", b["sections"][-1]["content"])
            self.assertEqual(periods(a), periods(b))
            self.assertIn("外出适应", engine.result_context(b))
            self.assertIn("猫", prompts.build_reading_prompt(tech, b))
            self.assertNotIn("仕途", json.dumps(a, ensure_ascii=False))
            self.assertIn("猫", engine.reading_title(tech, {}, a))
        r = engine.calculate("bazi", example(birth="2008-01-01 10:00"))
        self.assertEqual(r["favorable"]["case_references"], [])
        self.assertTrue(bazi.calculate({"birth_datetime": "2008-01-01 10:00"})["favorable"]["case_references"])

    def test_personalization_preserves_chart(self):
        for tech in ("bazi", "ziwei"):
            for species in ("cat", "dog"):
                r = engine.calculate(tech, example(species, focus="play"))
                self.assertEqual(r["pet"]["pace_label"], "一年一运" if tech == "bazi" else "一年一限")
                if tech == "ziwei":
                    self.assertIn("借对宫财帛宫的紫微、贪狼", r["summary"])
                actions = {r["sections"][-1]["content"]}
                for reaction in ("watch", "retreat", "approach"):
                    s = engine.calculate(tech, example(species, focus="play", reaction=reaction))
                    self.assertEqual(periods(r), periods(s))
                    self.assertEqual(r["sections"][0], s["sections"][0])
                    self.assertIn(s["pet"]["reaction_label"], engine.result_context(s))
                    actions.add(s["sections"][-1]["content"])
                self.assertEqual(len(actions), 4)

    def test_different_clocks_same_flow_year(self):
        for tech in ("bazi", "ziwei"):
            fixed = engine.calculate(tech, example("dog"))
            growth = engine.calculate(tech, example("dog", pace="growth", size="giant"))
            small = engine.calculate(tech, example("dog", pace="growth", size="small"))
            key = "current_year" if tech == "bazi" else "liunian"
            self.assertEqual(fixed[key], growth[key])
            self.assertEqual(small[key], growth[key])
            self.assertNotEqual(periods(fixed)[1]["start_at"], periods(growth)[1]["start_at"])
            self.assertNotEqual(periods(small)[1]["end_at"], periods(growth)[1]["end_at"])

    def test_invalid_inputs(self):
        for pay in (example("rabbit"), example(sex="男"), example("dog", pace="growth"),
                    example("cat", size="medium"), example("dog", size="invalid"),
                    example(pace="bad"), example(now="2018-01-01 12:00"), example(birth="2023-04-01"),
                    example(birth="2024-02-30 12:00"), example(focus="invalid"), example(multi="false"),
                    example(reaction="invalid"), {"pet": None}):
            with self.assertRaises(ValueError):
                engine.calculate("bazi", pay)
        with self.assertRaises(ValueError):
            engine.calculate("liuyao", example())

    def test_api_separation_and_history(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(db, "DATA_DIR", Path(directory)), \
                patch.object(db, "DB_PATH", Path(directory) / "pets.sqlite"), TestClient(server.app) as api:
            url = "/api/readings/calculate"
            profile = db.create_profile({"name": "测试", "gender": "男", "birth_datetime": "2000-01-01 08:00"})
            for tech in ("bazi", "ziwei"):
                conflict = api.post(url, json={"technique": tech, "input": example(), "profile_id": profile["id"]})
                self.assertEqual(conflict.status_code, 400)
                for kind in ("cat", "dog"):
                    res = api.post(url, json={"technique": tech, "input": example(kind)})
                    self.assertEqual(res.status_code, 200, res.text)
                    item = res.json()["item"]
                    self.assertIsNone(item["profile_id"])
                    stored = api.get("/api/readings/" + str(item["id"])).json()["item"]
                    self.assertEqual(stored["result"], item["result"])
                    self.assertEqual(stored["result"]["pet"]["species"], kind)
                human = api.post(url, json={"technique": tech, "input": {"birth_datetime": "2020-01-01 08:00"}})
                self.assertNotIn("pet", human.json()["item"]["result"])
            self.assertEqual(api.post(url, json={"technique": "hepan", "input": example()}).status_code, 400)
            self.assertEqual(api.post(url, json={"technique": "bazi", "input": example("rabbit")}).status_code, 400)
            self.assertEqual(len(api.get("/api/readings").json()["items"]), 6)

    def test_ai_receives_pet_reading(self):
        sent = []

        async def stream(settings, messages):
            sent.extend(messages)
            yield "先让它在熟悉的位置观察。"

        with tempfile.TemporaryDirectory() as directory, patch.object(db, "DATA_DIR", Path(directory)), \
                patch.object(db, "DB_PATH", Path(directory) / "pets.sqlite"), TestClient(server.app) as api, \
                patch.object(server.ai_client, "is_configured", return_value=True), \
                patch.object(server.ai_client, "chat_stream", stream):
            for tech in ("bazi", "ziwei"):
                sent.clear()
                payload = example("dog", pace="growth", size="large", focus="travel", reaction="watch")
                item = api.post("/api/readings/calculate", json={"technique": tech, "input": payload}).json()["item"]
                base = "/api/readings/" + str(item["id"])
                response = api.post(base + "/ai")
                self.assertIn("先让它", response.text)
                self.assertIn("先让它", api.get(base).json()["item"]["ai_text"])
                system, question = (m["content"] for m in sent)
                self.assertIn(prompts.TECHNIQUE_HINTS["pet"], system)
                self.assertNotIn(prompts.TECHNIQUE_HINTS[tech], system)
                for text in ("大型犬", "先看再靠近", periods(item["result"])[1]["end_at"]):
                    self.assertIn(text, system)
                self.assertIn("外出适应", question)
