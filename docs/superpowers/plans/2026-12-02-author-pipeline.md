# 新增作者流水线（author pipeline）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把「新增作者」固化为可重复流水线：`docs/AUTHOR.md` runbook + `scripts/author_lint.py` 验收门 + 新脚本单测。

**Architecture:** lint 复用 `tools/`（corpus/ingest_check）做底层校验，自身只做 author 目录级一致性（meta 字段/版本/cutoff/knowledge 存在性）；runbook 链接 INGEST/DISTILL 为子流程；单测沿用 tests/ 的 stdlib unittest + `sys.path` 导入模式。

**Tech Stack:** Python 3 stdlib（json/sqlite3/unittest/argparse），无第三方依赖。

**Spec:** `docs/superpowers/specs/2026-12-02-author-pipeline-design.md`

## Global Constraints

- 测试只用 stdlib `unittest`（`python3 -m unittest discover -s tests`），不引入 pytest。
- 不修改 `tools/`（corpus/search/since/ingest_check）与 `scripts/export_yixiu_corpus.py` 的既有行为。
- `author_lint.py` 默认人读输出；`--json` 输出 `{"author": str, "ok": bool, "problems": [str]}`。
- 报错文案用中文；脚本顶部与 tools/ 一致做 UTF-8 stdout reconfigure。
- meta 必填字段固定：`author, display_name, platform, description, knowledge_version, corpus_cutoff, distilled_at, changelog`；changelog 条目 = `{"date","version","note"}`。
- 版本号格式 `^\d+\.\d+\.\d+$`；日期格式复用 `corpus.parse_date`（`YYYY-MM-DD` 或 `YYYY-MM-DD HH:MM:SS`）。

## Review Focus

1. **meta.json 含未知额外字段** —— 期望不报错（向前兼容）。→ Task 1 测试 `test_meta_extra_fields_ignored`。
2. **changelog 为空列表** —— 期望报错（首条须有 note）。→ Task 1 测试 `test_meta_empty_changelog_flagged`。
3. **作者有多个 `*.jsonl` 语料文件** —— cutoff 比对取全部文件最大 `created_at`，ingest 问题逐文件传播。→ Task 1 测试 `test_cutoff_checked_across_corpus_files`。
4. **`corpus_cutoff` 是非法日期**（如 `"unknown"`）—— 期望明确报问题而非抛异常。→ Task 1 测试 `test_meta_bad_date_flagged`。
5. **对不存在的 author 跑 lint/CLI** —— 期望 exit 1 + 明确报错，不是 traceback。→ Task 1 测试 `test_main_missing_author_exits_nonzero`。

---

### Task 1: `scripts/author_lint.py` 检查核心 + CLI

**Files:**
- Create: `scripts/author_lint.py`
- Test: `tests/test_author_lint.py`

**Interfaces:**
- Consumes: `tools/corpus.py` 的 `find_repo_root() -> Path`、`load_meta(author: str) -> dict`（缺失/坏 JSON 抛 `MetaError`）、`load_corpus(author: str) -> list[dict]`、`parse_date(s: str) -> datetime | None`；`tools/ingest_check.py` 的 `check_author(author: str) -> list[str]`。
- Produces: `scripts/author_lint.py` 中
  - `REQUIRED_META_FIELDS: tuple[str, ...]`（见 Global Constraints 顺序）
  - `check_author(author: str, repo_root: Path | None = None) -> list[str]`（问题列表，空 = 通过；`repo_root` 缺省走 `corpus.find_repo_root()`）
  - `main(argv: list[str] | None = None) -> int`（CLI 入口；用 `main([...])` 便于单测）
  - CLI：`python3 scripts/author_lint.py <author> [--json]`；`--json` 打印 `{"author", "ok", "problems"}`，人读模式逐行打印问题、全过打印 `OK`；通过 exit 0，否则 exit 1。

**检查项（顺序即报告顺序）：**
1. 语料：`ingest_check.check_author(author)` 的问题逐条纳入；
2. meta 可读（`corpus.load_meta`，`MetaError` → 一条问题）；
3. 必填字段存在且类型正确：`author`（str 且等于目录名）、`display_name/platform/description`（非空 str）、`knowledge_version`（匹配版本正则）、`corpus_cutoff/distilled_at`（`corpus.parse_date` 非 None）、`changelog`（非空 list，每项为 dict 且 `date/version/note` 为 str、date 合法、version 匹配版本正则、note 非空）；
4. `distilled/knowledge.md` 存在且内容非空（去空白后）；
5. changelog 最后一项 `version` == `knowledge_version`；
6. `corpus_cutoff` 日期 ≥ `max(created_at)` 的日期部分（`created_at` 空串的记录跳过）。

- [ ] **Step 1: 写失败测试**（`tests/test_author_lint.py`，fixture 用 `tempfile.TemporaryDirectory` 搭 `authors/<id>/{corpus,distilled,meta.json}`，并 monkeypatch `corpus.find_repo_root` 或给 `check_author` 传 `repo_root`）：

