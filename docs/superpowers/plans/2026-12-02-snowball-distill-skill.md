# snowball-distill-skill 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新建 `snowball-distill-skill` 仓库——多作者（雪球博主）知识蒸馏 Claude Code Skill，含标准语料格式、关键词检索、可重复的蒸馏/再蒸馏管道、clone 式安装与更新闭环。

**Architecture:** 单一 skill 按作者路由（默认 yixiu）。每位作者一个目录：`corpus/*.jsonl`（标准语料）+ `distilled/knowledge.md`（蒸馏框架）+ `meta.json`（版本/cutoff/changelog）。工具脚本纯 stdlib，以脚本自身位置定位仓库根；蒸馏由 Claude Code 按 `docs/DISTILL.md` 模板执行，无 LLM API 代码。

**Tech Stack:** Python 3 stdlib（unittest 测试）、Bash（install.sh）、Markdown（skill 与流程文档）、git。

**Spec:** `/tmp/claude-1000/-Users-charles-paseo-worktrees-0bq4b2id-grumpy-rat/17275495-5895-068e-97c4-21755678051d/scratchpad/design/2026-12-02-multi-author-distill-design.md`（本计划随附执行时复制进仓库 `docs/superpowers/specs/`）

## Global Constraints

- 仓库根：`/Users/charles/Project/Android/github/snowball-distill-skill`；skill 命令名 = `snowball-distill-skill`；默认作者 = `yixiu`。
- Python 仅用 stdlib；测试跑 `python3 -m unittest discover -s tests -v`；脚本输出强制 UTF-8（`sys.stdout.reconfigure(encoding='utf-8')`）。
- **禁止硬编码绝对路径**：一切路径以脚本文件位置推导仓库根（`Path(__file__).resolve().parents[1]`）；测试可用 `SBD_REPO_ROOT` 环境变量覆盖仓库根。
- git 身份（repo-local）：`regancz <33657086+regancz@users.noreply.github.com>`；提交消息末尾加 `Co-Authored-By: Claude Code <noreply@anthropic.com>`。
- **不推送远端**（是否 push / 建 GitHub 仓库由需求方最终确认）。
- LICENSE = MIT；README 保留对 `as167888/yixiu-analysis-skill`（MIT）的出处致谢与"基于公开内容蒸馏、与原作者无关联、不构成投资建议"声明。
- 语料 JSONL 行格式（字段名固定）：`{"id": str, "created_at": "YYYY-MM-DD HH:MM:SS", "text": str, "source": "post"|"column", "url": str?}`；`id` 在作者内唯一，导出时按来源表加前缀（如 `user_posts-387258691`）。
- `meta.json` 字段名固定：`author, display_name, platform, description, knowledge_version, corpus_cutoff, distilled_at, changelog[]`，changelog 条目 = `{"date","version","note"}`。
- 评分行为与参考实现 `knowledge/search_kb.py` 保持一致：词命中 `1.0+log(1+count)`、整句短语 +5.0、长度归一 `/(1+log(1+len/500))`、时间衰减 `2.0*0.5**(days_ago/365)`（参考点 = 该作者语料最新 created_at）。

## Review Focus

1. **中英混合查询**（如 `"TapTap 估值"`）：中文 bigram 展开与英文整词共存，两种文本都要能命中——`Task 4` golden 查询测试覆盖。
2. **作者目录不存在 / 语料为空**：脚本报一句错误并以非零码退出，不抛 traceback——`Task 4`/`Task 7` 各有对应测试。
3. **时间衰减参考点回归**（参考项目历史 bug：锚点硬编码导致新帖加分坍缩）：boost 锚定语料最新日期而非固定日期——`Task 4` 有专门回归测试。
4. **text 含 HTML 标签/链接**：清洗后检索与 snippet 不含标签、片段围绕最佳命中位置——`Task 4` snippet 测试覆盖。
5. **meta.json 缺失或损坏**：`search.py --stats` 不崩溃（cutoff 显示 unknown），`since.py` 明确报错退出非零——`Task 5` 两个测试覆盖。

