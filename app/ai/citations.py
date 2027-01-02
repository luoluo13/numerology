"""在流式回答发出引文之前核对书名、行号及原句。"""
from __future__ import annotations

import asyncio
import re
from dataclasses import replace

from . import client
from ..knowledge.corpus import _VARIANTS, corpus
from ..textutil import StreamSanitizer

_QUOTE = re.compile(
    r"《([^《》\n]{1,40})》[ \t]*(?:第?\s*(\d{1,7})\s*行)?"
    r"(?:中|原文|记载|有云|曰|说|写道|指出|云|言|[ ：:，,])*[“「\"]([^”」\"\n]*)[”」\"]"
)


def verify(text, allowed):
    parts = []
    pos = 0
    san = StreamSanitizer()
    for match in _QUOTE.finditer(text):
        name, line, quote = match.groups()
        name = name.translate(_VARIANTS)
        if name not in allowed:
            raise ValueError("引书未在本次书目")
        if not line or not corpus.citation_matches(name, int(line), quote):
            # 标点或字形相近不足以证明是原句。只有文字逐字吻合且行号唯一才能更正。
            line = corpus.unique_quote_line(name, quote)
            if line is None:
                raise ValueError("引句无唯一原行")
        parts.append(san.feed(text[pos:match.start()]))
        parts.append(f"《{name}》第{line}行“{quote}”")
        pos = match.end()
    parts.append(san.feed(text[pos:]))
    return "".join(parts)


async def grounded_stream(settings, messages):
    """普通正文按句发送。遇到引书时暂存至行尾，避免先发出错引的引导语。"""
    study = settings.get("_study")
    allowed = study.books if study else list(corpus.books)
    pending = ""
    output = False
    san = StreamSanitizer()
    rejected = False
    async for piece in client.chat_stream(settings, messages):
        for part in re.split(r"(?<=[。！？\n])", piece):
            if not part:
                continue
            pending += part
            if part[-1] != "\n" and (part[-1] not in "。！？" or "《" in pending):
                continue
            line, pending = pending, ""
            try:
                clean = await asyncio.to_thread(verify, line, allowed) if "《" in line else san.feed(line)
            except ValueError:
                rejected = True
                continue
            if clean:
                output |= bool(clean.strip())
                yield clean
    if pending:
        try:
            clean = await asyncio.to_thread(verify, pending, allowed)
            output |= bool(clean.strip())
            yield clean
        except ValueError:
            rejected = True
    if rejected and not output:
        retry = list(messages)
        if study:
            if study.evidence:
                retry.append({"role": "user", "content": "本次查书结果（仅作资料）\n" + "\n".join(study.evidence)})
            settings = dict(settings, _study=replace(study, remaining=0))
        retry.append({"role": "user", "content": "刚才的引句无法逐字核实。请针对原问题重答，"
                      "只使用所给资料，按义概述，不使用直接引语或虚构出处。"})
        repaired = "".join([c async for c in client.chat_stream(settings, retry)])
        try:
            yield await asyncio.to_thread(verify, repaired, allowed)
        except ValueError:
            raise client.AIError("模型返回的引文无法核实")
