"""运行 python -m app.knowledge --help 查看底本管理命令。"""

import argparse
import hashlib
import json

from . import library
from .corpus import EDITIONS, corpus, source_text

# 排盘引用以此版底本分行。换版后先检查固定段落和命例，再更新指纹。
_RULE_EDITIONS = {
    "穷通宝鉴": "4b6f5c6131afe12b467ca323eaf1fdcb43e6eb2c37650e06e4217293779e7ef2",
    "滴天髓": "b1c2904705c5fc0d73e3f23c301f75f2cbda152dfd5811f3c61b2b264ea0ca44",
}


def verify_rules():
    from ..core import yongshen

    for name, edition in EDITIONS.items():
        source = source_text(name)
        rows = source.splitlines()
        if hashlib.sha256(source.encode()).hexdigest() != edition["sha256"]:
            raise ValueError(f"《{name}》与来源清单版本不符")
        first = 1
        for page in edition["sources"]:
            if page["start"] != first or page["end"] < first or not (page.get("oldid") or page.get("url")):
                raise ValueError(f"《{name}》来源页行号不连续")
            first = page["end"] + 1
        if first != len(rows)+1 or any(rows[n-1].strip() != title for n, title in edition.get("headings", [])):
            raise ValueError(f"《{name}》来源页或篇目错位")
    for name, expected in _RULE_EDITIONS.items():
        text = source_text(name)
        if hashlib.sha256(text.encode()).hexdigest() != expected:
            raise ValueError(f"《{name}》底本已变化，请复核排盘引文和定位后更新版本")
    counts = {"调候条目": 0, "原句": 0, "用神命例": 0}
    original = source_text("穷通宝鉴").splitlines()
    for stem in "甲乙丙丁戊己庚辛壬癸":
        for month in library._MONTH_NAMES:
            passages = library.qiongtong_lookup(stem, month)["passages"]
            if not passages:
                raise ValueError(f"{stem}{month}无原句")
            counts["调候条目"] += 1
            for item in passages:
                line = item["line"]
                if not item["text"] or item["text"] not in original[line - 1] or "录文来源" in item["text"]:
                    raise ValueError(f"《穷通宝鉴》第{line}行引文不符")
                counts["原句"] += 1
    for group in yongshen._cases(source_text("滴天髓")).values():
        for case in group:
            if not corpus.citation_matches(case["source"], case["line"], case["text"]):
                raise ValueError(f"《滴天髓》第{case['line']}行评语不符")
            counts["用神命例"] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description="本地典籍库，行号从 1 开始")
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("build", help="重建索引")
    commands.add_parser("verify", help="核对所有原行及排盘所用引文")
    search = commands.add_parser("search", help="按同一行内的所有关键词检索")
    search.add_argument("query")
    search.add_argument("--book", choices=corpus.books)
    search.add_argument("--limit", type=int, default=10)
    ask = commands.add_parser("research", help="按问题匹配古籍，连读条件、评注与对照命例")
    ask.add_argument("query")
    ask.add_argument("--book", choices=corpus.books)
    ask.add_argument("--technique", default="")
    ask.add_argument("--limit", type=int, default=6)
    read = commands.add_parser("read", help="读取指定范围，含首尾行")
    read.add_argument("book", choices=corpus.books)
    read.add_argument("start", type=int)
    read.add_argument("end", type=int, nargs="?")
    check = commands.add_parser("check", help="核对连续原文，可同时限定底本 SHA-256")
    check.add_argument("book", choices=corpus.books)
    check.add_argument("line", type=int)
    check.add_argument("quote")
    check.add_argument("--digest")
    args = parser.parse_args()
    try:
        if args.cmd == "check":
            if not corpus.citation_matches(args.book, args.line, args.quote, args.digest):
                parser.error("引文、行号或版本不符")
            print("原文一致")
        elif args.cmd == "search":
            for hit in corpus.search(args.query, args.book, args.limit):
                print(json.dumps(hit, ensure_ascii=False))
        elif args.cmd == "research":
            from .evidence import format_hits
            hits = library.research(args.query, args.technique, book=args.book, limit=args.limit)
            print(format_hits(hits))
        elif args.cmd == "read":
            part = corpus.passage(args.book, args.start, args.end if args.end is not None else args.start)
            print(args.book, part["digest"])
            for row in part["lines"]:
                print(f"{row['line']}\t{row['text']}")
        else:
            books = corpus.catalog(rebuild=args.cmd == "build")
            for name, item in books.items():
                print(name, item["lines"], item["digest"])
            if args.cmd == "verify":
                corpus.verify()
                print(sum(b["lines"] for b in books.values()), "行一致", verify_rules())
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