---

### Task 1: 仓库脚手架与文档归位

**Files:**
- Create: `snowball-distill-skill/`（git 仓库）、`.gitignore`、`LICENSE`、`docs/superpowers/specs/2026-12-02-multi-author-distill-design.md`、`docs/superpowers/plans/2026-12-02-snowball-distill-skill.md`

**Interfaces:**
- Consumes: scratchpad 中的设计文档与本计划（路径见 Spec）。
- Produces: 仓库根目录，后续所有任务的落点；`tests/`、`tools/`、`authors/`、`scripts/`、`docs/` 空目录骨架（含 `.gitkeep`）。

- [ ] **Step 1: 创建仓库与目录骨架**

```bash
mkdir -p /Users/charles/Project/Android/github/snowball-distill-skill && cd $_
git init
git config user.name regancz
git config user.email 33657086+regancz@users.noreply.github.com
mkdir -p tests tools authors scripts docs/superpowers/specs docs/superpowers/plans
```

- [ ] **Step 2: 写入 .gitignore 与 LICENSE**

`.gitignore` 内容：`__pycache__/`、`*.pyc`、`.DS_Store`。
`LICENSE`：MIT License，Copyright (c) 2026 regancz。

- [ ] **Step 3: 归位设计文档与实施计划**

把 scratchpad 的 `2026-12-02-multi-author-distill-design.md` 复制到 `docs/superpowers/specs/`，本计划复制到 `docs/superpowers/plans/`。

- [ ] **Step 4: 验证结构并提交**

```bash
find . -type f | sort   # 期望看到 LICENSE、.gitignore、docs 下两个 md
git add -A && git commit -m "chore: 初始化 snowball-distill-skill 仓库（设计与实施计划）"
```

---

### Task 2: 语料共享库、校验工具与进库规范

**Files:**
- Create: `tools/corpus.py`、`tools/ingest_check.py`、`docs/INGEST.md`
- Test: `tests/test_corpus.py`、`tests/test_ingest_check.py`、`tests/fixtures/sample_corpus/good.jsonl`、`tests/fixtures/sample_corpus/bad.jsonl`

**Interfaces:**
- Consumes: Task 1 的仓库骨架。
- Produces（后续任务依赖，签名固定）:
  - `corpus.find_repo_root() -> Path`（env `SBD_REPO_ROOT` 覆盖）
  - `corpus.parse_date(s: str) -> datetime | None`（取前 10 位 `%Y-%m-%d`）
  - `corpus.clean_html(text: str) -> str`（去 `<...>`、`{...}`，空白归一）
  - `corpus.load_corpus(author: str) -> list[dict]`（合并 `authors/<author>/corpus/*.jsonl`，按文件名排序；目录缺失抛 `CorpusError`）
  - `corpus.load_meta(author: str) -> dict`（缺失/坏 JSON 抛 `MetaError`）
  - `corpus.CorpusError` / `corpus.MetaError`（均继承 `Exception`）
  - `ingest_check.check_file(path: Path) -> list[str]`（问题描述列表，空 = 通过）
  - `ingest_check.check_author(author: str) -> list[str]`

- [ ] **Step 1: 写 fixtures 与失败测试**

`good.jsonl`：两行合法数据（一行 source=post、一行 source=column，日期相隔 1 年）。
`bad.jsonl`：缺 `created_at`、日期格式错（`2026/13/40`）、重复 id 各一行。
测试用例（`unittest`，`sys.path.insert(0, str(REPO_ROOT/'tools'))` 后 import）：

```python
def test_parse_date_accepts_datetime_and_date(self): ...   # "2026-05-05 22:11:30" 与 "2026-05-05" 均解析；垃圾输入返回 None
def test_clean_html_strips_tags_and_braces(self): ...      # '<p><a href="x">$A$</a></p>{k}' -> '$A$' 去多余空白
def test_load_corpus_merges_sorted_jsonl(self): ...        # 2 条记录，含 source 字段
def test_load_corpus_missing_author_raises(self): ...      # assertRaises(CorpusError)
def test_load_meta_missing_raises(self): ...               # assertRaises(MetaError)
def test_check_file_reports_each_problem(self): ...        # bad.jsonl 返回 3 条问题（缺字段/日期/重复id）
def test_check_file_good_passes(self): ...                 # good.jsonl 返回 []
```

