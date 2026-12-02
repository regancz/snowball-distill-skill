import json
import math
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
import search  # noqa: E402

FIXTURE_POSTS = REPO_ROOT / "tests" / "fixtures" / "author_a" / "corpus" / "posts.jsonl"


class QueryTermsTests(unittest.TestCase):
    def test_query_terms_bigrams_chinese(self):
        terms = search.query_terms("心动估值")
        for bigram in ("心动", "动估", "估值"):
            self.assertIn(bigram, terms)


class RecencyTests(unittest.TestCase):
    def test_recency_boost_exact_values(self):
        ref = datetime(2026, 1, 1)
        self.assertAlmostEqual(search.recency_boost("2026-01-01", ref), 2.0)
        self.assertAlmostEqual(search.recency_boost("2025-01-01", ref), 1.0)
        self.assertAlmostEqual(search.recency_boost("2024-01-02", ref), 0.5, places=2)


class ScoreTests(unittest.TestCase):
    def test_score_phrase_match_beats_single_term(self):
        ref = datetime(2026, 1, 1)
        terms = ["TapTap", "估值"]
        phrase = "TapTap 估值"
        with_phrase = {"id": "a", "created_at": "2026-01-01", "text": "TapTap 估值", "source": "post"}
        without = {"id": "b", "created_at": "2026-01-01", "text": "TapTap中估值", "source": "post"}
        sa = search.score_post(with_phrase, terms, phrase, ref)
        sb = search.score_post(without, terms, phrase, ref)
        self.assertIsNotNone(sa)
        self.assertIsNotNone(sb)
        self.assertGreater(sa, sb)

    def test_score_golden_value(self):
        ref = datetime(2026, 1, 1)
        post = {"id": "a", "created_at": "2026-01-01", "text": "TapTap 估值", "source": "post"}
        score = search.score_post(post, ["TapTap", "估值"], "TapTap 估值", ref)
        expected = (2 * (1 + math.log(2)) + 5.0) / (1 + math.log(1 + 9 / 500)) + 2.0
        self.assertAlmostEqual(score, expected, places=4)

    def test_score_no_match_returns_none(self):
        ref = datetime(2026, 1, 1)
        post = {"id": "a", "created_at": "2026-01-01", "text": "无关内容", "source": "post"}
        self.assertIsNone(search.score_post(post, ["TapTap"], "TapTap", ref))


class TmpRootMixin:
    def make_root(self, records_by_file, meta=None):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        cdir = root / "authors" / "author_a" / "corpus"
        cdir.mkdir(parents=True)
        for fname, records in records_by_file.items():
            with (cdir / fname).open("w", encoding="utf-8") as f:
                for r in records:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        if meta is not None:
            (root / "authors" / "author_a" / "meta.json").write_text(
                json.dumps(meta, ensure_ascii=False), encoding="utf-8"
            )
        self._old_root = os.environ.get("SBD_REPO_ROOT")
        os.environ["SBD_REPO_ROOT"] = str(root)
        self.addCleanup(self._restore_root)
        return root

    def make_fixture_root(self):
        return self.make_root({"posts.jsonl": [json.loads(l) for l in FIXTURE_POSTS.read_text(encoding="utf-8").splitlines() if l.strip()]})

    def _restore_root(self):
        if self._old_root is None:
            os.environ.pop("SBD_REPO_ROOT", None)
        else:
            os.environ["SBD_REPO_ROOT"] = self._old_root


class SearchTests(TmpRootMixin, unittest.TestCase):
    def test_recency_anchor_follows_corpus_latest(self):
        p_old = {"id": "p-old", "created_at": "2025-01-01", "text": "估值讨论", "source": "post"}
        p_new = {"id": "p-new", "created_at": "2026-01-01", "text": "估值讨论", "source": "post"}
        self.make_root({"posts.jsonl": [p_old, p_new]})
        res_a = {r["id"]: r["score"] for r in search.search("author_a", "估值讨论", 5)}
        self.make_root({
            "posts.jsonl": [
                p_old,
                p_new,
                {"id": "p-latest", "created_at": "2027-01-01", "text": "无关内容", "source": "post"},
            ]
        })
        res_b = {r["id"]: r["score"] for r in search.search("author_a", "估值讨论", 5)}
        self.assertGreater(res_a["p-new"], res_a["p-old"])
        self.assertAlmostEqual(res_b["p-old"] - res_a["p-old"], -0.5, places=1)

    def test_mixed_language_query_hits(self):
        self.make_fixture_root()
        results = search.search("author_a", "TapTap 估值", 5)
        self.assertTrue(results)
        self.assertIn("TapTap", results[0]["snippet"])

    def test_search_missing_author_raises_corpus_error(self):
        self.make_fixture_root()
        with self.assertRaises(corpus.CorpusError):
            search.search("nobody", "TapTap", 5)

    def test_get_stats_without_meta_marks_unknown(self):
        self.make_fixture_root()
        stats = search.get_stats("author_a")
        self.assertEqual(stats["author"], "author_a")
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["date_range"], ["2025-10-01 00:00:00", "2026-10-01 00:00:00"])
        self.assertEqual(stats["corpus_cutoff"], "unknown")
        self.assertEqual(stats["distilled_at"], "unknown")
        self.assertEqual(stats["knowledge_version"], "unknown")

    def test_get_stats_wrong_type_meta_marks_unknown(self):
        root = self.make_fixture_root()
        (root / "authors" / "author_a" / "meta.json").write_text("[1,2,3]", encoding="utf-8")
        stats = search.get_stats("author_a")
        self.assertEqual(stats["corpus_cutoff"], "unknown")
        self.assertEqual(stats["knowledge_version"], "unknown")

    def test_search_empty_corpus_raises_corpus_error(self):
        root = self.make_fixture_root()
        (root / "authors" / "author_a" / "corpus" / "posts.jsonl").write_text("", encoding="utf-8")
        with self.assertRaises(corpus.CorpusError):
            search.search("author_a", "TapTap", 5)


class SnippetTests(unittest.TestCase):
    def test_snippet_is_clean_and_centered(self):
        text = "<p>" + "x" * 300 + " 目标词 TapTap 在中间 " + "y" * 300 + "</p>"
        snippet, found = search.extract_snippet(text, ["TapTap"], window=200)
        self.assertTrue(found)
        self.assertIn("TapTap", snippet)
        self.assertNotIn("<", snippet)
        self.assertTrue(snippet.startswith("..."))
        self.assertTrue(snippet.endswith("..."))


if __name__ == "__main__":
    unittest.main()
