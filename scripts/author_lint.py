#!/usr/bin/env python3
"""新增作者验收：语料 / meta.json / knowledge.md 一致性一键检查。

用法：
    python3 scripts/author_lint.py <author>          # 人读输出，全过打印 OK
    python3 scripts/author_lint.py <author> --json   # {"author","ok","problems"}

通过 exit 0，否则逐行打印问题并 exit 1。可挂 CI。
"""

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import corpus  # noqa: E402
import ingest_check  # noqa: E402

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRED_META_FIELDS = (
    "author",
    "display_name",
    "platform",
    "description",
    "knowledge_version",
    "corpus_cutoff",
    "distilled_at",
    "changelog",
)


@contextlib.contextmanager
def _repo_root_env(repo_root):
    """把 repo_root 经 SBD_REPO_ROOT 下传（corpus/ingest_check 均经 find_repo_root 解析）。"""
    if repo_root is None:
        yield
        return
    old = os.environ.get("SBD_REPO_ROOT")
    os.environ["SBD_REPO_ROOT"] = str(repo_root)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("SBD_REPO_ROOT", None)
        else:
            os.environ["SBD_REPO_ROOT"] = old


def _check_meta_fields(meta: dict, author: str) -> list:
    problems = []
    for field in REQUIRED_META_FIELDS:
        if field not in meta:
            problems.append(f"meta.json 缺少字段: {field}")
    if "author" in meta:
        if not isinstance(meta["author"], str):
            problems.append("meta.json 字段类型错误: author 应为字符串")
        elif meta["author"] != author:
            problems.append(f"meta.json author 与目录名不一致: {meta['author']} != {author}")
    for field in ("display_name", "platform", "description"):
        if field in meta and (not isinstance(meta[field], str) or not meta[field].strip()):
            problems.append(f"meta.json 字段应为非空字符串: {field}")
    if "knowledge_version" in meta:
        v = meta["knowledge_version"]
        if not isinstance(v, str) or not VERSION_RE.match(v):
            problems.append(f"meta.json knowledge_version 格式应为 X.Y.Z: {v!r}")
    for field in ("corpus_cutoff", "distilled_at"):
        if field in meta and corpus.parse_date(meta[field]) is None:
            problems.append(f"meta.json {field} 日期格式错误: {meta[field]!r}")
    if "changelog" in meta:
        log = meta["changelog"]
        if not isinstance(log, list) or not log:
            problems.append("meta.json changelog 应为非空列表")
        else:
            for i, entry in enumerate(log):
                where = f"changelog[{i}]"
                if not isinstance(entry, dict):
                    problems.append(f"meta.json {where} 应为对象")
                    continue
                for key in ("date", "version", "note"):
                    if not isinstance(entry.get(key), str):
                        problems.append(f"meta.json {where}.{key} 应为字符串")
                if isinstance(entry.get("date"), str) and corpus.parse_date(entry["date"]) is None:
                    problems.append(f"meta.json {where}.date 日期格式错误: {entry['date']!r}")
                if isinstance(entry.get("version"), str) and not VERSION_RE.match(entry["version"]):
                    problems.append(f"meta.json {where}.version 格式应为 X.Y.Z: {entry['version']!r}")
                if isinstance(entry.get("note"), str) and not entry["note"].strip():
                    problems.append(f"meta.json {where}.note 不应为空")
    return problems


def check_author(author: str, repo_root: Path | None = None) -> list:
    """返回问题列表（空 = 通过）。检查顺序：语料 → meta → knowledge → 版本 → cutoff。"""
    problems = []
    with _repo_root_env(repo_root):
        # 1. 语料（字段完整性/日期/id 唯一性/非空）
        problems.extend(ingest_check.check_author(author))

        # 2. meta 可读
        try:
            meta = corpus.load_meta(author)
        except corpus.MetaError as exc:
            problems.append(str(exc))
            meta = None
        if meta is not None and not isinstance(meta, dict):
            problems.append("meta.json 格式错误（应为 JSON 对象）")
            meta = None

        # 3. 必填字段与类型
        if meta is not None:
            problems.extend(_check_meta_fields(meta, author))

        # 4. knowledge.md 存在且非空（坏编码转问题，不抛异常）
        knowledge = corpus.find_repo_root() / "authors" / author / "distilled" / "knowledge.md"
        try:
            text = knowledge.read_text(encoding="utf-8") if knowledge.is_file() else ""
            if not text.strip():
                problems.append(f"distilled/knowledge.md 不存在或为空: {knowledge}")
        except (UnicodeDecodeError, OSError):
            problems.append(f"distilled/knowledge.md 无法按 UTF-8 读取: {knowledge}")

        # 5. changelog 末项 version == knowledge_version
        if meta is not None and isinstance(meta.get("changelog"), list) and meta["changelog"]:
            last = meta["changelog"][-1]
            if isinstance(last, dict) and isinstance(last.get("version"), str) \
                    and isinstance(meta.get("knowledge_version"), str) \
                    and last["version"] != meta["knowledge_version"]:
                problems.append(
                    "meta.json knowledge_version 与 changelog 末项不一致: "
                    f"{meta['knowledge_version']} != {last['version']}"
                )

        # 6. corpus_cutoff ≥ 语料最大 created_at 日期（坏语料已由检查 1 报告，此处不抛异常）
        if meta is not None:
            cutoff = corpus.parse_date(meta.get("corpus_cutoff")) if isinstance(meta.get("corpus_cutoff"), str) else None
            if cutoff is not None:
                try:
                    records = corpus.load_corpus(author)
                except (corpus.CorpusError, json.JSONDecodeError, UnicodeDecodeError, OSError):
                    records = []
                dates = [
                    corpus.parse_date(r.get("created_at", ""))
                    for r in records
                    if isinstance(r, dict) and r.get("created_at")
                ]
                dates = [d for d in dates if d is not None]
                if dates and cutoff.date() < max(dates).date():
                    problems.append(
                        f"meta.json corpus_cutoff 早于语料最大日期: "
                        f"{cutoff.date()} < {max(dates).date()}"
                    )
    return problems


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("author", help="authors/ 下的作者 id")
    parser.add_argument("--json", action="store_true", help="输出 JSON（供 CI）")
    args = parser.parse_args(argv)

    problems = check_author(args.author)
    if args.json:
        print(json.dumps(
            {"author": args.author, "ok": not problems, "problems": problems},
            ensure_ascii=False,
        ))
    elif problems:
        for p in problems:
            print(p)
    else:
        print("OK")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
