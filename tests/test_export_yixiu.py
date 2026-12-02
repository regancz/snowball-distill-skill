import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import export_yixiu_corpus  # noqa: E402


class ConvertRowTests(unittest.TestCase):
    def test_convert_row_namespaces_ids(self):
        post = export_yixiu_corpus.convert_row(123, "2026-05-05 22:11:30", "正文", "post")
        self.assertEqual(post["id"], "user_posts-123")
        col = export_yixiu_corpus.convert_row(
            456, "2025-05-05 10:00:00", "正文", "column", title="标题"
        )
        self.assertEqual(col["id"], "column_articles-456")

    def test_convert_row_folds_column_title(self):
        col = export_yixiu_corpus.convert_row(
            456, "2025-05-05 10:00:00", "正文", "column", title="标题"
        )
        self.assertEqual(col["text"], "标题 正文")
        post = export_yixiu_corpus.convert_row(123, "2026-05-05 22:11:30", "正文", "post")
        self.assertEqual(post["text"], "正文")


if __name__ == "__main__":
    unittest.main()