- [ ] **Step 2: 运行确认失败**

Run: `python3 -m unittest discover -s tests -v`
Expected: FAIL（ModuleNotFoundError: corpus / ingest_check）

- [ ] **Step 3: 实现 `tools/corpus.py` 与 `tools/ingest_check.py`**

模块顶部 `sys.path` 自定位；`find_repo_root()` 优先读 `SBD_REPO_ROOT`，否则 `Path(__file__).resolve().parents[1]`。`ingest_check` 检查项即 fixtures 锁定的三类问题 + `id/text/source` 缺失；CLI：`python3 tools/ingest_check.py --author <id>` 或给文件路径，有问题打印并 exit 1，否则 exit 0。

- [ ] **Step 4: 运行确认通过**

Run: `python3 -m unittest discover -s tests -v`
Expected: 全部 PASS

- [ ] **Step 5: 写 `docs/INGEST.md` 并提交**

内容：JSONL 字段表（名字与 Global Constraints 一致）、id 前缀规则、`ingest_check.py` 用法、新作者进库三步（建目录 → 放语料 → 跑校验）。随后 commit：

```bash
git add tests tools docs/INGEST.md && git commit -m "feat: 语料共享库与进库校验工具"
```

---

### Task 3: yixiu 语料一次性迁移

**Files:**
- Create: `scripts/export_yixiu_corpus.py`、`authors/yixiu/corpus/posts.jsonl`
- Test: `tests/test_export_yixiu.py`
- Data source: 参考仓库 `web_app/data/xueqiu_stock.db`（git 跟踪于 `as167888/yixiu-analysis-skill`；如 `/tmp/yixiu-analysis-skill-0bq4b2id` 已清理，重新 `git clone --depth 1`）

**Interfaces:**
- Consumes: `corpus.parse_date`（Task 2）。
- Produces:
  - `export_yixiu_corpus.convert_row(row_id, created_at, text, source, title="") -> dict`（id 加前缀 `user_posts-`/`column_articles-`；column 行 text = `f"{title} {text}"`，与参考 `load_from_db` 一致）
  - `authors/yixiu/corpus/posts.jsonl`（约 4900 post + 110 column 条，时间范围 2017-04 → 2026-10）

- [ ] **Step 1: 写失败测试**

```python
def test_convert_row_namespaces_ids(self): ...        # user_posts 行 id == "user_posts-123"；column 行 == "column_articles-456"
def test_convert_row_folds_column_title(self): ...    # column 行 text 以 title 开头
```

- [ ] **Step 2: 运行确认失败**（ModuleNotFoundError）

- [ ] **Step 3: 实现并执行导出**

`scripts/export_yixiu_corpus.py <src.db> --out <path>`：读 `user_posts(id,created_at,text)` 与 `column_articles(id,created_at,title,text)`，跳过空 text，UTF-8 写 JSONL。执行：

```bash
python3 scripts/export_yixiu_corpus.py /tmp/yixiu-analysis-skill-0bq4b2id/web_app/data/xueqiu_stock.db \
  --out authors/yixiu/corpus/posts.jsonl
python3 tools/ingest_check.py --author yixiu    # 期望 exit 0
```

- [ ] **Step 4: 验收数字**

```bash
wc -l authors/yixiu/corpus/posts.jsonl            # 期望 5000 左右（约 4900+110）
python3 tools/ingest_check.py --author yixiu && echo OK
python3 -m unittest discover -s tests -v          # 全 PASS
```

- [ ] **Step 5: 提交**

```bash
git add scripts tests authors/yixiu/corpus && git commit -m "feat: 迁移 yixiu 雪球语料（user_posts + column_articles）"
```

---

### Task 4: 检索工具 search.py

