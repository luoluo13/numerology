from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.concurrency import run_in_threadpool

from . import database as db
from .ai import client as ai_client
from .ai import pet_reply, prompts, study
from .ai.citations import grounded_stream
from .ai.synthesis import requested_year
from .config import BOOK_META, TECHNIQUES, WEB_DIR
from .core import bazi, calendar as cal, daliuren, engine, pets, qimen, ziwei
from .core.pets import chat as pet_chat
from .knowledge import library
from .textutil import sanitize_payload, sanitize_text


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="玄枢命理", version="1.0.0", lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:1234", "http://localhost:1234"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


def _collect_chat_resources(profile: dict[str, Any] | None, technique: str, content: str,
                            previous: tuple | None = None) -> dict[str, Any]:
    """为对话收集命例档案、推演记录与典籍阁资料。"""
    profiles = db.list_profiles()
    readings = db.list_reading_meta(limit=60, pets_only=False)
    books = list(BOOK_META.keys())

    pm = re.search(r"档案\s*(\d{1,4})", content)
    matches = [p for p in profiles if len(p.get("name", "").strip()) >= 2 and p["name"] in content]
    named_profile = db.get_profile_by_number(int(pm[1])) if pm else (matches[0] if matches else None)
    focus_profile = named_profile if pm or matches else profile
    explicit = bool(pm or matches or re.search(r"我的|我自己|本人|切回|换人|重新|另一个", content))
    if previous and not explicit and previous[1]:
        focus_profile = db.get_profile(previous[1])
    if not focus_profile and not pm and len(profiles) == 1 and any(
            k in content for k in ("我的", "命盘", "档案", "命主")):
        focus_profile = profiles[0]

    focus_readings: list[dict[str, Any]] = []
    seen_readings: set[int] = set()

    def add_reading(item: dict[str, Any] | None) -> None:
        if not item or item.get("id") in seen_readings:
            return
        seen_readings.add(item["id"])
        full = db.get_reading(item["id"]) if "result" not in item else item
        if not full or full.get("result", {}).get("pet"):
            return
        ctx = engine.result_context(full.get("result") or {})
        focus_readings.append({
            "id": full["id"],
            "profile_id": full.get("profile_id"),
            "result": full["result"],
            "seq": full.get("seq") or item.get("seq") or 0,
            "technique": full.get("technique", ""),
            "title": full.get("title", ""),
            "created_at": full.get("created_at", ""),
            "context": ctx,
        })

    for m in re.finditer(r"(?:记录|编号|#)\s*(\d{1,4})", content):
        add_reading(db.get_reading_by_number(int(m.group(1))))
    for m in re.finditer(r"第\s*(\d{1,4})\s*(?:条|个)?(?:记录|推演|卦例)", content):
        add_reading(db.get_reading_by_number(int(m.group(1))))

    tech_hint = None
    if any(k in content for k in ("奇门", "遁甲", "值符", "值使", "九星", "八门", "八神", "阳遁", "阴遁", "超神", "接气", "置闰", "拆补")):
        tech_hint = "qimen"
    elif any(k in content for k in ("紫微", "命宫", "身宫", "四化", "三方四正", "大限", "流年命宫", "官禄宫", "化忌", "化科", "化权", "化禄")):
        tech_hint = "ziwei"
    elif any(k in content for k in ("六壬", "四课", "三传", "月将", "课体")):
        tech_hint = "daliuren"
    elif any(k in content for k in ("梅花", "起卦", "梅花易数")):
        tech_hint = "meihua"
    elif any(k in content for k in ("六爻", "摇卦", "铜钱", "增删卜易")):
        tech_hint = "liuyao"
    elif any(k in content for k in ("姓名五格", "五格", "康熙字典")):
        tech_hint = "xingming"
    elif any(k in content for k in ("合盘", "合婚", "配对", "双人合", "两人合")):
        tech_hint = "hepan"
    elif any(k in content for k in ("八字", "四柱", "大运", "滴天髓", "三命通会", "千里命稿", "穷通宝鉴")):
        tech_hint = "bazi"

    wants_record = any(k in content for k in (
        "记录", "上次", "之前", "算过", "推演结果", "卦例", "那次", "最近算", "我的卦", "起卦结果",
    ))
    def _belongs_to_profile(reading: dict[str, Any], profile_id: int) -> bool:
        if reading.get("profile_id") == profile_id:
            return True
        inp = reading.get("input") or {}
        return profile_id in (inp.get("profile_a_id"), inp.get("profile_b_id"))

    numbered = bool(re.search(r"(?:记录|编号|#)\s*\d+|第\s*\d+\s*(?:条|个)?(?:记录|推演|卦例)", content))
    if (previous and previous[2] and not explicit and not numbered and not wants_record
            and (not tech_hint or tech_hint == previous[3]) and not re.search("起局|起卦|起课|另算", content)):
        add_reading(db.get_reading(previous[2]))
    if wants_record and not numbered and not re.search("有哪些记录|记录列表|列出记录|记录目录", content):
        if focus_profile:
            pool = [r for r in readings if _belongs_to_profile(r, focus_profile.get("id"))]
            if tech_hint:
                pool = [r for r in pool if r.get("technique") == tech_hint]
        else:
            pool = readings
            if tech_hint:
                pool = [r for r in pool if r.get("technique") == tech_hint]
        for r in pool[:1]:
            add_reading(r)
    if numbered and not focus_readings:
        focus_profile = None
    if focus_readings:
        rid = focus_readings[0]["profile_id"]
        focus_profile = db.get_profile(rid) if rid and len(focus_readings) == 1 else None
        tech_hint = focus_readings[0]["technique"]
    selected = tech_hint or (previous[3] if previous and not explicit else technique)
    focus_bazi = None
    focus_bazi_context = ""
    if focus_profile and not focus_readings and selected == "bazi":
        try:
            focus_bazi = bazi.calculate({
                "name": focus_profile["name"],
                "gender": focus_profile["gender"],
                "birth_datetime": focus_profile["birth_datetime"],
                "calendar": "公历",
                "city": focus_profile.get("city", ""),
            })
            focus_bazi_context = engine.result_context(focus_bazi)
        except Exception:
            focus_bazi = None
            focus_bazi_context = ""

    named = [b for b in books if b in content]
    use_chart = (focus_bazi and not library.LINE.search(content)
                 and not any(c in content for c in '“「"‘')
                 and not re.search(r"月[甲乙丙丁戊己庚辛壬癸]", content)
                 and (not named or named == ["穷通宝鉴"])
                 and any(k in content for k in ("调候", "用神", "喜用", "穷通宝鉴")))
    if use_chart:
        hits = library.monthly_hits(focus_bazi["tiaohou"])
    else:
        hits = library.research(content, selected)
    return {
        "profiles": profiles,
        "readings": readings,
        "technique": selected,
        "chart": focus_bazi,
        "books": books,
        "focus_profile": focus_profile,
        "focus_bazi_context": focus_bazi_context,
        "focus_bazi_is_session": bool(profile and focus_profile and profile.get("id") == focus_profile.get("id")),
        "focus_readings": focus_readings,
        "library_hits": hits,
    }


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
        "max_tokens": settings.get("max_tokens", 4096),
        "assistant_name": settings.get("assistant_name", "玄枢"),
        "configured": ai_client.is_configured(settings),
    }


