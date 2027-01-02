from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

from .config import DATA_DIR, DB_PATH, DEFAULT_SETTINGS

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    gender TEXT NOT NULL DEFAULT '男',
    birth_datetime TEXT NOT NULL,
    calendar TEXT NOT NULL DEFAULT '公历',
    city TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    bazi_summary TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    technique TEXT NOT NULL,
    title TEXT NOT NULL,
    profile_id INTEGER,
    input_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    summary TEXT DEFAULT '',
    ai_text TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    profile_id INTEGER,
    technique TEXT DEFAULT 'bazi',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_subjects (
    message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
    binding INTEGER,
    profile_id INTEGER REFERENCES profiles(id) ON DELETE CASCADE,
    reading_id INTEGER REFERENCES readings(id) ON DELETE CASCADE,
    technique TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pet_chat_turns (
    message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
    reading_id INTEGER REFERENCES readings(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


# ---------- settings ----------

def get_settings() -> dict[str, Any]:
    data = dict(DEFAULT_SETTINGS)
    with connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    for row in rows:
        try:
            data[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError:
            data[row["key"]] = row["value"]
    return data


def save_settings(updates: dict[str, Any]) -> dict[str, Any]:
    with connect() as conn:
        for key, value in updates.items():
            if key not in DEFAULT_SETTINGS:
                continue
            conn.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )
    return get_settings()


# ---------- profiles ----------

def list_profiles() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM profiles p2 WHERE p2.id <= p.id) AS seq "
            "FROM profiles p ORDER BY p.updated_at DESC, p.id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_profile(profile_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM profiles p2 WHERE p2.id <= p.id) AS seq "
            "FROM profiles p WHERE p.id=?",
            (profile_id,),
        ).fetchone()
    return row_to_dict(row)


def get_profile_by_number(number: int) -> dict[str, Any] | None:
    """按当前显示序号取档案，序号按创建顺序自动连续编号。"""
    if number < 1:
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM profiles ORDER BY id ASC LIMIT 1 OFFSET ?", (number - 1,)
        ).fetchone()
    return get_profile(row["id"]) if row else None


def create_profile(data: dict[str, Any]) -> dict[str, Any]:
    ts = now_str()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO profiles(name, gender, birth_datetime, calendar, city, notes, bazi_summary, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                data["name"], data["gender"], data["birth_datetime"], data.get("calendar", "公历"),
                data.get("city", ""), data.get("notes", ""), data.get("bazi_summary", ""), ts, ts,
            ),
        )
        pid = cur.lastrowid
    return get_profile(pid)


def update_profile(profile_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
    fields = []
    values: list[Any] = []
    for key in ["name", "gender", "birth_datetime", "calendar", "city", "notes", "bazi_summary"]:
        if key in data:
            fields.append(f"{key}=?")
            values.append(data[key])
    if not fields:
        return get_profile(profile_id)
    fields.append("updated_at=?")
    values.append(now_str())
    values.append(profile_id)
    with connect() as conn:
        conn.execute(f"UPDATE profiles SET {', '.join(fields)} WHERE id=?", values)
    return get_profile(profile_id)


def delete_profile(profile_id: int) -> None:
    with connect() as conn:
        # 档案删除后保留历史记录，但解除其档案关联，避免悬空引用
        conn.execute("UPDATE readings SET profile_id=NULL WHERE profile_id=?", (profile_id,))
        conn.execute("UPDATE chat_sessions SET profile_id=NULL WHERE profile_id=?", (profile_id,))
        conn.execute("DELETE FROM profiles WHERE id=?", (profile_id,))


# ---------- readings ----------

def save_reading(data: dict[str, Any]) -> dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO readings(technique, title, profile_id, input_json, result_json, summary, ai_text, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                data["technique"], data["title"], data.get("profile_id"),
                json.dumps(data.get("input", {}), ensure_ascii=False),
                json.dumps(data.get("result", {}), ensure_ascii=False),
                data.get("summary", ""), data.get("ai_text", ""), now_str(),
            ),
        )
        rid = cur.lastrowid
    return get_reading(rid)


def _reading_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if not row:
        return None
    item = dict(row)
    item["input"] = json.loads(item.pop("input_json") or "{}")
    item["result"] = json.loads(item.pop("result_json") or "{}")
    return item


def get_reading(reading_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT r.*, (SELECT COUNT(*) FROM readings r2 WHERE r2.id <= r.id) AS seq "
            "FROM readings r WHERE r.id=?",
            (reading_id,),
        ).fetchone()
    return _reading_row(row)


