#!/usr/bin/env python3
"""多作者知识库关键词检索（bigram 中文切分 + 时间衰减）。

用法：
    python3 tools/search.py "<查询关键词>" [返回数量] [--author id] [--silent|--json] [--stats]
"""

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STOP_WORDS = set(
    "的了吗呢吧啊是和在有不这也人被为对会可以及或但而因所以如果虽然然而从到上去下来着之说看让把向与及及其不都就也还只"
)

HALF_LIFE_DAYS = 365


def query_terms(query: str) -> list:
    """空格分词去停用词 + 中文子串 bigram 展开。"""
    terms = [t for t in query.strip().split() if t and t not in STOP_WORDS]
    chinese_query = "".join(re.findall(r"[一-鿿]+", query))
    for i in range(max(0, len(chinese_query) - 1)):
        bigram = chinese_query[i : i + 2]
        if bigram not in terms:
            terms.append(bigram)
    return terms


def recency_boost(created_at: str, reference: datetime, half_life_days: int = HALF_LIFE_DAYS) -> float:
    """时间衰减加分：越新加分越多；参考点由调用方传入（取语料最新日期）。"""
    dt = corpus.parse_date(created_at)
    if dt is None:
        return 0.0
    days_ago = (reference - dt).days
    if days_ago < 0:
        days_ago = 0
    return 2.0 * (0.5 ** (days_ago / half_life_days))


def score_post(post: dict, terms: list, phrase: str, reference: datetime):
    """评分：词频 + 短语加分 + 长度归一 + 时间衰减；无命中返回 None。"""
    text_clean = corpus.clean_html(post.get("text", ""))
    if not text_clean:
        return None
    text_lower = text_clean.lower()
    score = 0.0
    matched = False
    for term in terms:
        term_lower = term.lower()
        count = text_lower.count(term_lower)
        if count > 0:
            matched = True
            score += 1.0 + math.log(1 + count)
    if not matched:
        return None
    if phrase.strip().lower() in text_lower:
        score += 5.0
    score = score / (1 + math.log(1 + len(text_clean) / 500))
    score += recency_boost(post.get("created_at", ""), reference)
    return score


def extract_snippet(text: str, terms: list, window: int = 200):
    """围绕最佳命中位置取 ±window 字符片段；返回 (snippet, found)。"""
    text_clean = corpus.clean_html(text)
    best_pos = -1
    best_score = 0
    query_lower = [t.lower() for t in terms]
    for term in query_lower:
        pos = text_clean.lower().find(term)
        if pos == -1:
            continue
        score = sum(
            1
            for t in query_lower
            if t in text_clean[max(0, pos - window) : pos + window].lower()
        )
        if score > best_score:
            best_score = score
            best_pos = pos
    if best_pos == -1:
        return text_clean[: window * 2], False
    start = max(0, best_pos - window)
    end = min(len(text_clean), best_pos + window)
    snippet = text_clean[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text_clean):
        snippet += "..."
    return snippet, True


def search(author: str, query: str, top_n: int = 8) -> list:
    """按相关度检索某作者语料，返回 [{id, created_at, source, score, snippet}]。"""
    posts = corpus.load_corpus(author)
    terms = query_terms(query)
    if not posts or not terms:
        return []
    reference = max(
        corpus.parse_date(p.get("created_at", "")) or datetime.min for p in posts
    )
    scored = []
    for post in posts:
        score = score_post(post, terms, query, reference)
        if score is None:
            continue
        snippet, _ = extract_snippet(post.get("text", ""), terms)
        scored.append((score, post, snippet))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "id": post.get("id"),
            "created_at": post.get("created_at", ""),
            "source": post.get("source", ""),
            "score": round(score, 2),
            "snippet": snippet,
        }
        for score, post, snippet in scored[:top_n]
    ]


def get_stats(author: str) -> dict:
    """语料统计 + 蒸馏元信息（meta 缺失时后三项为 "unknown"）。"""
    posts = corpus.load_corpus(author)
    dates = sorted(p.get("created_at", "") for p in posts if p.get("created_at"))
    out = {
        "author": author,
        "total": len(posts),
        "date_range": [dates[0], dates[-1]] if dates else [],
        "corpus_cutoff": "unknown",
        "distilled_at": "unknown",
        "knowledge_version": "unknown",
    }
    try:
        meta = corpus.load_meta(author)
        out["corpus_cutoff"] = meta.get("corpus_cutoff", "unknown")
        out["distilled_at"] = meta.get("distilled_at", "unknown")
        out["knowledge_version"] = meta.get("knowledge_version", "unknown")
    except corpus.MetaError:
        pass
    return out


def format_output(results: list) -> str:
    if not results:
        return "未找到相关内容。"
    lines = []
    for i, r in enumerate(results, 1):
        source_label = "专栏" if r.get("source") == "column" else "帖文"
        lines.append(f"--- 结果 {i} (相关度: {r['score']}, 来源: {source_label}) ---")
        lines.append(f"日期: {r['created_at']}")
        lines.append(f"内容片段: {r['snippet']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list) -> int:
    args = argv[1:]
    if not args:
        print(__doc__)
        return 2
    if "--stats" in args:
        author = "yixiu"
        if "--author" in args:
            author = args[args.index("--author") + 1]
        try:
            print(json.dumps(get_stats(author), ensure_ascii=False, indent=2))
            return 0
        except corpus.CorpusError as e:
            print(f"错误: {e}", file=sys.stderr)
            return 2
    author = "yixiu"
    if "--author" in args:
        idx = args.index("--author")
        author = args[idx + 1]
        args = args[:idx] + args[idx + 2 :]
    query = args[0]
    top_n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 8
    silent = "--silent" in args or "-s" in args
    try:
        results = search(author, query, top_n)
    except corpus.CorpusError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2
    if "--json" in args or silent:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print(f"查询: {query} (作者: {author})")
        print(f"找到 {len(results)} 条相关结果\n")
        print(format_output(results))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