```python
def test_valid_author_returns_empty(self): ...            # 合格 fixture → []
def test_meta_extra_fields_ignored(self): ...             # 加未知字段 → 仍 []
def test_meta_empty_changelog_flagged(self): ...          # changelog=[] → 报问题
def test_meta_missing_field_flagged(self): ...            # 删 display_name → 报问题含字段名
def test_meta_bad_date_flagged(self): ...                 # corpus_cutoff="unknown" → 报问题
def test_meta_bad_version_flagged(self): ...              # knowledge_version="1.0" → 报问题
def test_knowledge_missing_flagged(self): ...             # 无 knowledge.md → 报问题
def test_version_mismatch_flagged(self): ...              # changelog 末项 version != knowledge_version → 报问题
def test_cutoff_checked_across_corpus_files(self): ...    # 两份 jsonl，cutoff 早于其中最大日期 → 报问题
def test_author_field_must_match_dirname(self): ...       # meta.author != 目录名 → 报问题
def test_main_missing_author_exits_nonzero(self): ...     # main(["nope"]) == 1，不是异常
def test_main_ok_json_shape(self): ...                    # main([author, "--json"]) == 0，stdout 可 json 解析
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python3 -m unittest tests.test_author_lint -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'author_lint'`）

- [ ] **Step 3: 实现 `scripts/author_lint.py`**

按 Interfaces 的签名与检查项实现；`check_author` 内部串接六个检查；`main` 用 argparse（`author` 位置参数 + `--json` 开关），捕获「author 目录不存在」并转为问题列表。语言/风格对齐 `tools/ingest_check.py`（中文 docstring、`sys.stdout.reconfigure`）。

- [ ] **Step 4: 跑测试确认通过**

Run: `python3 -m unittest tests.test_author_lint -v`
Expected: PASS（12 个测试）

- [ ] **Step 5: 对真实作者冒烟**

Run: `python3 scripts/author_lint.py yixiu && python3 scripts/author_lint.py slowisquick && python3 scripts/author_lint.py slowisquick --json`
Expected: 两次 `OK`（exit 0），`--json` 输出 `"ok": true`（两个既有作者必须全绿——验收规则已对照过语料最大日期 ≤ cutoff）。

- [ ] **Step 6: Commit**

```bash
git add scripts/author_lint.py tests/test_author_lint.py
git commit -m "feat: author_lint 新增作者验收脚本（含单测）"
```

---

### Task 2: `export_corpus` 单测（--user-id 过滤）

**Files:**
- Test: `tests/test_export_corpus.py`

**Interfaces:**
- Consumes: `scripts/export_corpus.py` 的 `export(src_db: Path, out_path: Path, user_id: str = "") -> int` 与 `convert_row(...)`（导入方式照抄 `tests/test_export_yixiu.py`：`sys.path.insert(0, REPO_ROOT / "scripts")`）。
- Produces: 无（纯测试任务）。

- [ ] **Step 1: 写失败测试**（fixture 用 `tempfile` 建 sqlite：`user_posts(id,user_id,created_at,text)`、`column_articles(id,user_id,title,created_at,text)`，两个 user_id 各若干行，含空 text 行应被排除）：

```python
def test_export_without_filter_includes_all_users(self): ...   # 两用户都出现在输出
def test_export_with_user_id_filters(self): ...                # 只剩目标用户；id 带 user_posts-/column_articles- 前缀
def test_export_skips_empty_text(self): ...                    # text 为空的行不落盘
def test_export_counts_returned(self): ...                     # 返回条数 == 输出行数
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python3 -m unittest tests.test_export_corpus -v`
Expected: FAIL（文件不存在）

- [ ] **Step 3: 实现测试**

- [ ] **Step 4: 跑测试确认通过**

Run: `python3 -m unittest tests.test_export_corpus -v`
Expected: PASS（4 个测试）

- [ ] **Step 5: Commit**

```bash
git add tests/test_export_corpus.py
git commit -m "test: export_corpus --user-id 过滤与导出行为单测"
```

---

### Task 3: `scrape_xueqiu_corpus` 纯函数单测

**Files:**
- Test: `tests/test_scrape_units.py`

**Interfaces:**
- Consumes: `scripts/scrape_xueqiu_corpus.py` 的 `parse_status(raw: dict) -> dict`、`load_existing(path: Path) -> dict`、`write_corpus(path: Path, records: dict) -> None`、`is_challenge(body: str) -> bool`、`load_state(path: Path) -> dict`、`save_state(path: Path, next_page: int, max_page: int) -> None`。
- Produces: 无（纯测试任务）。注：该模块导入 playwright 是惰性的（在 `main` 内），导入模块本身不得依赖 playwright。

- [ ] **Step 1: 写失败测试**：