def get_reading_by_number(number: int) -> dict[str, Any] | None:
    """按当前显示序号取记录，序号随剩余记录自动连续更新。"""
    if number < 1:
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM readings ORDER BY id ASC LIMIT 1 OFFSET ?", (number - 1,)
        ).fetchone()
    return get_reading(row["id"]) if row else None


def list_reading_meta(limit: int = 60, technique: str | None = None, q: str | None = None,
                      *, pets_only: bool | None = None) -> list[dict[str, Any]]:
    sql = (
        "SELECT id, technique, title, profile_id, input_json, summary, created_at, "
        "(SELECT COUNT(*) FROM readings r2 WHERE r2.id <= readings.id) AS seq, "
        "CASE WHEN ai_text IS NOT NULL AND ai_text != '' THEN 1 ELSE 0 END AS has_ai "
        "FROM readings"
    )
    where: list[str] = []
    params: list[Any] = []
    if pets_only is not None:
        where.append("json_type(input_json, '$.pet') = 'object'" if pets_only
                     else "json_type(input_json, '$.pet') IS NULL")
    if technique:
        where.append("technique=?")
        params.append(technique)
    if q:
        where.append("(title LIKE ? OR summary LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["input"] = json.loads(item.pop("input_json") or "{}")
        item["has_ai"] = bool(item["has_ai"])
        result.append(item)
    return result


def update_reading_ai(reading_id: int, ai_text: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE readings SET ai_text=? WHERE id=?", (ai_text, reading_id))


def delete_reading(reading_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM readings WHERE id=?", (reading_id,))


# ---------- chats ----------

def list_chat_sessions() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT s.*, (SELECT COUNT(*) FROM chat_messages m WHERE m.session_id=s.id) AS message_count "
            "FROM chat_sessions s ORDER BY s.updated_at DESC, s.id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_chat_session(session_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM chat_sessions WHERE id=?", (session_id,)).fetchone()
    return row_to_dict(row)


def create_chat_session(data: dict[str, Any]) -> dict[str, Any]:
    ts = now_str()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO chat_sessions(title, profile_id, technique, created_at, updated_at) VALUES(?,?,?,?,?)",
            (data.get("title") or "新的问命", data.get("profile_id"), data.get("technique") or "bazi", ts, ts),
        )
        sid = cur.lastrowid
    return get_chat_session(sid)


def update_chat_session(session_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
    fields = []
    values: list[Any] = []
    for key in ["title", "profile_id", "technique"]:
        if key in data:
            fields.append(f"{key}=?")
            values.append(data[key])
    if fields:
        fields.append("updated_at=?")
        values.append(now_str())
        values.append(session_id)
        with connect() as conn:
            conn.execute(f"UPDATE chat_sessions SET {', '.join(fields)} WHERE id=?", values)
    return get_chat_session(session_id)


def delete_chat_session(session_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM chat_messages WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))


def list_chat_messages(session_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE session_id=? ORDER BY id ASC", (session_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def chat_subjects(session_id: int) -> dict[int, tuple]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT s.* FROM chat_subjects s JOIN chat_messages m ON m.id=s.message_id "
            "WHERE m.session_id=?", (session_id,))
        return {r["message_id"]: (r["binding"], r["profile_id"], r["reading_id"], r["technique"])
                for r in rows}


def link_chat_subject(message_id: int, subject: tuple) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO chat_subjects VALUES (?,?,?,?,?)", (message_id, *subject))


def pet_chat_turns(session_id: int) -> dict[int, int | None]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT message_id, reading_id FROM pet_chat_turns JOIN chat_messages ON id=message_id "
            "WHERE session_id=?", (session_id,))
        return {row["message_id"]: row["reading_id"] for row in rows}


def link_pet_turn(message_id: int, reading_id: int | None) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO pet_chat_turns VALUES(?, (SELECT id FROM readings WHERE id=?))",
                     (message_id, reading_id))


def add_chat_message(session_id: int, role: str, content: str) -> dict[str, Any]:
    ts = now_str()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO chat_messages(session_id, role, content, created_at) VALUES(?,?,?,?)",
            (session_id, role, content, ts),
        )
        mid = cur.lastrowid
        conn.execute("UPDATE chat_sessions SET updated_at=? WHERE id=?", (ts, session_id))
        row = conn.execute("SELECT * FROM chat_messages WHERE id=?", (mid,)).fetchone()
    return dict(row)


def stats() -> dict[str, int]:
    with connect() as conn:
        profiles = conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        readings = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        chats = conn.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0]
        messages = conn.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0]
    return {"profiles": profiles, "readings": readings, "chats": chats, "messages": messages}