**Files:**
- Create: `tools/search.py`
- Test: `tests/test_search.py`（复用 `tests/fixtures/sample_corpus/`，另建 `tests/fixtures/author_a/corpus/`）

**Interfaces:**
- Consumes: `corpus.load_corpus / parse_date / clean_html / load_meta / find_repo_root`（Task 2）。
- Produces（签名固定）:
  - `search.query_terms(query: str) -> list[str]`（空格分词去停用词 + 中文子串 bigram 展开）
  - `search.recency_boost(created_at: str, reference: datetime, half_life_days: int = 365) -> float`（`2.0*0.5**(days_ago/half_life)`）
  - `search.score_post(post: dict, terms: list[str], phrase: str, reference: datetime) -> float | None`（无命中返回 None；公式见 Global Constraints）
  - `search.extract_snippet(text: str, terms: list[str], window: int = 200) -> tuple[str, bool]`
  - `search.search(author: str, query: str, top_n: int = 8) -> list[dict]`（条目 `{id, created_at, source, score, snippet}`）
  - `search.get_stats(author: str) -> dict`（`{author, total, date_range, corpus_cutoff, distilled_at, knowledge_version}`，meta 缺失时后三项为 `"unknown"`）
  - `search.main(argv: list[str]) -> int`
- CLI（与参考 `search_kb.py` 兼容）：`python3 tools/search.py "<query>" [top_n] [--author id] [--silent|--json] [--stats]`。

- [ ] **Step 1: 写失败测试**

fixture：三条已知文本/日期的帖子（一条含 HTML、一条含"TapTap 估值"、一条旧的同词文本）。

```python
def test_query_terms_bigrams_chinese(self): ...          # "心动估值" -> 含 "心动","动估","估值"
def test_recency_boost_exact_values(self): ...           # assertAlmostEqual：0天=2.0；365天=1.0；锚点=传入 reference
def test_recency_anchor_follows_corpus_latest(self): ... # 回归测试：同两帖在不同最新日期的语料中 boost 差异符合各自锚点
def test_score_phrase_match_beats_single_term(self): ...
def test_score_golden_value(self): ...                   # assertAlmostEqual(places=4) 锁定整套公式
def test_mixed_language_query_hits(self): ...            # "TapTap 估值" 命中中英混合文本
def test_snippet_is_clean_and_centered(self): ...        # 无 HTML 标签；窗口 ±200；补 "..."
def test_search_missing_author_raises_corpus_error(self): ...
def test_get_stats_without_meta_marks_unknown(self): ...
```

- [ ] **Step 2: 运行确认失败**（ModuleNotFoundError）

- [ ] **Step 3: 实现 `tools/search.py`**

评分与 snippet 逻辑按 Global Constraints 与参考实现移植；`get_stats` 先取语料 min/max created_at，再容错读 meta；`main` 对 `CorpusError`/`MetaError` 打印一行错误并 exit 2。

- [ ] **Step 4: 运行确认通过**

Run: `python3 -m unittest discover -s tests -v` → 全 PASS；
冒烟：`python3 tools/search.py "心动 TapTap" 3 --author yixiu` 输出 3 条带日期结果。

- [ ] **Step 5: 提交** `git add tools tests && git commit -m "feat: 多作者关键词检索工具（bigram + 时间衰减）"`

---

### Task 5: 蒸馏版本元数据与增量计算 since.py

**Files:**
- Create: `tools/since.py`、`authors/yixiu/meta.json`（初始版）
- Test: `tests/test_since.py`

**Interfaces:**
- Consumes: `corpus.load_corpus / load_meta / parse_date`（Task 2）。
- Produces:
  - `since.posts_since(author: str, cutoff: str) -> list[dict]`（`created_at` 严格晚于 `cutoff` 日期的条目，按时间升序）
  - `since.main(argv: list[str]) -> int`
  - `authors/yixiu/meta.json` 初值：`{"author":"yixiu","display_name":"逸修1","platform":"xueqiu","description":"游戏行业与投资分析（雪球 2017-2026）","knowledge_version":"1.0.0","corpus_cutoff":"2026-10-09","distilled_at":"2026-12-02","changelog":[{"date":"2026-12-02","version":"1.0.0","note":"v1 迁移自 as167888/yixiu-analysis-skill (MIT) 蒸馏成果并按新规范整理"}]}`
  （`corpus_cutoff` 以 Task 3 语料实际最大日期为准修正。）
