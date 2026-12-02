#!/usr/bin/env python3
"""列出某作者"自上次蒸馏截止日期以来"的新语料（增量再蒸馏的输入）。

用法：
    python3 tools/since.py --author <id> [--limit N] [--json]
默认打印摘要（条数 + 时间范围）；--json 输出完整条目。
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def posts_since(author: str, cutoff: str) -> list:
    """created_at 严格晚于 cutoff 日期的条目，按时间升序。"""
    cutoff_dt = corpus.parse_date(cutoff)
    if cutoff_dt is None:
        raise corpus.MetaError(f"cutoff 日期格式错误: {cutoff}")
    out = []
    for p in corpus.load_corpus(author):
        dt = corpus.parse_date(p.get("created_at", ""))
        if dt is not None and dt > cutoff_dt:
            out.append(p)
    out.sort(key=lambda p: p.get("created_at", ""))
    return out


def cutoff_from_meta(author: str) -> str:
    """从 meta.json 读 corpus_cutoff，缺失抛 MetaError。"""
    meta = corpus.load_meta(author)
    cutoff = meta.get("corpus_cutoff")
    if not cutoff:
        raise corpus.MetaError(f"meta.json 缺少 corpus_cutoff: {author}")
    return cutoff


def main(argv: list) -> int:
    args = argv[1:]
    author = None
    limit = None
    as_json = "--json" in args
    if "--author" in args:
        idx = args.index("--author")
        if idx + 1 >= len(args):
            print("错误: --author 需要参数", file=sys.stderr)
            return 2
        author = args[idx + 1]
    if "--limit" in args:
        idx = args.index("--limit")
        if idx + 1 >= len(args) or not args[idx + 1].isdigit():
            print("错误: --limit 需要数字参数", file=sys.stderr)
            return 2
        limit = int(args[idx + 1])
    if not author:
        print(__doc__)
        return 2
    try:
        cutoff = cutoff_from_meta(author)
        posts = posts_since(author, cutoff)
    except corpus.CorpusError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2
    except corpus.MetaError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2
    if as_json:
        out = posts[:limit] if limit is not None else posts
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        dates = sorted(p.get("created_at", "") for p in posts)
        print(f"作者: {author} (cutoff: {cutoff})")
        print(f"新语料: {len(posts)} 条")
        if dates:
            print(f"时间范围: {dates[0]} -> {dates[-1]}")
        if limit is not None:
            print(f"（--limit {limit}：仅 JSON 模式截断条目）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
