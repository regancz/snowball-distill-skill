import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import export_corpus  # noqa: E402


def make_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE user_posts (id INTEGER PRIMARY KEY, user_id TEXT, created_at TEXT, text TEXT)"
    )
    conn.execute(
        "CREATE TABLE column_articles (id INTEGER PRIMARY KEY, user_id TEXT, title TEXT, created_at TEXT, text TEXT)"
    )
    rows = [
        (1, "u1", "2026-12-01 10:00:00", "u1 帖一"),
        (2, "u1", "2026-12-02 10:00:00", ""),
        (3, "u2", "2026-12-03 10:00:00", "u2 帖一"),
    ]
    conn.executemany("INSERT INTO user_posts VALUES (?,?,?,?)", rows)
    cols = [
        (11, "u1", "专栏A", "2026-11-01 10:00:00", "专栏A 正文"),
        (12, "u2", "专栏B", "2026-11-02 10:00:00", "专栏B 正文"),
        (13, "u2", "空文", "2026-11-03 10:00:00", ""),
    ]
    conn.executemany("INSERT INTO column_articles VALUES (?,?,?,?,?)", cols)
    conn.commit()
    conn.close()


class ExportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.db = self.root / "xq.db"
        make_db(self.db)
        self.out = self.root / "out.jsonl"

    def _load(self):
        return [json.loads(line) for line in self.out.read_text(encoding="utf-8").splitlines()]

    def test_export_without_filter_includes_all_users(self):
        export_corpus.export(self.db, self.out)
        ids = {r["id"] for r in self._load()}
        self.assertEqual(
            ids,
            {"user_posts-1", "user_posts-3", "column_articles-11", "column_articles-12"},
        )

    def test_export_with_user_id_filters(self):
        n = export_corpus.export(self.db, self.out, user_id="u1")
        recs = self._load()
        self.assertEqual(n, 2)
        self.assertEqual({r["id"] for r in recs}, {"user_posts-1", "column_articles-11"})

    def test_export_skips_empty_text(self):
        export_corpus.export(self.db, self.out)
        ids = {r["id"] for r in self._load()}
        self.assertNotIn("user_posts-2", ids)   # 空 text
        self.assertNotIn("column_articles-13", ids)

    def test_export_counts_returned(self):
        for uid in ("", "u1", "u2"):
            out = self.root / f"out_{uid or 'all'}.jsonl"
            n = export_corpus.export(self.db, out, user_id=uid)
            lines = [line for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(n, len(lines), uid)


if __name__ == "__main__":
    unittest.main()