- CLI：`python3 tools/since.py --author <id> [--limit N] [--json]`（默认打印摘要：条数 + 时间范围；`--json` 输出完整条目）。

- [ ] **Step 1: 写失败测试**

```python
def test_posts_since_filters_and_sorts(self): ...        # cutoff 边界：等于 cutoff 的不返回
def test_posts_since_reads_cutoff_from_meta(self): ...
def test_since_missing_meta_exits_nonzero(self): ...     # main() 返回 2，不抛 traceback
```

- [ ] **Step 2: 运行确认失败**

- [ ] **Step 3: 实现 `tools/since.py` + 写 `authors/yixiu/meta.json`**

按 Interfaces 写死 meta 初值；`main` 的 `--limit` 截断输出条目数。

- [ ] **Step 4: 运行确认通过**

Run: `python3 -m unittest discover -s tests -v` → 全 PASS；
冒烟：`python3 tools/since.py --author yixiu` 输出摘要（预期 0 条新语料，cutoff = 语料最大日期）。

- [ ] **Step 5: 提交** `git add tools tests authors/yixiu/meta.json && git commit -m "feat: 蒸馏版本元数据与增量语料计算"`

---

### Task 6: 蒸馏流程文档 DISTILL.md

**Files:**
- Create: `docs/DISTILL.md`

**Interfaces:**
- Consumes: 设计文档 §7.3 的蒸馏守则。
- Produces: 初始蒸馏与增量再蒸馏的完整可执行流程 + 提示词模板；Task 7 的迁移与 Task 9 的验证运行都以它为准绳。

- [ ] **Step 1: 写 `docs/DISTILL.md`**

必备小节（标题固定，便于验收 grep）：
1. `## 初始蒸馏`（新作者：全量语料 → knowledge.md 产出步骤）
2. `## 增量再蒸馏`（`since.py` 取新语料 → 修订 knowledge.md → 更新 meta.json cutoff + changelog → commit 规范，消息 `distill: <author> 更新至 <日期>`）
3. `## 蒸馏守则`（四条：长期框架 vs 时效事实分层、保留观点修正轨迹、误区反向蒸馏、章节带日期戳）
4. `## 提示词模板`（一段可直接粘给 Claude Code 的模板正文，覆盖：输入=新语料、输出=knowledge.md 修订 + changelog 条目、禁止事项=不得杜撰数字/不得丢失修正轨迹）

- [ ] **Step 2: 验收结构**

```bash
grep -c '^## ' docs/DISTILL.md    # 期望 >= 4
grep '提示词模板' docs/DISTILL.md && echo OK
```

- [ ] **Step 3: 提交** `git add docs/DISTILL.md && git commit -m "docs: 蒸馏/再蒸馏流程与提示词模板"`

---

### Task 7: yixiu 蒸馏迁移（knowledge.md + meta 对账）

**Files:**
- Create: `authors/yixiu/distilled/knowledge.md`
- Modify: `authors/yixiu/meta.json`（仅当迁移中发现 cutoff/描述需修正）
- Reference: `/tmp/yixiu-analysis-skill-0bq4b2id/SKILL.md`（蒸馏主源）、`/tmp/yixiu-analysis-skill-0bq4b2id/web_app/prompt_builder.py`（对照补漏）

**Interfaces:**
- Consumes: Task 6 的蒸馏守则。
- Produces: `authors/yixiu/distilled/knowledge.md`——Task 8 的 SKILL.md 引用它，Task 9 在其上增量修订。

- [ ] **Step 1: 按守则迁移写 `knowledge.md`**

