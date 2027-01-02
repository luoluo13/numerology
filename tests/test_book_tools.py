import json
import unittest
from unittest.mock import patch

import httpx

from app.ai import client
from app.ai.citations import grounded_stream
from app.ai.study import Study, prepare
from app.core import engine


def sse(*deltas):
    frames = [{"choices": [{"delta": delta}]} for delta in deltas]
    raw = "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
    return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=raw + "data: [DONE]\n\n")


def fragment(name, arguments):
    return {"tool_calls": [{"index": 0, "function": {"name": name, "arguments": arguments}}]}


class BookToolsTest(unittest.IsolatedAsyncioTestCase):
    async def run_dialogue(self, replies, stream=client.chat_stream, expected="作答。"):
        sent = []

        def respond(req):
            sent.append(json.loads(req.content))
            return replies[len(sent)-1]

        settings, prompt = prepare({"api_base": "https://example.invalid", "model": "fake"}, "测试", "bazi")
        messages = [{"role": "system", "content": prompt}, {"role": "user", "content": "查书"}]
        original = httpx.AsyncClient
        with patch.object(client.httpx, "AsyncClient", side_effect=lambda **kw: original(
                transport=httpx.MockTransport(respond), **kw)):
            answer = "".join([v async for v in stream(settings, messages)])
        self.assertEqual(answer, expected)
        self.assertEqual(len(messages), 2)
        return sent

    async def test_search_read_check(self):
        sent = await self.run_dialogue([
            sse(fragment("search_", '{"query":"水不通'), fragment("classics", '根","book":"滴天髓"}')),
            sse(fragment("read_classic", '{"book":"滴天髓","start":405,"end":417}')),
            sse(fragment("check_quote", '{"book":"滴天髓","line":416,"quote":"水不通根"}')),
            sse({"content": "作"}, {"content": "答。"})])
        self.assertEqual(len(sent[0]["tools"]), 3)
        self.assertIn("416", sent[1]["messages"][-1]["content"])
        self.assertIn("逆其气势", sent[2]["messages"][-1]["content"])
        self.assertTrue(json.loads(sent[3]["messages"][-1]["content"])["matches"])

    async def test_text_fallback(self):
        sent = await self.run_dialogue([
            httpx.Response(400, json={"error": "tools not supported"}),
            sse({"content": "@查"}, {"content": '书 {"name":"read_classic","arguments":'
                                                '{"book":"滴天髓","start":416,"end":416}}'}),
            sse({"content": "作答。"})])
        self.assertNotIn("tools", sent[-1])
        self.assertIn("逆其气势", sent[-1]["messages"][-1]["content"])

    async def test_repair_keeps_book_evidence(self):
        args = '{"book":"滴天髓","start":405,"end":416}'
        for protocol, calls in (
            ("native", [sse(fragment("read_classic", args))]),
            ("text", [httpx.Response(400, json={"error": "tools not supported"}),
                      sse({"content": '@查书 {"name":"read_classic","arguments":' + args + '}'})]),
        ):
            with self.subTest(protocol=protocol):
                sent = await self.run_dialogue(calls + [
                    sse({"content": "《滴天髓》第416行“伪造断语”"}),
                    sse({"content": "作答。"})], grounded_stream)
                retry = json.dumps(sent[-1]["messages"], ensure_ascii=False)
                self.assertIn("逆其气势", retry)
                self.assertIn("癸酉", retry)
                self.assertNotIn("伪造断语", retry)
                self.assertNotIn("tools", sent[-1])

    async def test_quote_rejection_independent_of_chunks(self):
        bad = "《滴天髓》第416行“伪造断语”"
        for fragments in (["原文是" + bad], ["原文是", bad], list("原文是" + bad)):
            with self.subTest(chunks=len(fragments)):
                await self.run_dialogue([sse(*[{"content": s} for s in fragments]),
                                         sse({"content": "作答。"})], grounded_stream)
        await self.run_dialogue([sse({"content": "作答。\n原文是" + bad})],
                                grounded_stream, expected="作答。\n")

    def test_retry_evidence_is_scoped(self):
        study = Study.create("bazi")
        study.execute("search_classics", '{"query":"《滴天髓》第416行"}')
        for phrase in ("水不通根", "伪造断语"):
            study.execute("check_quote", json.dumps(dict(book="滴天髓", line=416, quote=phrase)))
        self.assertIn("逆其气势", study.evidence[0])
        self.assertEqual(json.loads(study.evidence[1])["quote"], "水不通根")
        self.assertNotIn("伪造断语", str(study.evidence))
        self.assertFalse(Study.create("bazi").evidence)

    def test_bounds(self):
        study = Study.create("bazi")
        for book, start, end in (("滴天髓", 0, 1), ("../data", 1, 1), ("六壬大全", 1, 2),
                                 ("滴天髓", True, 1), ("滴天髓", 1, 42)):
            result = study.execute("read_classic", json.dumps(dict(book=book, start=start, end=end)))
            self.assertIn("error", json.loads(result))
        self.assertIn("error", study.execute("read_classic", "[1]"))
        self.assertIn("error", study.execute("write", "{}"))
        self.assertIn("error", study.execute("search_classics", "bad json"))
        self.assertFalse(json.loads(study.execute("check_quote",
            '{"book":"滴天髓","line":416,"quote":"顺其气势"}'))["matches"])

    def test_pet_seed(self):
        r = engine.calculate("bazi", dict(birth_datetime="2020-05-12 08:32", as_of="2026-02-07 10:30",
                                          pet=dict(species="cat", sex="母")))
        config, prompt = prepare({}, "猫", "bazi", result=r)
        self.assertIn("《穷通宝鉴》", prompt)
        self.assertIn("滴天髓", config["_study"].books)