```python
def test_parse_status_converts_ms_timestamp(self): ...    # created_at=ms → "YYYY-MM-DD HH:MM:SS"
def test_parse_status_falls_back_to_description(self): ...# 无 text 用 description；id 前缀 user_posts-
def test_load_existing_skips_malformed_lines(self): ...   # 坏行跳过，好行保留
def test_write_corpus_sorts_by_created_at(self): ...      # 缺日期记录排最后
def test_is_challenge_detects_html(self): ...             # "<script>..."→True；"{}"→False；""→False
def test_state_roundtrip(self): ...                       # save_state→load_state 数值一致
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python3 -m unittest tests.test_scrape_units -v`
Expected: FAIL（文件不存在）

- [ ] **Step 3: 实现测试**（若发现 `scrape_xueqiu_corpus.py` 顶层 import playwright 导致导入失败，则把该 import 移进 `main()`——这是本任务允许的唯一生产代码改动）

- [ ] **Step 4: 跑测试确认通过**

Run: `python3 -m unittest tests.test_scrape_units -v`
Expected: PASS（6 个测试）

- [ ] **Step 5: Commit**

```bash
git add tests/test_scrape_units.py scripts/scrape_xueqiu_corpus.py
git commit -m "test: scrape_xueqiu_corpus 纯函数单测"
```

---

### Task 4: `docs/AUTHOR.md` runbook + README 指针

**Files:**
- Create: `docs/AUTHOR.md`
- Modify: `README.md`（文档区加一行指向 AUTHOR.md）

**Interfaces:**
- Consumes: Task 1 的 `author_lint.py` CLI；既有 `scripts/scrape_xueqiu_corpus.py`、`scripts/export_corpus.py`、`tools/ingest_check.py`、`docs/INGEST.md`、`docs/DISTILL.md`。
- Produces: 流水线文档入口。

**`docs/AUTHOR.md` 结构（标题固定为「新增作者流水线」）：**
1. 总览图：调研 → 采集 → 导出 → 校验 → 蒸馏登记，每步一行命令 + 一行验收标准；
2. 步骤 1 调研：雪球搜索 API 拿 profile（id/域名/简介/发文量），定 author id（ASCII，如雪球域名）与 display_name；
3. 步骤 2 采集：`python3 scripts/scrape_xueqiu_corpus.py --user-id <uid> --author <id>`；验收=行数接近接口 total、时间跨度完整；坑：勿用 Playwright/Selenium（自动化标记被 WAF 拉黑）、fetch 必须相对路径、翻页是 `page`/`maxPage`、限流 110017 要 90s 冷却、状态文件断点续跑；
4. 步骤 3 导出（多来源 DB 时）：`python3 scripts/export_corpus.py <src.db> --out authors/<id>/corpus/posts.jsonl --user-id <uid>`；
5. 步骤 4 校验：`python3 tools/ingest_check.py --author <id>` → `OK`（JSONL 字段规范见 `docs/INGEST.md`）；
6. 步骤 5 蒸馏登记：按 `docs/DISTILL.md` 初始蒸馏产出 `distilled/knowledge.md` + `meta.json`（引用其提示词模板与守则，不复制）；
7. 终检：`python3 scripts/author_lint.py <id>` 全绿后提交（命令示例：`distill: <id> 初始蒸馏`）。

- [ ] **Step 1: 写 `docs/AUTHOR.md`**（按上面结构，命令与真实 CLI 参数逐字一致）
- [ ] **Step 2: README.md 文档区加一行**：`新增作者按 docs/AUTHOR.md 流水线执行（含验收脚本）。`
- [ ] **Step 3: 对照验证**：逐条核对文档中命令的参数与 `--help`/源码一致；跑 `python3 scripts/author_lint.py slowisquick` 确认终检命令真实可用
- [ ] **Step 4: Commit**

```bash
git add docs/AUTHOR.md README.md docs/superpowers/specs/2026-12-02-author-pipeline-design.md docs/superpowers/plans/2026-12-02-author-pipeline.md
git commit -m "docs: 新增作者流水线 runbook（AUTHOR.md）"
```

---

### Task 5: 全链路验收

**Files:** 无新增（只运行与收尾提交）。

- [ ] **Step 1: 全测试套件**

Run: `python3 -m unittest discover -s tests -v`
Expected: 全绿（29 旧 + 12 + 4 + 6 = 51 个左右，以实际为准）

- [ ] **Step 2: 双作者 lint + json 模式**

Run: `python3 scripts/author_lint.py yixiu && python3 scripts/author_lint.py slowisquick && python3 scripts/author_lint.py slowisquick --json`
Expected: 全部 exit 0；json 输出 `"ok": true`

- [ ] **Step 3: 负路径冒烟**（验收脚本真的会拦）

Run: `python3 scripts/author_lint.py no_such_author; echo exit=$?`
Expected: 中文报错 + `exit=1`

- [ ] **Step 4: 收尾提交（如有未提交改动）**

```bash
git status --short && git add -A && git commit -m "chore: author 流水线验收收尾"
```
