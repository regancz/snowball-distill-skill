# 新增作者流水线（author pipeline）设计

日期：2026-12-02　状态：已批准　规模：小（一份 runbook + 一个验收脚本 + 补单测）

## 意图

把「新增作者」从一次会话的手工经验（slowisquick 实跑验证过的全流程）固化为可重复、
可验收的流水线：任何人按文档跑完就能交付一个合格的 `authors/<id>/` 目录，遗漏步骤会被
验收脚本拦下。

## 目标

1. **`docs/AUTHOR.md`（runbook）**：五步流程——调研 → 采集 → 导出 → 校验 → 蒸馏登记。
   每步给出：命令、验收标准、实测踩坑（WAF 挑战页 fetch 不可解、限流 110017 需长冷却、
   翻页字段是 `page`/`maxPage`、断点续跑的状态文件）。链接 `docs/INGEST.md`、
   `docs/DISTILL.md` 作为子流程，不合并。
2. **`scripts/author_lint.py`（验收脚本）**：对指定作者一键验收，exit code 可接 CI。
   检查项：
   - 语料存在且 `tools/ingest_check.py --author` 通过；
   - `meta.json` 字段齐全（author/display_name/platform/description/knowledge_version/
     corpus_cutoff/distilled_at/changelog[]）且类型正确；
   - `distilled/knowledge.md` 存在且非空；
   - `knowledge_version` 与 changelog 最新条目一致；`corpus_cutoff` 为合法日期且
     不早于语料最大 `created_at` 的日期部分；`distilled_at` 合法；
   - changelog 首条含蒸馏来源说明。输出以人读为主，`--json` 供机器。
3. **补单测**：`tests/test_export_corpus.py`（--user-id 过滤）、
   `tests/test_scrape_units.py`（parse_status/load_existing/write_corpus/is_challenge/
   状态读写）、`tests/test_author_lint.py`（各检查项的红绿路径）。

## 非目标

- 不做全自动编排器（爬虫需人守 Chrome、蒸馏需 LLM 会话，编排器必在交互点停摆）。
- 不改 `tools/`（corpus/search/since/ingest_check）与既有 `export_yixiu_corpus.py` 的行为。
- 不自动蒸馏；蒸馏走 `docs/DISTILL.md` 的提示词模板。

## 备选方案与取舍

| 方案 | 结论 |
|---|---|
| **A. 文档 + 验收脚本**（选定） | 可验收的部分全部脚本化；蒸馏等判断性工作留给人/LLM；漏步 lint 即红 |
| B. 纯文档 | 最轻，但无强制力，流程漂移无人发现 |
| C. 全自动编排器 | 交互点（Chrome 登录、LLM 蒸馏）无法闭合，复杂度不划算 |

## 我方定夺（builder calls）

- `AUTHOR.md` 是总指挥，INGEST/DISTILL 保持独立子文档。
- lint 默认人读输出，`--json` 机器可读；CI 接入方式沿用仓库现有门槛模式（不新造机制）。
- 新脚本单测用 stdlib `unittest`（与 tests/ 现状一致，不引入 pytest）。

## 留给实现者的部分

- lint 各检查项的具体报错文案；AUTHOR.md 篇幅与示例密度。
