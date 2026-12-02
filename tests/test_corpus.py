import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import corpus  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "sample_corpus"


class ParseDateTests(unittest.TestCase):
    def test_parse_date_accepts_datetime_and_date(self):
        self.assertEqual(corpus.parse_date("2026-05-05 22:11:30"), datetime(2026, 5, 5))
        self.assertEqual(corpus.parse_date("2026-05-05"), datetime(2026, 5, 5))
        self.assertIsNone(corpus.parse_date("garbage"))
        self.assertIsNone(corpus.parse_date(""))


class CleanHtmlTests(unittest.TestCase):
    def test_clean_html_strips_tags_and_braces(self):
        self.assertEqual(corpus.clean_html('<p><a href="x">$A$</a></p>{k}'), "$A$")
        self.assertEqual(corpus.clean_html("a  b\n\tc"), "a b c")


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.corpus_dir = self.tmp / "authors" / "sample" / "corpus"
        self.corpus_dir.mkdir(parents=True)
        shutil.copy(FIXTURES / "good.jsonl", self.corpus_dir / "good.jsonl")
        self._old_root = os.environ.get("SBD_REPO_ROOT")
        os.environ["SBD_REPO_ROOT"] = str(self.tmp)

    def tearDown(self):
        if self._old_root is None:
            os.environ.pop("SBD_REPO_ROOT", None)
        else:
            os.environ["SBD_REPO_ROOT"] = self._old_root
        shutil.rmtree(self.tmp)

    def test_load_corpus_merges_sorted_jsonl(self):
        posts = corpus.load_corpus("sample")
        self.assertEqual(len(posts), 2)
        self.assertEqual({p["source"] for p in posts}, {"post", "column"})

    def test_load_corpus_missing_author_raises(self):
        with self.assertRaises(corpus.CorpusError):
            corpus.load_corpus("nobody")

    def test_load_corpus_empty_raises(self):
        (self.corpus_dir / "good.jsonl").unlink()
        with self.assertRaises(corpus.CorpusError):
            corpus.load_corpus("sample")
        (self.corpus_dir / "empty.jsonl").write_text("", encoding="utf-8")
        with self.assertRaises(corpus.CorpusError):
            corpus.load_corpus("sample")

    def test_load_meta_missing_raises(self):
        with self.assertRaises(corpus.MetaError):
            corpus.load_meta("sample")
        (self.tmp / "authors" / "sample" / "meta.json").write_text(
            "{not json", encoding="utf-8"
        )
        with self.assertRaises(corpus.MetaError):
            corpus.load_meta("sample")
        (self.tmp / "authors" / "sample" / "meta.json").write_text(
            "[1, 2, 3]", encoding="utf-8"
        )
        with self.assertRaises(corpus.MetaError):
            corpus.load_meta("sample")


if __name__ == "__main__":
    unittest.main()
