from __future__ import annotations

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
        "max_tokens": int(max_tokens or settings.get("max_tokens", 1600)),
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


async def chat_stream(settings: dict[str, Any], messages: list[dict[str, str]], max_tokens: int | None = None, timeout: float = 180.0) -> AsyncIterator[str]:
    endpoint = normalize_endpoint(settings.get("api_base", ""))
    payload = _payload(settings, messages, stream=True, max_tokens=max_tokens)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=15.0)) as client:
            async with client.stream("POST", endpoint, headers=_headers(settings), json=payload) as resp:
                if resp.status_code >= 400:
                    body = (await resp.aread()).decode("utf-8", errors="ignore")
                    raise _error_from_response(resp.status_code, body)
                content_type = resp.headers.get("content-type", "")
                if "application/json" in content_type and "event-stream" not in content_type:
                    body = (await resp.aread()).decode("utf-8", errors="ignore")
                    try:
                        data = json.loads(body)
                        content = data["choices"][0]["message"]["content"]
                        if isinstance(content, list):
                            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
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
                    delta = choice.get("delta") or {}
                    content = delta.get("content")
                    if content is None and choice.get("message"):
                        content = choice["message"].get("content")
                    if content:
                        if isinstance(content, list):
                            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
                        yield content
    except AIError:
        raise
    except httpx.TimeoutException:
        raise AIError("接口响应超时，请稍后重试")
    except httpx.HTTPError as exc:
        raise AIError(f"无法连接接口，请检查地址与网络 {exc.__class__.__name__}")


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