结构（标题固定）：`# 逸修1 知识体系（蒸馏）` → `## 元信息`（语料范围、蒸馏版本、截止日期、出处 MIT 致谢）→ `## 核心投资理念` → `## 游戏行业分析框架` → `## TapTap 平台分析框架` → `## 财报分析方法` → `## 估值分析方法` → `## 投资决策方法` → `## 常见认知误区` → `## 时效性数据附录（含日期事实）`。
迁移规则：认知修正轨迹案例（伊瑟、mk）原文保留；"PC 版 2026 Q2 站稳 50 万+ DAU"等带日期事实挪入时效附录或保留日期戳；`prompt_builder.py` 中有而 SKILL.md 没有的观点补入；**删除任何绝对路径与检索命令硬编码**。

- [ ] **Step 2: 验收检查**

```bash
grep -r 'E:/project\|E:\\project' authors/yixiu/ && echo FAIL || echo OK     # 期望 OK
grep '^## ' authors/yixiu/distilled/knowledge.md                             # 期望 9 个小节齐全
python3 -c "import json;json.load(open('authors/yixiu/meta.json'))"          # meta 仍合法
```

- [ ] **Step 3: 提交** `git add authors/yixiu && git commit -m "feat: yixiu 蒸馏知识 v1（迁移自 as167888/yixiu-analysis-skill，按新守则整理）"`

---

### Task 8: 入口 SKILL.md

**Files:**
- Create: `SKILL.md`

**Interfaces:**
- Consumes: `authors/yixiu/distilled/knowledge.md`、`tools/search.py`、`tools/since.py`（引用其 CLI）、meta.json 的 `corpus_cutoff`。
- Produces: 用户可见的 skill 本体（安装后即 `/snowball-distill-skill`）。

- [ ] **Step 1: 写 `SKILL.md`**

frontmatter（固定）：`name: snowball-distill-skill`、description（多作者雪球知识蒸馏分析，默认 yixiu）、`allowed-tools: [Read, Bash, WebSearch, WebFetch]`。
正文必备小节（标题固定）：
1. `## 作者路由`——显式指定作者 → `authors/<id>/`；未指定 → yixiu。
2. `## 知识库检索（必须执行）`——`python3 <repo>/tools/search.py "<关键词>" --author <id> --silent`；触发规则（实体/概念先检索、数字问题补搜近 3 个月交叉验证、以后期修正为准）。
3. `## 时效与联网规则`——知识截止读 meta.json 自报；WebSearch/WebFetch 结果必须标注"（实时信息，非知识库）"且与作者观点分开表述。
4. `## 更新知识库`——在 skill 目录执行 `git pull`，汇报 changelog 新增条目与新增语料时段。
5. `## 回答风格与引用`——提炼要点标注日期，不整段复制；免责声明。

- [ ] **Step 2: 验收检查**

```bash
head -8 SKILL.md | grep 'snowball-distill-skill'      # frontmatter 名称正确
grep -c '^## ' SKILL.md                               # 期望 >= 5
grep 'git pull' SKILL.md && grep '实时信息' SKILL.md && echo OK
```

- [ ] **Step 3: 提交** `git add SKILL.md && git commit -m "feat: 入口 skill（多作者路由 + 检索 + 更新触发 + 联网标注）"`

---

### Task 9: 增量验证蒸馏运行（管道验收）

**Files:**
- Modify: `authors/yixiu/distilled/knowledge.md`、`authors/yixiu/meta.json`

**Interfaces:**
- Consumes: `tools/since.py`、`docs/DISTILL.md` 提示词模板。
- Produces: 管道被真实数据检验过的证据；meta.json 的 `corpus_cutoff`/`changelog` 前进一条。

- [ ] **Step 1: 取增量语料**

```bash
python3 tools/since.py --author yixiu --json > /tmp/sbd_new_posts.json
```
若 0 条（cutoff 已是语料末端）：改用语料最近 3 个月切片作验证运行（`search.py` 按日期取），并在 changelog 注明"验证运行（无新增语料）"。

- [ ] **Step 2: 按 `docs/DISTILL.md` 提示词模板执行修订**

