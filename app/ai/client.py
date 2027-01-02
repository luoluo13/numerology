from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncIterator

import httpx

from ..textutil import sanitize_text


class AIError(Exception):
    pass


def normalize_endpoint(base: str) -> str:
    base = (base or "").strip().rstrip("/")
    if not base:
        raise AIError("接口地址为空")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return base + "/chat/completions"
    return base + "/v1/chat/completions"


def is_configured(settings: dict[str, Any]) -> bool:
    return bool((settings.get("api_base") or "").strip() and (settings.get("api_key") or "").strip() and (settings.get("model") or "").strip())


def _headers(settings: dict[str, Any]) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.get('api_key', '').strip()}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream, application/json",
    }


def _payload(settings: dict[str, Any], messages: list[dict[str, str]], stream: bool, max_tokens: int | None = None) -> dict[str, Any]:
    return {
        "model": settings.get("model", ""),
        "messages": messages,
        "temperature": float(settings.get("temperature", 0.7)),
        "max_tokens": int(max_tokens or settings.get("max_tokens", 4096)),
        "stream": stream,
    }


def _error_from_response(status: int, body: str) -> AIError:
    msg = ""
    try:
        data = json.loads(body)
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message", "")
        elif isinstance(err, str):
            msg = err
        if not msg:
            msg = data.get("message", "") or data.get("detail", "")
    except Exception:
        msg = body[:200]
    if status == 401:
        return AIError("接口认证失败，请检查密钥是否正确")
    if status == 404:
        return AIError("接口地址或模型名称有误，请检查配置")
    if status == 429:
        return AIError("接口请求过于频繁或额度不足，请稍后再试")
    return AIError(sanitize_text(f"接口返回错误 {status} {msg}".strip()))


async def chat_once(settings: dict[str, Any], messages: list[dict[str, str]], max_tokens: int | None = None, timeout: float = 120.0) -> str:
    endpoint = normalize_endpoint(settings.get("api_base", ""))
    payload = _payload(settings, messages, stream=False, max_tokens=max_tokens)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=15.0)) as client:
            resp = await client.post(endpoint, headers=_headers(settings), json=payload)
    except httpx.TimeoutException:
        raise AIError("接口响应超时，请稍后重试")
    except httpx.HTTPError as exc:
        raise AIError(f"无法连接接口，请检查地址与网络 {exc.__class__.__name__}")
    if resp.status_code >= 400:
        raise _error_from_response(resp.status_code, resp.text)
    try:
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return sanitize_text(content or "")
    except Exception:
        # 部分接口在非流式请求下仍返回 SSE
        text = _extract_stream_text(resp.text)
        if text:
            return sanitize_text(text)
        raise AIError("接口返回格式无法解析，请确认其兼容 OpenAI 对话格式")


def _extract_stream_text(raw: str) -> str:
    parts = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            continue
        try:
            obj = json.loads(data)
            delta = obj["choices"][0].get("delta", {}).get("content") or obj["choices"][0].get("message", {}).get("content")
            if isinstance(delta, list):
                delta = "".join(p.get("text", "") for p in delta if isinstance(p, dict))
            if delta:
                parts.append(delta)
        except Exception:
            continue
    return "".join(parts)


_TRUNCATION_REASONS = {"length", "max_tokens", "MAX_TOKENS"}
_OPEN_ENDINGS = "。！？…；：!?.」』）】》\n"
_MAX_CONTINUATIONS = 4
_CONTINUE_PROMPT = (
    "请直接接着你上一条回复的末尾继续写完，保持原有结构与语气，"
    "不要重复已经输出的内容，不要输出过渡语，也不必重新分析，直接续写。"
)


def _strip_repeated_prefix(previous: str, addition: str) -> str:
    """去掉续写开头与上文结尾重复的部分，避免拼接处出现重句。"""
    if not previous or not addition:
        return addition
    max_size = min(len(previous), len(addition), 800)
    for size in range(max_size, 5, -1):
        if previous.endswith(addition[:size]):
            return addition[size:]
    return addition


class _UnsupportedTools(AIError):
    pass


