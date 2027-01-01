from __future__ import annotations

import re

_REPLACE_MAP = {
    "·": "，",
    "•": "，",
    "・": "，",
    "/": "、",
    "／": "、",
    "\\": "、",
    "—": "，",
    "–": "，",
    "―": "，",
    "－": "，",
    "（": "，",
    "）": "，",
    "(": "，",
    ")": "，",
}


def sanitize_text(text: str) -> str:
    """清理模型或模板输出中的禁用符号，保留中文标点与正常语义。"""
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    for bad, good in _REPLACE_MAP.items():
        text = text.replace(bad, good)
    # 清理多余空白与连续标点
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"[，、]{2,}", "，", text)
    text = re.sub(r"，([。！？；：])", r"\1", text)
    text = re.sub(r"([。！？；：])，", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class StreamSanitizer:
    """流式输出净化器，处理跨分片的禁用符号并保留括注。"""

    def __init__(self) -> None:
        self.last = ""

    def feed(self, chunk: str) -> str:
        out = []
        last = self.last
        for ch in chunk:
            mapped = _REPLACE_MAP.get(ch, ch)
            # 跨分片清理重复标点，避免出现 ，、 或 ，。 这样的拼接
            if mapped in "，、" and last in "，、":
                continue
            if mapped == "，" and last in "。！？；：":
                continue
            if mapped in "。！？；：" and last == "，":
                if out:
                    out[-1] = mapped
                else:
                    out.append(mapped)
                last = mapped
                continue
            out.append(mapped)
            last = mapped
        self.last = last
        return "".join(out)

    def flush(self) -> str:
        return ""


def sanitize_payload(value):
    """递归净化可序列化数据中的字符串。"""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_payload(v) for v in value]
    if isinstance(value, dict):
        if value.get("verbatim") is True:
            return value.copy()
        return {k: v if k in {"snippet", "passages", "paragraphs", "case_references", "original"} else sanitize_payload(v) for k, v in value.items()}
    return value