读增量/切片语料，对照 knowledge.md：更新数字、记录观点修正、新增框架、把过时结论挪入或删除。禁止杜撰语料外数字。

- [ ] **Step 3: 更新 meta.json 并验收**

`corpus_cutoff` 前进到新语料最大日期（验证运行则保持）；changelog 追加 `{"date":"2026-12-02","version":"1.0.1","note":"增量再蒸馏至 <日期>（管道验收运行）"}`，`knowledge_version` → `1.0.1`。
验收：`python3 tools/since.py --author yixiu` 输出 0 条；`grep '1.0.1' authors/yixiu/meta.json`。

- [ ] **Step 4: 提交** `git add authors/yixiu && git commit -m "distill: yixiu 增量再蒸馏（管道验收运行）"`

---

### Task 10: 安装脚本、安装文档与 README

**Files:**
- Create: `tools/install.sh`、`docs/INSTALL.md`、`README.md`

**Interfaces:**
- Consumes: 前序全部产物的目录布局。
- Produces: `install.sh` 支持两模式（详见设计 §7.5）：仓库外 `SKILLS_DIR` 环境变量覆盖（默认 `~/.claude/skills`）；`--clone <url>` 模式克隆到 `$SKILLS_DIR/snowball-distill-skill`；默认模式软链当前仓库到该路径；幂等（重复执行不破坏）。

- [ ] **Step 1: 写 `tools/install.sh`**

用法：`./tools/install.sh [--clone <url>] [--uninstall]`；关键点：`set -euo pipefail`、目标已存在且是正确链接则提示无需变更、错误路径冲突时报错退出。

- [ ] **Step 2: 安装冒烟验证**

```bash
SKILLS_DIR=$(mktemp -d)/skills ./tools/install.sh
ls -la "$SKILLS_DIR/snowball-distill-skill"    # 期望软链指向仓库根
SKILLS_DIR=$(mktemp -d)/skills ./tools/install.sh --clone /Users/charles/Project/Android/github/snowball-distill-skill
test -f "$SKILLS_DIR/snowball-distill-skill/SKILL.md" && echo OK
```

- [ ] **Step 3: 写 `docs/INSTALL.md` 与 `README.md`**

INSTALL.md：两模式安装、更新（`git pull` + skill 内"更新知识库"）、卸载。README：项目定位（多作者雪球知识蒸馏 skill）、目录结构表、快速开始（安装 → 调用示例 `/snowball-distill-skill 分析心动公司`）、蒸馏管道指针（DISTILL.md/INGEST.md）、**出处致谢与免责声明**（Global Constraints 措辞）。

- [ ] **Step 4: 验收并提交**

```bash
grep 'as167888/yixiu-analysis-skill' README.md && grep '不构成投资建议' README.md && echo OK
git add tools/install.sh docs/INSTALL.md README.md && git commit -m "docs: clone 式安装脚本、安装教学与 README"
```

---

### Task 11: 端到端验收

**Files:**
- Modify: 修复验收中发现的问题（如有）

**Interfaces:**
- Consumes: 全部前序任务。

- [ ] **Step 1: 全量测试**

Run: `python3 -m unittest discover -s tests -v`
Expected: 全 PASS，0 fail 0 error。

- [ ] **Step 2: 检索与管道冒烟**

```bash
python3 tools/search.py "心动 TapTap ADN 估值" 5 --author yixiu --silent   # 合法 JSON，5 条
python3 tools/search.py "估值" 3 --author nobody ; echo exit=$?            # 期望 exit=2，一行错误
python3 tools/since.py --author yixiu                                       # 期望 0 条待蒸馏
python3 tools/ingest_check.py --author yixiu && echo OK
```

- [ ] **Step 3: 最终检查与提交**

```bash
grep -rn 'E:/project' . --include='*.py' --include='*.md' && echo FAIL || echo OK   # 期望 OK
git add -A && git commit -m "chore: 端到端验收" || true
git log --oneline    # 期望 10 个左右按任务划分的提交
```

验收后向需求方汇报，并**询问是否推 GitHub 远端**（不自动 push）。