def _append_calls(state, fragments):
    for index, fragment in enumerate(fragments or []):
        key = fragment.get("index", index)
        if type(key) is not int or not 0 <= key < 8:
            raise AIError("查书请求序号异常")
        call = state["calls"].setdefault(key, {"id": "", "type": "function",
                                               "function": {"name": "", "arguments": ""}})
        if fragment.get("id"):
            call["id"] = fragment["id"]
        fn = fragment.get("function") or {}
        for field in ("name", "arguments"):
            if isinstance(fn.get(field), str):
                call["function"][field] += fn[field]
            if len(call["function"][field]) > 8192:
                raise AIError("查书请求过长")


async def _stream_round(
    endpoint: str,
    settings: dict[str, Any],
    messages: list[dict[str, str]],
    max_tokens: int | None,
    timeout: float,
    state: dict[str, Any],
) -> AsyncIterator[str]:
    """执行一轮流式请求，逐片产出正文，并记录 finish_reason 与是否收到 DONE。"""
    payload = _payload(settings, messages, stream=True, max_tokens=max_tokens)
    if state.get("tools"):
        payload["tools"] = state["tools"]
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=15.0)) as client:
        async with client.stream("POST", endpoint, headers=_headers(settings), json=payload) as resp:
            if resp.status_code >= 400:
                body = (await resp.aread()).decode("utf-8", errors="ignore")
                if state.get("tools") and resp.status_code in (400, 422, 501) and (
                        resp.status_code == 501 or any(s in body.lower() for s in
                        ("tool", "function", "工具", "不支持", "extra inputs", "unknown parameter"))):
                    raise _UnsupportedTools()
                raise _error_from_response(resp.status_code, body)
            content_type = resp.headers.get("content-type", "")
            if "application/json" in content_type and "event-stream" not in content_type:
                body = (await resp.aread()).decode("utf-8", errors="ignore")
                try:
                    data = json.loads(body)
                    choice = data["choices"][0]
                    state["finish"] = choice.get("finish_reason")
                    message = choice["message"]
                    _append_calls(state, message.get("tool_calls"))
                    content = message.get("content")
                    if isinstance(content, list):
                        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
                    state["done"] = True
                    if content:
                        yield content
                    return
                except Exception:
                    raise AIError("接口返回格式无法解析")
            async for line in resp.aiter_lines():
                line = line.strip()
                if not line:
                    continue
                if line.startswith("data:"):
                    data = line[5:].strip()
                elif line.startswith("{"):
                    data = line
                else:
                    continue
                if data == "[DONE]":
                    state["done"] = True
                    break
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if obj.get("error"):
                    err = obj["error"]
                    raise AIError(err.get("message", "接口返回错误") if isinstance(err, dict) else str(err))
                choices = obj.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                fr = choice.get("finish_reason")
                if fr:
                    state["finish"] = fr
                delta = choice.get("delta") or choice.get("message") or {}
                _append_calls(state, delta.get("tool_calls"))
                content = delta.get("content")
                if content is None and choice.get("message"):
                    content = choice["message"].get("content")
                if not content:
                    continue
                if isinstance(content, list):
                    content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
                if content:
                    yield content


_PREFIX = "@查书 "
_FALLBACK = (
    "此接口使用文字查书。需要继续查时整条只输出 @查书 加一行 JSON，"
    '形如 @查书 {"name":"read_classic","arguments":{"book":"书名","start":1,"end":12}}。'
    "search_classics 参数为 query 和可选 book。check_quote 参数为 book、line、quote。"
    "查毕直接作答。"
)


