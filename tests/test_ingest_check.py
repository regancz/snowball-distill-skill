import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import ingest_check  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "sample_corpus"


class IngestCheckTests(unittest.TestCase):
    def test_check_file_reports_each_problem(self):
        problems = ingest_check.check_file(FIXTURES / "bad.jsonl")
        self.assertEqual(len(problems), 3)
        joined = "\n".join(problems)
        self.assertIn("缺少字段 created_at", joined)
        self.assertIn("日期格式", joined)
        self.assertIn("重复 id", joined)

    def test_check_file_good_passes(self):
        self.assertEqual(ingest_check.check_file(FIXTURES / "good.jsonl"), [])

    def test_check_file_non_object_line_reported(self):
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
            f.write("[1, 2]\n")
            path = Path(f.name)
        try:
            problems = ingest_check.check_file(path)
            self.assertTrue(any("JSON 对象" in p for p in problems), problems)
        finally:
            path.unlink()

    def test_check_author_reports_cross_file_duplicate_ids(self):
        import shutil
        import tempfile
        from pathlib import Path as P

        old = os.environ.get("SBD_REPO_ROOT")
        tmp = P(tempfile.mkdtemp())
        try:
            cdir = tmp / "authors" / "dup" / "corpus"
            cdir.mkdir(parents=True)
            shutil.copy(FIXTURES / "good.jsonl", cdir / "a.jsonl")
            (cdir / "b.jsonl").write_text(
                '{"id": "user_posts-1", "created_at": "2026-01-01", "text": "x", "source": "post"}\n',
                encoding="utf-8",
            )
            os.environ["SBD_REPO_ROOT"] = str(tmp)
            problems = ingest_check.check_author("dup")
            self.assertTrue(any("重复 id" in p for p in problems), problems)
        finally:
            if old is None:
                os.environ.pop("SBD_REPO_ROOT", None)
            else:
                os.environ["SBD_REPO_ROOT"] = old
            shutil.rmtree(tmp)

    def test_check_author_empty_dir_reports(self):
        import shutil
        import tempfile
        from pathlib import Path as P

        old = os.environ.get("SBD_REPO_ROOT")
        tmp = P(tempfile.mkdtemp())
        try:
            (tmp / "authors" / "empty_a" / "corpus").mkdir(parents=True)
            os.environ["SBD_REPO_ROOT"] = str(tmp)
            problems = ingest_check.check_author("empty_a")
            self.assertEqual(len(problems), 1)
            self.assertIn("语料为空", problems[0])
        finally:
            if old is None:
                os.environ.pop("SBD_REPO_ROOT", None)
            else:
                os.environ["SBD_REPO_ROOT"] = old
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
