"""共享语料工具：仓库定位、日期解析、HTML 清洗、语料与元数据加载。"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class CorpusError(Exception):
    """语料缺失或不可读。"""


class MetaError(Exception):
    """meta.json 缺失或损坏。"""


def find_repo_root() -> Path:
    """仓库根：env SBD_REPO_ROOT 优先，否则按脚本位置推导。"""
    env = os.environ.get("SBD_REPO_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1]


def parse_date(s: str):
    """解析日期字符串（取前 10 位 %Y-%m-%d），失败返回 None。"""
    if not s:
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d")
    except (ValueError, TypeError):
        return None


def clean_html(text: str) -> str:
    """去 HTML 标签与 {..} 占位，空白归一。"""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def corpus_dir(author: str) -> Path:
    return find_repo_root() / "authors" / author / "corpus"


def load_corpus(author: str) -> list:
    """合并 authors/<author>/corpus/*.jsonl（按文件名排序），返回记录列表。"""
    d = corpus_dir(author)
    if not d.is_dir():
        raise CorpusError(f"作者语料目录不存在: {d}")
    posts = []
    for f in sorted(d.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                posts.append(json.loads(line))
    if not posts:
        raise CorpusError(f"作者语料为空: {d}")
    return posts


def load_meta(author: str) -> dict:
    """读取 authors/<author>/meta.json，缺失或坏 JSON 抛 MetaError。"""
    p = find_repo_root() / "authors" / author / "meta.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise MetaError(f"meta.json 不存在: {p}") from e
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise MetaError(f"meta.json 损坏: {p}") from e
    if not isinstance(data, dict):
        raise MetaError(f"meta.json 格式错误（应为 JSON 对象）: {p}")
    return data
