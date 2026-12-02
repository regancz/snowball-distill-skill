# 语料进库规范（INGEST）

语料是蒸馏的原料：作者的公开帖文 / 专栏文章，按标准 JSONL 格式存放在
`authors/<作者id>/corpus/` 目录下（可多个 `*.jsonl` 文件）。

## JSONL 行格式

每行一个 JSON 对象，字段名固定：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | 是 | 作者内唯一；导出时按来源表加前缀，如 `user_posts-387258691` |
| `created_at` | str | 是 | `YYYY-MM-DD HH:MM:SS` 或 `YYYY-MM-DD`；时间衰减检索依赖它 |
| `text` | str | 是 | 正文（纯文本或轻 HTML，检索脚本负责清洗） |
| `source` | str | 是 | 来源类型：`post`（帖文）或 `column`（专栏） |
| `url` | str | 否 | 原文链接 |

示例：

```json
{"id": "user_posts-387258691", "created_at": "2026-05-05 22:11:30", "text": "……帖文内容……", "source": "post"}
{"id": "column_articles-9", "created_at": "2025-05-05 10:00:00", "text": "专栏标题 专栏正文……", "source": "column", "url": "https://xueqiu.com/article/9"}
```

## id 前缀规则

同一作者的语料可能来自多张表 / 多次导出，裸 id 会撞车。约定 id 带来源前缀：
`<来源表>-<原id>`（如 `user_posts-123`、`column_articles-456`）。
专栏导出时把标题并入 `text`（`标题 + 空格 + 正文`），保持检索行为一致。

## 进库校验

进库前必须跑校验（字段完整性、日期格式、id 唯一性）：

```bash
python3 tools/ingest_check.py --author <作者id>     # 校验某作者全部语料
python3 tools/ingest_check.py path/to/file.jsonl    # 校验指定文件
```

通过打印 `OK`（exit 0）；有问题逐行打印并 exit 1。

## 新作者进库三步

1. **建目录**：`authors/<作者id>/corpus/`
2. **放语料**：按上述 JSONL 格式写入 `*.jsonl`
3. **跑校验**：`python3 tools/ingest_check.py --author <作者id>` 通过后提交

之后按 `docs/DISTILL.md` 做初始蒸馏。
