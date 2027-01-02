"""从底本逐行生成本地检索库。原文、检索键、章节提示相互独立。"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path
from threading import RLock

from ..config import BOOK_FILES, BOOKS_DIR, DATA_DIR
from .concepts import tokens

_VERSION = 5
EDITIONS = json.loads((BOOKS_DIR / "editions.json").read_text(encoding="utf-8"))
_HEADINGS = {name: dict(info.get("headings", [])) for name, info in EDITIONS.items()}
_VARIANTS = str.maketrans({pair[0]: pair[1] for pair in
                           Path(__file__).with_name("variants.txt").read_text(encoding="utf-8").splitlines()})
_CHAPTER = re.compile(r".{1,18}章第[又一二三四五六七八九十百]+")

_HEADING_RE = re.compile(
    r"^(?:三[春夏秋冬][甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"(?:正|二|三|四|五|六|七|八|九|十|十一|十二)月[甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"八九月丁火|正二月戊土|十一二月|论[木火土金水]|论[甲乙丙丁戊己庚辛壬癸][木火土金水]?|"
    r"三[春夏秋冬][甲乙丙丁戊己庚辛壬癸][木火土金水]总论)[：:]?$"
)
_SECTION = re.compile(r"(?:[\u3400-\u9fff]{0,10}卷之?[上中下零一二三四五六七八九十百]+(?:[\s：].{1,20})?"
                      r"|观物篇[一二三四五六七八九十百]+(?:\s.{1,14})?"
                      r"|[一二三四五六七八九十百]{1,4}、[\u3400-\u9fff]{2,8}"
                      r"|第[一二三四五六七八九十百0-9]+[篇卷章节][\u3400-\u9fff]{0,16}"
                      r"|论[\u3400-\u9fff]{1,14}|[\u3400-\u9fff]{1,10}(?:总论|篇))")
_CHART = re.compile(r"(?:(?:[子丑寅卯辰巳午未申酉戌亥]{4})?时日月年|[甲乙丙丁戊己庚辛壬癸]{4}|[子丑寅卯辰巳午未申酉戌亥]{4}"
                    r"|(?:[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]){1,8})")
_GAPS = re.compile(r"[\s，。！？、：；,.!?:;“”‘’（）()《》「」【】\ufeff]+")


def _key(text: str) -> str:
    return _GAPS.sub("", unicodedata.normalize("NFKC", text).casefold().translate(_VARIANTS))


def source_version(path: Path) -> tuple:
    stat = path.stat()
    return path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


@lru_cache(maxsize=16)
def _source(version: tuple) -> str:
    return version[0].read_text(encoding="utf-8-sig")


def source_text(book: str) -> str:
    """保留底本空格，统一换行符以支持跨平台行号。"""
    return _source(source_version(BOOK_FILES[book]))


def _rows(name: str, lines: list[str]):
    title, heading = name, 0
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        key = _key(line)
        if not line:
            kind = "blank"
        elif name == "康熙字典选字":
            title, heading, kind = line.split("	", 1)[0], number, "entry"
        elif line.startswith("录文来源"):
            kind = "source"
        elif _CHART.fullmatch(key):
            kind = "chart"
        elif (line == name or _HEADING_RE.fullmatch(line) or _SECTION.fullmatch(line)
              or _HEADINGS.get(name, {}).get(number) == line or _CHAPTER.fullmatch(line)):
            title, heading, kind = line, number, "heading"
        else:
            kind = "text"
        yield name, number, raw, key, kind, title, heading


class Corpus:
    def __init__(self, books: dict[str, Path], path: Path):
        self.books = books
        self.path = path
        self._lock = RLock()
        self._version = None

    def _sync(self, db: sqlite3.Connection, rebuild: bool) -> None:
        versions = tuple((name, source_version(path)) for name, path in self.books.items())
        if not rebuild and self._version == versions:
            return
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS sources (
                book TEXT PRIMARY KEY, digest TEXT, lines INTEGER, chars INTEGER, sections INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS passages (
                book TEXT, line INTEGER, raw TEXT, folded TEXT, kind TEXT, title TEXT,
                heading_line INTEGER, PRIMARY KEY(book, line))""")
            db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(words, book,
                          tokenize='unicode61')""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS remove_terms AFTER DELETE ON passages
                          BEGIN DELETE FROM terms WHERE rowid=old.rowid; END""")
            old = dict(db.execute("SELECT book,digest FROM sources"))
            refresh = rebuild or db.execute("PRAGMA user_version").fetchone()[0] != _VERSION
            for name in old.keys() - self.books.keys():
                db.execute("DELETE FROM passages WHERE book=?", (name,))
                db.execute("DELETE FROM sources WHERE book=?", (name,))
            for name, path in self.books.items():
                data = path.read_bytes()
                digest = hashlib.sha256(data).hexdigest()
                if not refresh and old.get(name) == digest:
                    continue
                lines = data.decode("utf-8-sig").splitlines()
                db.execute("DELETE FROM passages WHERE book=?", (name,))
                db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?,?)", _rows(name, lines))
                rows = db.execute("SELECT rowid,folded FROM passages WHERE book=?", (name,))
                db.executemany("INSERT INTO terms(rowid,words,book) VALUES (?,?,?)",
                               ((r, tokens(key), name) for r, key in rows))
                count = db.execute("SELECT count(*) FROM passages WHERE book=? AND kind='heading'",
                                   (name,)).fetchone()[0]
                db.execute("INSERT OR REPLACE INTO sources VALUES (?,?,?,?,?)",
                           (name, digest, len(lines), sum(map(len, lines)), count))
            db.execute(f"PRAGMA user_version={_VERSION}")
        self._version = versions

    @contextmanager
    def connect(self, *, rebuild=False):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=20)) as db:
            db.row_factory = sqlite3.Row
            with self._lock:
                if not db.execute("PRAGMA user_version").fetchone()[0]:
                    self._version = None
                self._sync(db, rebuild)
            yield db

    def catalog(self, *, rebuild=False):
        with self.connect(rebuild=rebuild) as db:
            return {r["book"]: dict(r) for r in db.execute("SELECT * FROM sources")}

    def search(self, query: str, book: str | None = None, limit: int = 30):
        words = list(dict.fromkeys(filter(None, map(_key, query.split()))))
        if not words or limit < 1:
            return []
        filters = ["instr(folded, ?) > 0"] * len(words)
        args = list(words)
        if book and book != "全部":
            filters.append("book=?")
            args.append(book)
        sql = """SELECT p.book,line,raw,kind,title,heading_line,digest FROM passages p
                 JOIN sources USING(book) WHERE """ + " AND ".join(filters) + " ORDER BY p.rowid LIMIT ?"
        with self.connect() as db:
            results = []
            for row in db.execute(sql, (*args, limit)):
                hit = dict(row)
                snippet = hit.pop("raw").strip()
                results.append(dict(**hit, id=f"{hit['book']}:{hit['line']}", snippet=snippet,
                                    position=max(0, snippet.find(query))))
            return results

    def passage(self, book: str, start: int, end: int):
        """取闭区间原行，末端超出卷末则截断。"""
        if start < 1 or start > end or book not in self.books:
            raise ValueError("书名或行号无效")
        with self.connect() as db:
            rows = db.execute("""SELECT line,raw AS text,kind,title,heading_line,digest FROM passages
                JOIN sources USING(book) WHERE book=? AND line BETWEEN ? AND ? ORDER BY line""",
                              (book, start, end)).fetchall()
            if not rows:
                raise ValueError("行号超出底本范围")
            lines = [dict(r) for r in rows]
            digest = lines[0]["digest"]
            for line in lines:
                del line["digest"]
            return dict(book=book, digest=digest, lines=lines)

    def unique_quote_line(self, book: str, quote: str) -> int | None:
        """按底本原字原标点查一行内的连续引文，出现于多行时不推测行号。"""
        if book not in self.books or not quote.strip():
            return None
        with self.connect() as db:
            rows = db.execute("SELECT line FROM passages WHERE book=? AND instr(raw, ?) > 0 LIMIT 2",
                              (book, quote)).fetchall()
        return rows[0]["line"] if len(rows) == 1 else None

    def citation_matches(self, book: str, line: int, quote: str, digest: str | None = None) -> bool:
        """引文须在指定行开始且连续，不做标点或空格替换。"""
        if not quote.strip():
            return False
        try:
            part = self.passage(book, line, line + quote.count("\n"))
        except ValueError:
            return False
        if digest is not None and digest != part["digest"]:
            return False
        return quote in "\n".join(item["text"] for item in part["lines"])

    def verify(self):
        """从磁盘重读底本，逐行核对原文、检索键及位置。"""
        with self.connect() as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("索引损坏")
            if db.execute("SELECT count(*) FROM terms").fetchone()[0] != db.execute(
                    "SELECT count(*) FROM passages").fetchone()[0]:
                raise ValueError("全文索引行数不一致")
            for name, path in self.books.items():
                data = path.read_bytes()
                lines = data.decode("utf-8-sig").splitlines()
                meta = db.execute("SELECT * FROM sources WHERE book=?", (name,)).fetchone()
                if not meta or meta["digest"] != hashlib.sha256(data).hexdigest() or meta["lines"] != len(lines):
                    raise ValueError(f"《{name}》版本或行数不一致")
                actual = db.execute("""SELECT p.*, t.words, t.book FROM passages p
                                       JOIN terms t ON p.rowid=t.rowid WHERE p.book=? ORDER BY p.line""", (name,))
                for expected in _rows(name, lines):
                    if tuple(next(actual, ())) != (*expected, tokens(expected[3]), name):
                        raise ValueError(f"《{name}》第{expected[1]}行不一致")
                if next(actual, None) is not None:
                    raise ValueError(f"《{name}》索引有多余行")


corpus = Corpus(BOOK_FILES, DATA_DIR / "classics.sqlite3")
