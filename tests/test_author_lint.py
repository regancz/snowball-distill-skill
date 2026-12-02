import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import author_lint  # noqa: E402


def valid_meta(author="demo"):
    return {
        "author": author,
        "display_name": "示例",
        "platform": "xueqiu",
        "description": "描述",
        "knowledge_version": "1.0.0",
        "corpus_cutoff": "2026-12-02",
        "distilled_at": "2026-12-02",
        "changelog": [{"date": "2026-12-02", "version": "1.0.0", "note": "初始蒸馏"}],
    }


def make_author(root: Path, author="demo", meta=None, records=None, knowledge="知识内容"):
    adir = root / "authors" / author
    (adir / "corpus").mkdir(parents=True)
    (adir / "distilled").mkdir(parents=True)
    recs = records if records is not None else [
        {"id": "user_posts-1", "created_at": "2026-12-01 10:00:00", "text": "a", "source": "post"},
        {"id": "user_posts-2", "created_at": "2026-12-02 10:00:00", "text": "b", "source": "post"},
    ]
    with (adir / "corpus" / "posts.jsonl").open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if knowledge is not None:
        (adir / "distilled" / "knowledge.md").write_text(knowledge, encoding="utf-8")
    m = meta if meta is not None else valid_meta(author)
    (adir / "meta.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return adir


class CheckAuthorTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_valid_author_returns_empty(self):
        make_author(self.root)
        self.assertEqual(author_lint.check_author("demo", repo_root=self.root), [])

    def test_meta_extra_fields_ignored(self):
        meta = valid_meta()
        meta["extra"] = {"未知": 1}
        make_author(self.root, meta=meta)
        self.assertEqual(author_lint.check_author("demo", repo_root=self.root), [])

    def test_meta_empty_changelog_flagged(self):
        meta = valid_meta()
        meta["changelog"] = []
        make_author(self.root, meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("changelog" in p for p in problems), problems)

    def test_meta_missing_field_flagged(self):
        meta = valid_meta()
        del meta["display_name"]
        make_author(self.root, meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("display_name" in p for p in problems), problems)

    def test_meta_bad_date_flagged(self):
        meta = valid_meta()
        meta["corpus_cutoff"] = "unknown"
        make_author(self.root, meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("corpus_cutoff" in p for p in problems), problems)

    def test_meta_bad_version_flagged(self):
        meta = valid_meta()
        meta["knowledge_version"] = "1.0"
        make_author(self.root, meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("knowledge_version" in p for p in problems), problems)

    def test_knowledge_missing_flagged(self):
        make_author(self.root, knowledge=None)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("knowledge" in p for p in problems), problems)

    def test_version_mismatch_flagged(self):
        meta = valid_meta()
        meta["changelog"] = [{"date": "2026-12-02", "version": "0.9.0", "note": "初始蒸馏"}]
        make_author(self.root, meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("knowledge_version" in p for p in problems), problems)

    def test_cutoff_checked_across_corpus_files(self):
        make_author(self.root)
        adir = self.root / "authors" / "demo"
        with (adir / "corpus" / "late.jsonl").open("w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "user_posts-9", "created_at": "2026-12-05 10:00:00",
                                "text": "c", "source": "post"}, ensure_ascii=False) + "\n")
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("corpus_cutoff" in p for p in problems), problems)

    def test_malformed_corpus_reported_not_crash(self):
        """坏 JSON 行/非对象行必须转成问题列表，而不是抛异常。"""
        make_author(self.root)
        adir = self.root / "authors" / "demo"
        with (adir / "corpus" / "bad.jsonl").open("w", encoding="utf-8") as f:
            f.write("{坏行\n")
            f.write("[1, 2]\n")
        problems = author_lint.check_author("demo", repo_root=self.root)  # 不应抛异常
        self.assertTrue(problems)
        self.assertTrue(any("bad.jsonl" in p for p in problems), problems)

    def test_knowledge_bad_encoding_reported_not_crash(self):
        make_author(self.root)
        k = self.root / "authors" / "demo" / "distilled" / "knowledge.md"
        k.write_bytes(b"\xff\xfe\x00bad")
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("knowledge" in p for p in problems), problems)

    def test_author_field_must_match_dirname(self):
        meta = valid_meta(author="other")
        make_author(self.root, author="demo", meta=meta)
        problems = author_lint.check_author("demo", repo_root=self.root)
        self.assertTrue(any("author" in p for p in problems), problems)


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self._old = os.environ.get("SBD_REPO_ROOT")
        os.environ["SBD_REPO_ROOT"] = str(self.root)
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        if self._old is None:
            os.environ.pop("SBD_REPO_ROOT", None)
        else:
            os.environ["SBD_REPO_ROOT"] = self._old

    def test_main_missing_author_exits_nonzero(self):
        self.assertEqual(author_lint.main(["nope"]), 1)

    def test_main_ok_json_shape(self):
        make_author(self.root)
        buf = StringIO()
        with redirect_stdout(buf):
            code = author_lint.main(["demo", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["author"], "demo")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["problems"], [])


if __name__ == "__main__":
    unittest.main()