def _fresh_profile(profile: dict[str, Any] | None) -> dict[str, Any] | None:
    """按当前算法在内存中重算命盘摘要，不改写用户档案。"""
    if not profile:
        return profile
    view = dict(profile)
    view["calendar"] = "公历"
    try:
        dt = datetime.strptime(str(profile.get("birth_datetime", "")).replace("T", " ")[:16], "%Y-%m-%d %H:%M")
        res = bazi.calculate({
            "name": profile.get("name", "命主"),
            "gender": profile.get("gender", "男"),
            "birth_datetime": dt.strftime("%Y-%m-%d %H:%M"),
            "calendar": "公历",
            "city": profile.get("city", ""),
        })
        view["bazi_summary"] = res["summary"]
    except Exception:
        pass
    return view


def _profile_view(profile: dict[str, Any]) -> dict[str, Any]:
    view = _fresh_profile(profile) or {}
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
            "calendar": "公历",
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
        "calendar": "公历",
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
    if "pet" in payload:
        if profile_id:
            raise HTTPException(400, "宠物不能关联个人档案")
        if technique not in ("bazi", "ziwei"):
            raise HTTPException(400, "宠物仅支持八字和紫微斗数")
    elif technique in ("bazi", "ziwei"):
        if profile:
            for key in ("name", "gender", "birth_datetime", "city"):
                if not payload.get(key):
                    payload[key] = profile.get(key, "")
        payload["calendar"] = "公历"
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
    elif technique in ("daliuren", "qimen") and profile:
        for key in ("name", "gender"):
            if not payload.get(key):
                payload[key] = profile.get(key, "")
        if not any(payload.get(k) for k in ("birth_datetime", "birth_year", "benming", "benming_gan", "xingnian")):
            payload["birth_datetime"] = profile.get("birth_datetime", "")
    elif technique == "hepan":
        a_id = _check_profile_id(payload.get("profile_a_id"))
        b_id = _check_profile_id(payload.get("profile_b_id"))
        if not a_id or not b_id:
            raise HTTPException(400, "请选择两位命主档案后再进行合盘")
        if a_id == b_id:
            raise HTTPException(400, "请选择两位不同命主进行合盘")
        payload["profile_a_id"] = a_id
        payload["profile_b_id"] = b_id
        payload["profile_a"] = db.get_profile(a_id)
        payload["profile_b"] = db.get_profile(b_id)
        payload["relation_type"] = payload.get("relation_type") or "情侣"
        profile_id = a_id
        profile = payload["profile_a"]
    try:
        result = engine.calculate(technique, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"推演过程出现异常：{exc}")
    if technique == "hepan":
        payload.pop("profile_a", None)
        payload.pop("profile_b", None)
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
    return {"items": db.list_reading_meta(limit=100, technique=technique, q=q)}


