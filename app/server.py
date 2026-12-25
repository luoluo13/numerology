from __future__ import annotations

import json
from datetime import datetime
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request

from . import database as db
from .ai import client as ai_client
from .ai import prompts
from .config import TECHNIQUES, WEB_DIR
from .core import bazi, calendar as cal, engine
from .knowledge import library
from .textutil import StreamSanitizer, sanitize_payload, sanitize_text

app = FastAPI(title="玄枢命理", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    db.init_db()
    # 旧版本保存的命盘摘要可能与当前算法不一致，启动时按新算法刷新
    for profile in db.list_profiles():
        try:
            res = bazi.calculate({
                "name": profile["name"],
                "gender": profile["gender"],
                "birth_datetime": profile["birth_datetime"],
                "calendar": profile.get("calendar", "公历"),
                "city": profile.get("city", ""),
            })
            if res["summary"] != profile.get("bazi_summary"):
                db.update_profile(profile["id"], {"bazi_summary": res["summary"]})
        except Exception:
            continue


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"data: {json.dumps({'type': event, **data}, ensure_ascii=False)}\n\n"


TECH_IDS = {t["id"] for t in TECHNIQUES}


def _check_technique(value: Any) -> str:
    technique = str(value or "bazi").strip()
    if technique not in TECH_IDS:
        raise HTTPException(400, "暂不支持该推演方式")
    return technique


def _check_profile_id(value: Any) -> int | None:
    if value in (None, "", 0, "0"):
        return None
    try:
        profile_id = int(value)
    except (TypeError, ValueError):
        raise HTTPException(400, "档案编号有误")
    if not db.get_profile(profile_id):
        raise HTTPException(404, "所选档案不存在")
    return profile_id


def _public_settings(settings: dict[str, Any]) -> dict[str, Any]:
    key = settings.get("api_key", "") or ""
    if len(key) > 8:
        masked = key[:3] + "****" + key[-4:]
    elif key:
        masked = "****"
    else:
        masked = ""
    return {
        "api_base": settings.get("api_base", ""),
        "api_key": masked,
        "has_key": bool(key),
        "model": settings.get("model", ""),
        "temperature": settings.get("temperature", 0.7),
        "max_tokens": settings.get("max_tokens", 1600),
        "stream": settings.get("stream", True),
        "assistant_name": settings.get("assistant_name", "玄枢"),
        "configured": ai_client.is_configured(settings),
    }


def _profile_view(profile: dict[str, Any]) -> dict[str, Any]:
    view = dict(profile)
    try:
        dt = datetime.strptime(profile["birth_datetime"].replace("T", " ")[:16], "%Y-%m-%d %H:%M")
        fp = cal.get_four_pillars(dt)
        view["pillars"] = [
            {"label": "年", "gz": fp["year"]["gz"]},
            {"label": "月", "gz": fp["month"]["gz"]},
            {"label": "日", "gz": fp["day"]["gz"]},
            {"label": "时", "gz": fp["hour"]["gz"]},
        ]
        view["day_master"] = cal.STEMS[fp["day"]["stem"]] + cal.STEM_ELEMENTS[fp["day"]["stem"]]
        view["birth_text"] = dt.strftime("%Y年%m月%d日 %H时%M分")
    except Exception:
        view["pillars"] = []
        view["day_master"] = ""
        view["birth_text"] = profile.get("birth_datetime", "")
    return view


def _normalize_birth(value: str) -> str:
    value = (value or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            continue
    raise ValueError("出生时间格式应为 年-月-日 时:分")


def _normalize_gender(value: Any, default: str = "男") -> str:
    gender = str(value or default).strip()
    if gender not in ("男", "女"):
        raise ValueError("性别请选择男或女")
    return gender


# ---------- meta ----------

@app.get("/api/meta")
def meta() -> dict[str, Any]:
    settings = db.get_settings()
    return {
        "techniques": TECHNIQUES,
        "books": library.list_books(),
        "today": cal.today_info(),
        "stats": db.stats(),
        "settings": {
            "configured": ai_client.is_configured(settings),
            "assistant_name": settings.get("assistant_name", "玄枢"),
            "model": settings.get("model", ""),
        },
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "time": db.now_str()}


# ---------- profiles ----------

@app.get("/api/profiles")
def profiles_list() -> dict[str, Any]:
    return {"items": [_profile_view(p) for p in db.list_profiles()]}


@app.post("/api/profiles")
async def profile_create(request: Request) -> dict[str, Any]:
    body = await request.json()
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "请填写姓名或称呼")
    try:
        birth = _normalize_birth(body.get("birth_datetime", ""))
        payload = {
            "name": name,
            "gender": _normalize_gender(body.get("gender"), "男"),
            "birth_datetime": birth,
            "calendar": body.get("calendar") or "公历",
            "city": (body.get("city") or "").strip(),
        }
        res = bazi.calculate(payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    data = {
        **payload,
        "notes": (body.get("notes") or "").strip(),
        "bazi_summary": res["summary"],
    }
    created = db.create_profile(data)
    return {"item": _profile_view(created)}


@app.put("/api/profiles/{profile_id}")
async def profile_update(profile_id: int, request: Request) -> dict[str, Any]:
    existing = db.get_profile(profile_id)
    if not existing:
        raise HTTPException(404, "档案不存在")
    body = await request.json()
    merged = {
        "name": (body.get("name") or existing["name"]).strip(),
        "gender": body.get("gender") or existing["gender"],
        "birth_datetime": body.get("birth_datetime") or existing["birth_datetime"],
        "calendar": body.get("calendar") or existing["calendar"],
        "city": body.get("city") if "city" in body else existing.get("city", ""),
        "notes": body.get("notes") if "notes" in body else existing.get("notes", ""),
    }
    if not merged["name"]:
        raise HTTPException(400, "请填写姓名或称呼")
    try:
        merged["gender"] = _normalize_gender(merged["gender"])
        merged["birth_datetime"] = _normalize_birth(merged["birth_datetime"])
        merged["city"] = (merged.get("city") or "").strip()
        merged["notes"] = (merged.get("notes") or "").strip()
        res = bazi.calculate({**merged})
        merged["bazi_summary"] = res["summary"]
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    updated = db.update_profile(profile_id, merged)
    return {"item": _profile_view(updated)}


@app.delete("/api/profiles/{profile_id}")
def profile_delete(profile_id: int) -> dict[str, Any]:
    if not db.get_profile(profile_id):
        raise HTTPException(404, "档案不存在")
    db.delete_profile(profile_id)
    return {"ok": True}


# ---------- readings ----------

@app.post("/api/readings/calculate")
async def reading_calculate(request: Request) -> dict[str, Any]:
    body = await request.json()
    technique = body.get("technique") or "bazi"
    payload = dict(body.get("input") or {})
    profile_id = _check_profile_id(body.get("profile_id"))
    profile = db.get_profile(profile_id) if profile_id else None
    if technique == "bazi":
        if profile:
            for key in ("name", "gender", "birth_datetime", "calendar", "city"):
                if not payload.get(key):
                    payload[key] = profile.get(key, "")
        if not payload.get("birth_datetime"):
            raise HTTPException(400, "请填写出生时间")
        if not payload.get("name"):
            payload["name"] = "命主"
        try:
            payload["gender"] = _normalize_gender(payload.get("gender"), "男")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    elif technique == "liuyao" and profile and not payload.get("gender"):
        payload["gender"] = profile.get("gender", "")
    try:
        result = engine.calculate(technique, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"推演过程出现异常：{exc}")
    result = sanitize_payload(result)
    title = sanitize_text(engine.reading_title(technique, payload, result))
    saved = db.save_reading({
        "technique": technique,
        "title": title,
        "profile_id": int(profile_id) if profile_id else None,
        "input": payload,
        "result": result,
        "summary": result.get("summary", ""),
    })
    return {"item": saved}


@app.get("/api/readings")
def readings_list(technique: str | None = None, q: str | None = None) -> dict[str, Any]:
    items = db.list_readings(technique=technique)
    if q:
        ql = q.lower()
        items = [it for it in items if ql in (it.get("title") or "").lower() or ql in (it.get("summary") or "").lower()]
    for it in items:
        it.pop("result", None)
        it.pop("ai_text", None)
    return {"items": items}


@app.get("/api/readings/{reading_id}")
def reading_detail(reading_id: int) -> dict[str, Any]:
    item = db.get_reading(reading_id)
    if not item:
        raise HTTPException(404, "推演记录不存在")
    return {"item": item}


@app.delete("/api/readings/{reading_id}")
def reading_delete(reading_id: int) -> dict[str, Any]:
    if not db.get_reading(reading_id):
        raise HTTPException(404, "推演记录不存在")
    db.delete_reading(reading_id)
    return {"ok": True}


@app.post("/api/readings/{reading_id}/ai")
async def reading_ai(reading_id: int):
    item = db.get_reading(reading_id)
    if not item:
        raise HTTPException(404, "推演记录不存在")
    settings = db.get_settings()
    if not ai_client.is_configured(settings):
        raise HTTPException(400, "尚未配置大模型接口，请先在设置中填写接口地址、密钥与模型")
    profile = db.get_profile(item["profile_id"]) if item.get("profile_id") else None
    system_prompt = prompts.build_system_prompt(
        item["technique"], profile, engine.result_context(item["result"]), settings.get("assistant_name", "玄枢")
    )
    user_prompt = prompts.build_reading_prompt(item["technique"], item["result"])
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    async def gen() -> AsyncIterator[str]:
        full = ""
        san = StreamSanitizer()
        try:
            async for raw in ai_client.chat_stream(settings, messages):
                clean = san.feed(raw)
                if clean:
                    full += clean
                    yield _sse("delta", {"content": clean})
            final = sanitize_text(full)
            db.update_reading_ai(reading_id, final)
            yield _sse("done", {"content": final})
        except ai_client.AIError as exc:
            yield _sse("error", {"message": sanitize_text(str(exc))})
        except Exception as exc:
            yield _sse("error", {"message": sanitize_text(f"解读生成失败：{exc}")})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------- chats ----------

@app.get("/api/chats")
def chats_list() -> dict[str, Any]:
    return {"items": db.list_chat_sessions()}


@app.post("/api/chats")
async def chat_create(request: Request) -> dict[str, Any]:
    body = await request.json()
    created = db.create_chat_session({
        "title": sanitize_text(body.get("title") or "新的问命"),
        "profile_id": _check_profile_id(body.get("profile_id")),
        "technique": _check_technique(body.get("technique")),
    })
    return {"item": created}


@app.get("/api/chats/{session_id}")
def chat_detail(session_id: int) -> dict[str, Any]:
    session = db.get_chat_session(session_id)
    if not session:
        raise HTTPException(404, "对话不存在")
    return {"item": session, "messages": db.list_chat_messages(session_id)}


@app.patch("/api/chats/{session_id}")
async def chat_update(session_id: int, request: Request) -> dict[str, Any]:
    if not db.get_chat_session(session_id):
        raise HTTPException(404, "对话不存在")
    body = await request.json()
    updates: dict[str, Any] = {}
    if "title" in body:
        updates["title"] = sanitize_text(body["title"] or "新的问命")
    if "profile_id" in body:
        updates["profile_id"] = _check_profile_id(body["profile_id"])
    if "technique" in body:
        updates["technique"] = _check_technique(body["technique"])
    updated = db.update_chat_session(session_id, updates)
    return {"item": updated}


@app.delete("/api/chats/{session_id}")
def chat_delete(session_id: int) -> dict[str, Any]:
    if not db.get_chat_session(session_id):
        raise HTTPException(404, "对话不存在")
    db.delete_chat_session(session_id)
    return {"ok": True}


@app.post("/api/chats/{session_id}/messages")
async def chat_send(session_id: int, request: Request):
    session = db.get_chat_session(session_id)
    if not session:
        raise HTTPException(404, "对话不存在")
    body = await request.json()
    content = sanitize_text((body.get("content") or "").strip())
    if not content:
        raise HTTPException(400, "请输入内容")
    settings = db.get_settings()
    profile = db.get_profile(session["profile_id"]) if session.get("profile_id") else None
    technique = session.get("technique") or "bazi"

    user_msg = db.add_chat_message(session_id, "user", content)
    history = db.list_chat_messages(session_id)

    if session.get("title") in ("新的问命", "", None):
        title = content[:16] + ("…" if len(content) > 16 else "")
        db.update_chat_session(session_id, {"title": sanitize_text(title)})

    # 为八字对话补充结构化命盘上下文
    context_text = ""
    if technique == "bazi" and profile:
        try:
            res = bazi.calculate({
                "name": profile["name"],
                "gender": profile["gender"],
                "birth_datetime": profile["birth_datetime"],
                "calendar": profile.get("calendar", "公历"),
                "city": profile.get("city", ""),
            })
            context_text = engine.result_context(res)
        except Exception:
            context_text = ""
    elif technique in ("meihua", "liuyao"):
        context_text = "用户正在以" + engine.TECHNIQUE_LABELS.get(technique, technique) + "方式问事。如用户给出数字或具体问题，可结合卦理进行推演并说明方法。"

    system_prompt = prompts.build_system_prompt(technique, profile, context_text, settings.get("assistant_name", "玄枢"))
    configured = ai_client.is_configured(settings)

    messages = [{"role": "system", "content": system_prompt}]
    for m in history[-14:]:
        if m["role"] in ("user", "assistant"):
            messages.append({"role": m["role"], "content": m["content"]})

    async def gen() -> AsyncIterator[str]:
        full = ""
        try:
            if configured:
                san = StreamSanitizer()
                async for raw in ai_client.chat_stream(settings, messages):
                    clean = san.feed(raw)
                    if clean:
                        full += clean
                        yield _sse("delta", {"content": clean})
                full = sanitize_text(full)
                if not full:
                    raise ai_client.AIError("接口未返回有效内容，请检查模型配置")
            else:
                full = engine.offline_reply(content, profile, technique)
                for i in range(0, len(full), 32):
                    yield _sse("delta", {"content": full[i:i + 32]})
            assistant_msg = db.add_chat_message(session_id, "assistant", full)
            yield _sse("done", {"content": full, "message_id": assistant_msg["id"], "mode": "ai" if configured else "offline"})
        except ai_client.AIError as exc:
            yield _sse("error", {"message": sanitize_text(str(exc))})
        except Exception as exc:
            yield _sse("error", {"message": sanitize_text(f"生成回复失败：{exc}")})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------- settings ----------

@app.get("/api/settings")
def settings_get() -> dict[str, Any]:
    return {"item": _public_settings(db.get_settings())}


@app.put("/api/settings")
async def settings_update(request: Request) -> dict[str, Any]:
    body = await request.json()
    current = db.get_settings()
    updates: dict[str, Any] = {}
    if "api_base" in body:
        updates["api_base"] = (body.get("api_base") or "").strip().rstrip("/")
    if "model" in body:
        updates["model"] = (body.get("model") or "").strip()
    if "temperature" in body:
        try:
            updates["temperature"] = max(0.0, min(1.5, float(body.get("temperature"))))
        except (TypeError, ValueError):
            raise HTTPException(400, "温度参数格式有误")
    if "max_tokens" in body:
        try:
            updates["max_tokens"] = max(200, min(8192, int(body.get("max_tokens"))))
        except (TypeError, ValueError):
            raise HTTPException(400, "最大输出长度格式有误")
    if "stream" in body:
        updates["stream"] = bool(body.get("stream"))
    if "assistant_name" in body:
        updates["assistant_name"] = (body.get("assistant_name") or "玄枢").strip()[:12] or "玄枢"
    if body.get("clear_key"):
        updates["api_key"] = ""
    elif "api_key" in body:
        new_key = (body.get("api_key") or "").strip()
        if new_key and "*" not in new_key:
            updates["api_key"] = new_key
    saved = db.save_settings(updates)
    return {"item": _public_settings(saved)}


@app.post("/api/settings/test")
async def settings_test(request: Request) -> dict[str, Any]:
    body = await request.json()
    current = db.get_settings()
    merged = dict(current)
    if body.get("api_base"):
        merged["api_base"] = str(body["api_base"]).strip().rstrip("/")
    if body.get("model"):
        merged["model"] = str(body["model"]).strip()
    new_key = (body.get("api_key") or "").strip()
    if new_key and "*" not in new_key:
        merged["api_key"] = new_key
    if not ai_client.is_configured(merged):
        return {"ok": False, "message": "请先填写接口地址、密钥与模型名称"}
    try:
        res = await ai_client.test_connection(merged)
        return {"ok": True, "message": "连接成功", "latency_ms": res.get("latency_ms"), "reply": res.get("reply", "")}
    except ai_client.AIError as exc:
        return {"ok": False, "message": str(exc)}


# ---------- library ----------

@app.get("/api/library/books")
def library_books() -> dict[str, Any]:
    return {"items": library.list_books()}


@app.get("/api/library/search")
def library_search(q: str = Query("", max_length=60), book: str | None = None, limit: int = 30) -> dict[str, Any]:
    if not q.strip():
        return {"items": [], "query": q}
    results = library.search(q.strip(), book=book, limit=max(1, min(limit, 60)))
    return {"items": results, "query": q}


# 静态前端挂载在最后，确保 API 路由优先
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