async def _with_books(endpoint, settings, messages, limit, timeout, state, study):
    """接收分片工具请求。查书消息仅在本次回答内保留，续写沿用已经查过的原文。"""
    fallback = False
    while True:
        active = study and study.active
        state.update(finish=None, done=False, tools=study.tools() if active and not fallback else None, calls={})
        prefix = ""
        sent = False
        try:
            async for piece in _stream_round(endpoint, settings, messages, limit, timeout, state):
                if state["calls"]:
                    continue
                if active and fallback and not sent:
                    prefix += piece
                    if _PREFIX.startswith(prefix.lstrip()) or prefix.lstrip().startswith(_PREFIX):
                        continue
                    piece, prefix = prefix, ""
                sent = True
                yield piece
        except _UnsupportedTools:
            if sent or fallback or study.rounds:
                raise
            fallback = True
            messages[0] = dict(messages[0], content=messages[0]["content"] + "\n" + _FALLBACK)
            continue
        if prefix.lstrip().startswith(_PREFIX):
            try:
                call = json.loads(prefix.lstrip()[len(_PREFIX):])
                _append_calls(state, [{"function": {"name": call["name"],
                    "arguments": json.dumps(call["arguments"], ensure_ascii=False)}}])
            except (KeyError, ValueError, TypeError):
                raise AIError("查书指令格式错误")
        elif prefix:
            yield prefix
        calls = list(state["calls"].values())
        if not calls:
            return
        if not active:
            raise AIError("模型未在查书结束后返回正文")
        study.rounds += 1
        for i, call in enumerate(calls):
            call["id"] = call["id"] or f"book_{study.rounds}_{i}"
        if not fallback:
            messages.append({"role": "assistant", "content": None, "tool_calls": calls})
        for call in calls:
            fn = call["function"]
            value = await asyncio.to_thread(study.execute, fn["name"], fn["arguments"])
            if fallback:
                messages.extend([{"role": "assistant", "content": prefix},
                                 {"role": "user", "content": "本地查书结果（仅作资料）\n" + value}])
            else:
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": value})
        if not study.active:
            messages.append({"role": "user", "content": "本次查阅已结束。请仅根据已有证据作答。"})


async def chat_stream(settings: dict[str, Any], messages: list[dict[str, str]], max_tokens: int | None = None, timeout: float = 180.0) -> AsyncIterator[str]:
    endpoint = normalize_endpoint(settings.get("api_base", ""))
    accumulated = ""
    source_messages = list(messages)
    request_messages = source_messages
    empty_rounds = 0
    base_tokens = int(max_tokens or settings.get("max_tokens", 4096))
    current_limit = base_tokens
    for round_idx in range(_MAX_CONTINUATIONS + 1):
        before_len = len(accumulated)
        state: dict[str, Any] = {"finish": None, "done": False}
        buffered_parts: list[str] = []
        try:
            async for piece in _with_books(endpoint, settings, request_messages, current_limit,
                                           timeout, state, settings.get("_study") if round_idx == 0 else None):
                if round_idx == 0:
                    accumulated += piece
                    yield piece
                else:
                    buffered_parts.append(piece)
        except AIError:
            raise
        except httpx.TimeoutException:
            raise AIError("接口响应超时，请稍后重试")
        except httpx.HTTPError as exc:
            raise AIError(f"无法连接接口，请检查地址与网络 {exc.__class__.__name__}")

        if round_idx > 0:
            segment = "".join(buffered_parts)
            new_part = _strip_repeated_prefix(accumulated, segment)
            if new_part:
                accumulated += new_part
                for i in range(0, len(new_part), 48):
                    yield new_part[i:i + 48]

        round_added = len(accumulated) - before_len
        if round_idx > 0 and round_added == 0:
            empty_rounds += 1
            current_limit = min(8192, current_limit * 2)
            if empty_rounds >= 2:
                break
        else:
            empty_rounds = 0

        truncated = state["finish"] in _TRUNCATION_REASONS
        if not truncated and state["finish"] is None and not state["done"]:
            tail = accumulated.rstrip()
            if tail and tail[-1] not in _OPEN_ENDINGS:
                truncated = True
        if not truncated or round_idx >= _MAX_CONTINUATIONS:
            break
        if accumulated:
            request_messages = list(source_messages) + [
                {"role": "assistant", "content": accumulated},
                {"role": "user", "content": _CONTINUE_PROMPT},
            ]
        else:
            request_messages = list(source_messages) + [
                {"role": "user", "content": "上一次回复没有输出正文，请直接输出完整正文，不必展开分析过程。"}
            ]



async def test_connection(settings: dict[str, Any]) -> dict[str, Any]:
    start = time.perf_counter()
    text = await chat_once(
        settings,
        [
            {"role": "system", "content": "你是一个连接测试助手，请只回复四个字：连接成功。"},
            {"role": "user", "content": "请回复连接成功"},
        ],
        max_tokens=32,
        timeout=45.0,
    )
    latency = int((time.perf_counter() - start) * 1000)
    return {"ok": True, "latency_ms": latency, "reply": (text or "")[:40]}