@app.get("/api/readings/{reading_id}")
def reading_detail(reading_id: int) -> dict[str, Any]:
    item = db.get_reading(reading_id)
    if not item:
        raise HTTPException(404, "推演记录不存在")
    return {"item": pets.restore(item)}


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
    item = pets.restore(item)
    settings = db.get_settings()
    if not ai_client.is_configured(settings):
        raise HTTPException(400, "尚未配置大模型接口，请先在设置中填写接口地址、密钥与模型")
    profile = _fresh_profile(db.get_profile(item["profile_id"])) if item.get("profile_id") else None
    system_prompt = prompts.build_system_prompt(
        "pet" if item["result"].get("pet") else item["technique"],
        profile, engine.result_context(item["result"]), settings.get("assistant_name", "玄枢")
    )
    settings, system_prompt = await run_in_threadpool(
        study.prepare, settings, system_prompt, item["technique"], "", item["result"])
    user_prompt = prompts.build_reading_prompt(item["technique"], item["result"])
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    async def gen() -> AsyncIterator[str]:
        full = ""
        try:
            if item["result"].get("pet"):
                full = await pet_reply.render(settings, messages, item["result"])
                yield _sse("delta", {"content": full})
            else:
                async for clean in grounded_stream(settings, messages):
                    full += clean
                    yield _sse("delta", {"content": clean})
            final = full.strip()
            if not final:
                raise ai_client.AIError("接口未返回有效内容，请检查模型配置")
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
    technique = session.get("technique") or "bazi"

    user_msg = db.add_chat_message(session_id, "user", content)
    history = db.list_chat_messages(session_id)

    if session.get("title") in ("新的问命", "", None):
        title = content[:16] + ("…" if len(content) > 16 else "")
        db.update_chat_session(session_id, {"title": sanitize_text(title)})

    # 为对话补充结构化命盘上下文，并按需读取档案、记录与典籍
    pet, history = pet_chat.select(session_id, history, technique)
    profile = db.get_profile(session["profile_id"]) if not pet and session.get("profile_id") else None
    res = None
    resources = {}
    if not pet:
        subjects = db.chat_subjects(session_id)
        previous_id = next((m["id"] for m in reversed(history[:-1]) if m["role"] == "user"), None)
        previous = subjects.get(previous_id)
        if previous and previous[0] != session.get("profile_id"):
            previous = None
        resources = await run_in_threadpool(_collect_chat_resources, profile, technique, content, previous)
        profile = resources.get("focus_profile")
        technique = resources["technique"]
        chosen = resources["focus_readings"]
        subject = (session.get("profile_id"), profile.get("id") if profile else None,
                   chosen[0]["id"] if len(chosen) == 1 else None, technique)
        db.link_chat_subject(user_msg["id"], subject)
        start = user_msg["id"]
        for msg in reversed(history[:-1]):
            if msg["role"] == "user":
                if subjects.get(msg["id"]) != subject:
                    break
                start = msg["id"]
        history = [m for m in history if m["id"] >= start]
    analysis_question = content
    if not pet and not resources["focus_readings"] and re.search(r"那年|该年|这一年|那一年|这年|接着看", content):
        for message in reversed(history[:-1]):
            if message["role"] == "user" and (year := requested_year(message["content"])):
                if not requested_year(content):
                    analysis_question = f"{year}年 " + content
                break
    focus_profile = profile
    context_text = ""
    if pet:
        technique = "pet"
        if pet.item:
            context_text = f"推演记录{pet.item['seq']}，" + engine.result_context(pet.item["result"])
    elif resources["focus_readings"]:
        if len(resources["focus_readings"]) == 1:
            res = resources["focus_readings"][0]["result"]
    elif technique == "bazi" and profile:
        res = resources["chart"]
        context_text = resources["focus_bazi_context"]
    elif technique == "ziwei":
        if profile:
            try:
                res = ziwei.calculate({
                    "year": requested_year(analysis_question),
                    "name": profile["name"],
                    "gender": profile["gender"],
                    "birth_datetime": profile["birth_datetime"],
                })
                context_text = engine.result_context(res)
            except Exception:
                context_text = ""
        if not context_text:
            context_text = "用户当前以紫微斗数问命。如用户给出出生年月日时与性别，可按紫微斗数安星法为其排盘并解读。"
    elif technique == "qimen":
        try:
            m = re.search(r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?\s*(?:(\d{1,2})[:时点](\d{1,2})?)?", content)
            if m:
                y, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
                hh = int(m.group(4)) if m.group(4) else 12
                mi = int(m.group(5)) if m.group(5) else 0
                qm_dt = datetime(y, mo, dd, hh, mi)
            else:
                qm_dt = datetime.now()
            qm_method = "chaibu" if "拆补" in content else "zhirun"
            qm_payload = {
                "datetime": qm_dt.strftime("%Y-%m-%d %H:%M"),
                "method": qm_method,
                "question": content,
            }
            if profile:
                if profile.get("birth_datetime"):
                    qm_payload["birth_datetime"] = profile["birth_datetime"]
                if profile.get("gender"):
                    qm_payload["gender"] = profile["gender"]
                if profile.get("name"):
                    qm_payload["name"] = profile["name"]
            res = qimen.calculate(qm_payload)
            context_text = engine.result_context(res)
        except Exception:
            context_text = "用户正在以奇门遁甲问事。如用户给出起局时间与所问事项，可按超神接气置闰或拆补定局，布九宫星门神后依用神论断。"
    elif technique == "daliuren":
        try:
            m = re.search(r"(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?\s*(?:(\d{1,2})[:时点](\d{1,2})?)?", content)
            if m:
                y, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
                hh = int(m.group(4)) if m.group(4) else 12
                mi = int(m.group(5)) if m.group(5) else 0
                lr_dt = datetime(y, mo, dd, hh, mi)
            else:
                lr_dt = datetime.now()
            lr_payload = {"datetime": lr_dt.strftime("%Y-%m-%d %H:%M"), "question": content}
            if profile:
                if profile.get("birth_datetime"):
                    lr_payload["birth_datetime"] = profile["birth_datetime"]
                if profile.get("gender"):
                    lr_payload["gender"] = profile["gender"]
                if profile.get("name"):
                    lr_payload["name"] = profile["name"]
            res = daliuren.calculate(lr_payload)
            context_text = engine.result_context(res)
        except Exception:
            context_text = "用户正在以大六壬问事。如用户给出起课时间与所问事项，可按月将加时布天地盘、立四课取三传并参本命行年论断。"
    elif technique in ("meihua", "liuyao"):
        context_text = "用户正在以" + engine.TECHNIQUE_LABELS.get(technique, technique) + "方式问事。如用户给出数字或具体问题，可结合卦理进行推演并说明方法。"
    # 本地目录用于解析对象，模型仅接收本次授权取用的资料。
    scoped = {k: resources[k] for k in ("books", "focus_readings", "library_hits") if k in resources}
    if not pet and re.search(r"有哪些档案|有哪些人|档案列表|列出档案", content):
        scoped["profiles"] = [{"seq": p.get("seq"), "id": p["id"], "name": p["name"]}
                              for p in resources["profiles"]]
    if not pet and re.search(r"记录目录|记录列表|有哪些记录|列出记录", content):
        scoped["readings"] = [{k: r.get(k) for k in ("seq", "id", "title", "technique", "created_at")}
                              for r in resources["readings"]]
    resource_text = await run_in_threadpool(engine.build_resource_context, scoped)

    system_prompt = prompts.build_system_prompt(
        technique, profile, context_text, settings.get("assistant_name", "玄枢"), resource_text
    )
    configured = ai_client.is_configured(settings) and not (pet and pet.question)

    if configured:
        target = pet.item["result"] if pet and pet.item else res
        settings, system_prompt = await run_in_threadpool(
            study.prepare, settings, system_prompt, target["technique"] if target else technique,
            analysis_question, target, resources.get("library_hits"))
    messages = [{"role": "system", "content": system_prompt}]
    for m in history[-14:]:
        if m["role"] in ("user", "assistant"):
            messages.append({"role": m["role"], "content": m["content"]})

    async def gen() -> AsyncIterator[str]:
        full = ""
        try:
            if configured and pet:
                full = await pet_reply.render(settings, messages, pet.item["result"], content, first=len(history) == 1)
                yield _sse("delta", {"content": full})
            elif configured:
                async for clean in grounded_stream(settings, messages):
                    full += clean
                    yield _sse("delta", {"content": clean})
                full = full.strip()
                if not full:
                    raise ai_client.AIError("接口未返回有效内容，请检查模型配置")
            elif pet:
                full = pet.question or pet_reply.compose(pet.item["result"], "", content)
                yield _sse("delta", {"content": full})
            else:
                full = engine.resource_reply(content, resources, focus_profile, technique)
                if not full:
                    full = engine.offline_reply(content, focus_profile, technique)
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


@app.get("/api/library/context")
def library_context(book: str, line: int = Query(ge=1, le=10**7),
                    radius: int = Query(4, ge=0, le=20)) -> dict[str, Any]:
    try:
        part = library.corpus.passage(book, max(1, line - radius), line + radius)
        if part["lines"][-1]["line"] < line:
            raise ValueError("行号超出底本范围")
        return part
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


# 静态前端挂载在最后，确保 API 路由优先
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
