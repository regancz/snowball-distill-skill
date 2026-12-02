#!/usr/bin/env python3
"""语料进库校验：字段完整性、日期格式、id 唯一性。

用法：
    python3 tools/ingest_check.py --author <id>        # 校验某作者全部语料
    python3 tools/ingest_check.py <file.jsonl> [...]   # 校验指定文件
有问题打印并 exit 1；全部通过打印 OK 并 exit 0。
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus  # noqa: E402

REQUIRED_FIELDS = ("id", "created_at", "text", "source")


def check_file(path: Path, seen_ids=None) -> list:
    """校验单个 JSONL 文件，返回问题描述列表（空 = 通过）。

    seen_ids 传入共享集合可做跨文件的 id 唯一性检查；缺省时单文件自查。
    """
    problems = []
    if seen_ids is None:
        seen_ids = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"line {lineno}: JSON 解析失败: {e}")
            continue
        if not isinstance(record, dict):
            problems.append(f"line {lineno}: 记录应为 JSON 对象")
            continue
        missing = [f for f in REQUIRED_FIELDS if not record.get(f)]
        if missing:
            problems.append(f"line {lineno}: 缺少字段 {', '.join(missing)}")
        created = record.get("created_at")
        if created and corpus.parse_date(created) is None:
            problems.append(f"line {lineno}: created_at 日期格式错误: {created}")
        rid = record.get("id")
        if rid:
            if rid in seen_ids:
                problems.append(f"line {lineno}: 重复 id: {rid}")
            seen_ids.add(rid)
    return problems


def _count_records(path: Path) -> int:
    return sum(
        1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    )


def check_author(author: str) -> list:
    """校验某作者 corpus/ 下全部 *.jsonl（含跨文件 id 唯一性）。"""
    d = corpus.corpus_dir(author)
    if not d.is_dir():
        return [f"作者语料目录不存在: {d}"]
    files = sorted(d.glob("*.jsonl"))
    if not files:
        return [f"作者语料为空: {d}"]
    problems = []
    seen_ids = set()
    total = 0
    for f in files:
        problems.extend(f"{f.name}: {p}" for p in check_file(f, seen_ids))
        total += _count_records(f)
    if total == 0:
        problems.append(f"作者语料为空: {d}")
    return problems


def main(argv: list) -> int:
    args = argv[1:]
    if not args:
        print(__doc__)
        return 2
    if "--author" in args:
        idx = args.index("--author")
        if idx + 1 >= len(args):
            print("错误: --author 需要参数", file=sys.stderr)
            return 2
        problems = check_author(args[idx + 1])
    else:
        problems = []
        for a in args:
            if not a.startswith("-"):
                problems.extend(f"{a}: {p}" for p in check_file(Path(a)))
    if problems:
        for p in problems:
            print(p)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
