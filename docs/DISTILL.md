# 蒸馏流程（DISTILL）

蒸馏 = 用 LLM（Claude Code 会话）把作者的公开语料提炼成结构化知识文件
`authors/<作者id>/distilled/knowledge.md`，并与 `meta.json` 的版本/cutoff/changelog
保持同步。本流程可重复执行：**任何人按此文档都能为新作者做初始蒸馏、为老作者做增量再蒸馏**。

## 初始蒸馏

适用于新作者（`authors/<作者id>/` 已按 `docs/INGEST.md` 放好语料，尚无
`distilled/knowledge.md`）。

1. **摸底**：`python3 tools/search.py --stats --author <id>` 看语料规模与时间范围；
   再用若干主题关键词抽样浏览语料，弄清作者的领域、文体与关注点。
2. **分批阅读**：语料按时间分段通读（借助 `tools/search.py` 按主题聚类），
   记录反复出现的：方法论/框架、核心观点、数字与事实、观点修正、被反复纠正的误区。
3. **成文**：按提示词模板（见下）产出 `distilled/knowledge.md`，遵守蒸馏守则。
4. **登记**：初始化 `meta.json`（字段见 INGEST/设计文档；`changelog` 首条注明
   蒸馏来源与日期），`corpus_cutoff` = 语料最大 `created_at` 日期。
5. **提交**：`git add authors/<作者id> && git commit -m "distill: <作者id> 初始蒸馏"`。

## 增量再蒸馏

适用于已有 `knowledge.md`、语料更新过（`since.py` 报告有新条目）的作者。

1. **取增量**：
   ```bash
   python3 tools/since.py --author <id> --json > /tmp/new_posts.json
   ```
   条目为 0 时不必再蒸馏；想做知识保鲜的验证运行可改取最近 3 个月切片，
   并在 changelog 注明"验证运行（无新增语料）"。
2. **修订**：按提示词模板对照 `knowledge.md` 修订（更新数字、记录观点修正、
   新增框架、删除或降级过时结论）。
3. **登记**：`meta.json` 的 `corpus_cutoff` 前进到新语料最大日期；
   `knowledge_version` 递增；`changelog` 追加一条
   `{"date": "<今天>", "version": "<新版本>", "note": "增量再蒸馏至 <cutoff 日期>"}`。
4. **提交**：`git commit -m "distill: <作者id> 更新至 <cutoff 日期>"`。

## 蒸馏守则

1. **长期框架 vs 时效事实分层**：方法论、分析框架进正文各章；
   带日期的数字/事件性事实要么进"时效性数据附录"、要么原文保留日期戳。
   正文里不允许存在"假装永远成立"的时点数据。
2. **保留观点修正轨迹**：作者改口、下调预期、承认错误的案例是高价值知识，
   按"初始预期 → 修正 → 启示"完整保留，不得只留最终结论。
3. **误区反向蒸馏**：作者反复纠正的错误观点，蒸成"常见认知误区"约束
   （错误说法 → 正确说法）。
4. **章节带日期戳**：更新过的章节标注 `(YYYY-MM 更新)`；全文件头部写明
   语料范围与蒸馏截止日期。

## 提示词模板

把下面整段（替换占位符后）粘给 Claude Code 会话执行；输入语料为
`/tmp/new_posts.json`（增量）或指定时间切片。

```text
你是知识蒸馏执行者。任务：把作者「<作者名>」的新语料增量修订进它的蒸馏知识文件。

输入：
- 新语料：/tmp/new_posts.json（JSONL 记录列表，含 created_at / text / source）
- 现行知识文件：authors/<作者id>/distilled/knowledge.md
- 现行元数据：authors/<作者id>/meta.json

输出（直接写文件，不要只给建议）：
1. knowledge.md 的修订版——对照新语料：
   a. 新语料推翻旧数字/旧判断的，更新正文并加 (YYYY-MM 更新) 日期戳；
   b. 作者观点修正的，按"初始预期 → 修正 → 启示"补入修正轨迹；
   c. 新出现的框架/方法论，补入对应章节或新建小节；
   d. 时点性事实（财报数字、产品表现、事件）移入"时效性数据附录"并带日期；
   e. 与旧知识矛盾且作者未明说取舍的，两说并存并注明分歧，不要自行裁决。
2. meta.json 的更新版：corpus_cutoff 前进到新语料最大日期、knowledge_version
   递增、changelog 追加一条 {date, version, note}。

禁止事项：
- 不得杜撰语料之外的数字、日期、引语；
- 不得丢失已有的观点修正轨迹；
- 不得删除"常见认知误区"章节的既有条目（只能增补）；
- 不确定的内容宁可不写，或明确标注"（待核实）"。
```
