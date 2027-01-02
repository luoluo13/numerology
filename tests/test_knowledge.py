import tempfile
import unittest
from pathlib import Path

from app.knowledge import library
from app.knowledge.corpus import Corpus


class CorpusTests(unittest.TestCase):
    def test_source_lines_search_and_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "底本.txt"
            source = ["卷一", "短句", "又一句", "", "时日月年", "庚丁己壬", "　甲木，正月。"]
            path.write_bytes(("\r\n".join(source) + "\r\n").encode("utf-8-sig"))
            db = Corpus({"底本": path}, path.with_suffix(".sqlite3"))
            db.verify()
            part = db.passage("底本", 1, 20)
            self.assertEqual([line["text"] for line in part["lines"]], source)
            self.assertEqual(db.search("又一句")[0]["line"], 3)
            self.assertEqual(db.search("庚丁己壬")[0]["kind"], "chart")
            self.assertEqual(db.search("正月 甲木")[0]["line"], 7)
            self.assertEqual(db.search("甲木正月")[0]["snippet"], source[-1].strip())
            self.assertEqual(db.unique_quote_line("底本", "甲木，正月"), 7)
            self.assertIsNone(db.unique_quote_line("底本", "甲木正月"))
            self.assertIsNone(db.unique_quote_line("底本", "句"))
            self.assertIsNone(db.unique_quote_line("底本", " "))
            self.assertTrue(db.citation_matches("底本", 5, "时日月年\n庚丁己壬", part["digest"]))
            self.assertFalse(db.citation_matches("底本", 7, "甲木正月"))
            self.assertFalse(db.citation_matches("底本", 2, "又一句"))
            path.write_text("卷一\n短句\n新句", encoding="utf-8")
            self.assertEqual(db.search("又一句"), [])
            self.assertEqual(db.search("新句")[0]["line"], 3)
            self.assertFalse(db.citation_matches("底本", 2, "短句", part["digest"]))
            with self.assertRaises(ValueError):
                db.passage("../底本", 1, 1)
            with db.connect() as conn, conn:
                conn.execute("UPDATE passages SET raw='错字' WHERE line=2")
            with self.assertRaisesRegex(ValueError, "第2行"):
                db.verify()
            db.catalog(rebuild=True)
            db.verify()

    def test_monthly_quotes_and_tables(self):
        self.assertEqual(library.search("时日月年", "穷通宝鉴")[0]["line"], 178)
        self.assertEqual(library.qiongtong_lookup("丁", "九月")["title"], "八九月丁火")
        self.assertEqual(library.qiongtong_lookup("丁", "十二月")["title"], "三冬丁火")
        doc = library.qiongtong_lookup("癸", "十二月")
        self.assertEqual(doc["lines"][-1], 1363)
        self.assertIn("录文来源", library.corpus.passage("穷通宝鉴", 1365, 1365)["lines"][0]["text"])