class WiredToolTest(unittest.TestCase):
    def test_real_routes_with_simulated_provider(self):
        import tempfile
        from pathlib import Path
        from fastapi.testclient import TestClient
        from app import database as db, server

        sent = []

        def respond(req):
            body = json.loads(req.content)
            sent.append(body)
            if body["messages"][-1]["role"] != "tool":
                return sse(fragment("read_classic", '{"book":"滴天髓","start":405,"end":416}'))
            return sse({"content": "《滴天髓》第416行“水不通根，逆其气势”"})

        original = httpx.AsyncClient
        settings = {"api_base": "https://example.invalid", "api_key": "dummy", "model": "stub"}
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(db, "DATA_DIR", Path(tmp)),
              patch.object(db, "DB_PATH", Path(tmp) / "sample.db"),
              TestClient(server.app) as api,
              patch.object(db, "get_settings", return_value=settings),
              patch.object(client.httpx, "AsyncClient", side_effect=lambda **kw: original(
                  transport=httpx.MockTransport(respond), **kw))):
            a = db.create_profile(dict(name="试例甲", gender="男", notes="刚刚调岗",
                                       birth_datetime="1933-12-23 18:00"))
            db.create_profile(dict(name="试例乙", gender="女", notes="独立档案",
                                   birth_datetime="1981-05-23 04:15"))
            sid = db.create_chat_session({"profile_id": a["id"], "technique": "bazi"})["id"]
            item = api.post("/api/readings/calculate", json={"technique": "bazi",
                            "profile_id": a["id"], "input": {}}).json()["item"]
            for url, args in ((f"/api/readings/{item['id']}/ai", {}),
                              (f"/api/chats/{sid}/messages", {"content": "查《滴天髓》第416行与我的情况"})):
                sent.clear()
                response = api.post(url, json=args).text
                self.assertIn("逆其气势", response)
                self.assertEqual(len(sent), 2)
                self.assertIn("tools", sent[0])
                follow = sent[1]["messages"]
                self.assertIn("刚刚调岗", follow[0]["content"])
                self.assertNotIn("独立档案", str(follow))
                self.assertIn("另造对照", follow[0]["content"])
                self.assertIn("甲子", follow[-1]["content"])
                self.assertNotIn("tool_call_id", response)
            self.assertNotIn("tool_call_id", str(db.list_chat_messages(sid)))
