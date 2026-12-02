#!/usr/bin/env python3
"""通用导出：xueqiu-scraper 的 xueqiu_stock.db → 标准语料 JSONL。

复用 as167888/xueqiu-scraper 的采集管道（mitmproxy → user_posts / column_articles
两张表），按 docs/INGEST.md 的 JSONL 规范落盘。多作者共享同一份 DB 时用
--user-id 过滤归属（user_id 列）。

用法：
    python3 scripts/export_corpus.py <src.db> --out authors/<id>/corpus/posts.jsonl
    python3 scripts/export_corpus.py <src.db> --out <path.jsonl> --user-id 1247347556

注：scripts/export_yixiu_corpus.py 是 yixiu 的一次性导出脚本，本脚本为其
多作者泛化版（新增 --user-id 过滤），后续新作者统一用本脚本。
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


def export(src_db: Path, out_path: Path, user_id: str = "") -> int:
    conn = sqlite3.connect(str(src_db))
    cur = conn.cursor()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    where = " AND user_id = ?" if user_id else ""
    params = (user_id,) if user_id else ()
    count = 0
    with out_path.open("w", encoding="utf-8") as out:
        cur.execute(
            "SELECT id, created_at, text FROM user_posts "
            "WHERE text IS NOT NULL AND text != ''" + where,
            params,
        )
        for row_id, created_at, text in cur.fetchall():
            rec = convert_row(row_id, created_at, text, "post")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            count += 1
        cur.execute(
            "SELECT id, created_at, title, text FROM column_articles "
            "WHERE text IS NOT NULL AND text != ''" + where,
            params,
        )
        for row_id, created_at, title, text in cur.fetchall():
            rec = convert_row(row_id, created_at, text, "column", title=title or "")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            count += 1
    conn.close()
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src_db", help="xueqiu-scraper 产出的 xueqiu_stock.db 路径")
    parser.add_argument("--out", required=True, help="输出 JSONL 路径")
    parser.add_argument("--user-id", default="", help="只导出该归属用户（user_id 列）的记录")
    args = parser.parse_args()
    src = Path(args.src_db)
    if not src.is_file():
        print(f"错误: 源库不存在: {src}", file=sys.stderr)
        return 2
    n = export(src, Path(args.out), user_id=args.user_id)
    print(f"导出 {n} 条 -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
