import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import scrape_xueqiu_corpus  # noqa: E402


class ParseStatusTests(unittest.TestCase):
    def setUp(self):
        self._old_tz = os.environ.get("TZ")
        os.environ["TZ"] = "UTC"
        time.tzset()
        self.addCleanup(self._restore_tz)

    def _restore_tz(self):
        if self._old_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = self._old_tz
        time.tzset()

    def test_parse_status_converts_ms_timestamp(self):
        rec = scrape_xueqiu_corpus.parse_status({"id": 1, "created_at": 1000, "text": "hi"})
        self.assertEqual(rec["created_at"], "1970-01-01 00:00:01")

    def test_parse_status_falls_back_to_description(self):
        rec = scrape_xueqiu_corpus.parse_status({"id": 7, "created_at": 1000, "description": "摘要"})
        self.assertEqual(rec["id"], "user_posts-7")
        self.assertEqual(rec["text"], "摘要")
        self.assertEqual(rec["source"], "post")


class CorpusIoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_load_existing_skips_malformed_lines(self):
        p = self.root / "posts.jsonl"
        p.write_text(
            '{"id": "a", "created_at": "2026-01-01 00:00:00", "text": "x", "source": "post"}\n'
            "{坏行\n"
            '{"id": "b", "created_at": "2026-01-02 00:00:00", "text": "y", "source": "post"}\n',
            encoding="utf-8",
        )
        recs = scrape_xueqiu_corpus.load_existing(p)
        self.assertEqual(set(recs), {"a", "b"})

    def test_write_corpus_sorts_by_created_at(self):
        p = self.root / "out.jsonl"
        # id 字母序故意与日期序相反，防止「碰巧同序」的假绿
        records = {
            "a_late": {"id": "a_late", "created_at": "2026-02-01 00:00:00", "text": "c", "source": "post"},
            "m_nodate": {"id": "m_nodate", "created_at": "", "text": "d", "source": "post"},
            "z_early": {"id": "z_early", "created_at": "2026-01-01 00:00:00", "text": "a", "source": "post"},
        }
        scrape_xueqiu_corpus.write_corpus(p, records)
        ids = [json.loads(line)["id"] for line in p.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(ids, ["z_early", "a_late", "m_nodate"])


class ChallengeAndStateTests(unittest.TestCase):
    def test_is_challenge_detects_html(self):
        self.assertTrue(scrape_xueqiu_corpus.is_challenge("<script>function a(a){}</script>"))
        self.assertFalse(scrape_xueqiu_corpus.is_challenge('{"statuses": []}'))
        self.assertFalse(scrape_xueqiu_corpus.is_challenge(""))
        self.assertFalse(scrape_xueqiu_corpus.is_challenge("   "))

    def test_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            self.assertEqual(scrape_xueqiu_corpus.load_state(p), {})
            scrape_xueqiu_corpus.save_state(p, 246, 631)
            self.assertEqual(
                scrape_xueqiu_corpus.load_state(p), {"next_page": 246, "max_page": 631}
            )


if __name__ == "__main__":
    unittest.main()
