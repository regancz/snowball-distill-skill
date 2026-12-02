import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import corpus  # noqa: E402
import since  # noqa: E402


class SinceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cdir = self.tmp / "authors" / "author_a" / "corpus"
        self.cdir.mkdir(parents=True)
        records = [
            {"id": "d", "created_at": "2026-01-03", "text": "d", "source": "post"},
            {"id": "b", "created_at": "2026-01-01 08:00:00", "text": "b", "source": "post"},
            {"id": "c", "created_at": "2026-01-02", "text": "c", "source": "post"},
            {"id": "a", "created_at": "2025-12-31", "text": "a", "source": "post"},
        ]
        with (self.cdir / "posts.jsonl").open("w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        self._old_root = os.environ.get("SBD_REPO_ROOT")
        os.environ["SBD_REPO_ROOT"] = str(self.tmp)

    def tearDown(self):
        if self._old_root is None:
            os.environ.pop("SBD_REPO_ROOT", None)
        else:
            os.environ["SBD_REPO_ROOT"] = self._old_root
        shutil.rmtree(self.tmp)

    def _write_meta(self, cutoff):
        (self.tmp / "authors" / "author_a" / "meta.json").write_text(
            json.dumps({"corpus_cutoff": cutoff}), encoding="utf-8"
        )

    def _write_meta_raw(self, raw):
        (self.tmp / "authors" / "author_a" / "meta.json").write_text(raw, encoding="utf-8")

    def test_posts_since_filters_and_sorts(self):
        posts = since.posts_since("author_a", "2026-01-01")
        self.assertEqual([p["id"] for p in posts], ["c", "d"])

    def test_posts_since_reads_cutoff_from_meta(self):
        self._write_meta("2026-01-02")
        self.assertEqual(since.cutoff_from_meta("author_a"), "2026-01-02")
        posts = since.posts_since("author_a", since.cutoff_from_meta("author_a"))
        self.assertEqual([p["id"] for p in posts], ["d"])

    def test_since_missing_meta_exits_nonzero(self):
        code = since.main(["since.py", "--author", "author_a"])
        self.assertEqual(code, 2)

    def test_since_wrong_type_meta_exits_nonzero(self):
        self._write_meta_raw("[1, 2, 3]")
        code = since.main(["since.py", "--author", "author_a"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
