#!/usr/bin/env python3
"""一次性导出：参考仓库 xueqiu_stock.db → 标准语料 JSONL（yixiu）。

用法：
    python3 scripts/export_yixiu_corpus.py <src.db> --out <path.jsonl>
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PREFIX = {"post": "user_posts-", "column": "column_articles-"}


def convert_row(row_id, created_at, text, source, title=""):
    """一行 DB 记录 → 标准语料记录；id 按来源表加前缀，专栏标题并入正文。"""
    if source not in PREFIX:
        raise ValueError(f"未知 source: {source}")
    return {
        "id": f"{PREFIX[source]}{row_id}",
        "created_at": created_at or "",
        "text": f"{title} {text}" if source == "column" else text,
        "source": source,
    }


def export(src_db: Path, out_path: Path) -> int:
    conn = sqlite3.connect(str(src_db))
    cur = conn.cursor()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out_path.open("w", encoding="utf-8") as out:
        cur.execute(
            "SELECT id, created_at, text FROM user_posts "
            "WHERE text IS NOT NULL AND text != ''"
        )
        for row_id, created_at, text in cur.fetchall():
            rec = convert_row(row_id, created_at, text, "post")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            count += 1
        cur.execute(
            "SELECT id, created_at, title, text FROM column_articles "
            "WHERE text IS NOT NULL AND text != ''"
        )
        for row_id, created_at, title, text in cur.fetchall():
            rec = convert_row(row_id, created_at, text, "column", title=title or "")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            count += 1
    conn.close()
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src_db", help="参考仓库 xueqiu_stock.db 路径")
    parser.add_argument("--out", required=True, help="输出 JSONL 路径")
    args = parser.parse_args()
    src = Path(args.src_db)
    if not src.is_file():
        print(f"错误: 源库不存在: {src}", file=sys.stderr)
        return 2
    n = export(src, Path(args.out))
    print(f"导出 {n} 条 -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
