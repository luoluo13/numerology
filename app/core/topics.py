"""显式选题由各入口先处理。自由提问优先匹配专门的词讼词。"""
LEGAL = ("官司", "诉讼", "官非", "起诉", "开庭", "仲裁", "词讼")


def is_litigation(text):
    return any(k in text for k in LEGAL)


def match_topic(text, entries):
    if is_litigation(text):
        return next(rule for _,rule in entries if rule["topic"] == "词讼官非")
    return next((rule for words,rule in entries if any(k in text for k in words)),None)
