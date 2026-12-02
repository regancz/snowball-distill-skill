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


if __name__ == "__main__":
    unittest.main()
