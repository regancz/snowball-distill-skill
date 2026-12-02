# 多作者知识蒸馏 Skill 仓库 — 设计文档

日期：2026-12-02
状态：builder check 已完成，待需求方批准
仓库位置：`/Users/charles/Project/Android/github/snowball-distill-skill`
skill 命令名：`snowball-distill-skill`（与仓库名一致）

## 1. 意图与背景

参考 `as167888/yixiu-analysis-skill`（MIT），新建一个仓库：把公开内容（帖文、专栏文章）
蒸馏成**可更新的多作者知识库**，以 Claude Code Skill 形式使用。

参考项目是单作者（雪球博主"逸修1"）仿人格 skill + 关键词 RAG，架构可取
（离线 LLM 提炼方法论 + 运行时检索原始语料），但存在结构性问题（见 §8 对照表）。
本仓库修复这些问题，并把"蒸馏一个作者"抽象成可重复的管道，支持任意作者。

### 使用形态（已与需求方确认）

- **单一 skill，按作者路由**：显式指定作者 → 用该作者的蒸馏框架 + 语料检索；
  未指定 → 默认 `yixiu`。
- **clone 式安装**：安装 = clone 仓库；更新 = `git pull`；skill 内置"更新知识库"触发。
- **只做 skill + 蒸馏管道**，不做 web 应用。
- **语料来源 = 雪球**（Snowball）：作者均为雪球博主，语料为雪球帖文/专栏；
  仓库名 `snowball-distill-skill` 因此成立。（日后若收其他平台作者，名字变窄属可接受的历史遗留。）

## 2. 目标

1. **多作者**：每位作者独立目录（语料 / 蒸馏产物 / 元数据隔离），新增作者不动主干。
2. **可更新**：使用者 `git pull` 即可获得新语料与新蒸馏；维护者有完整的再蒸馏流程。
3. **蒸馏管道化**：初始蒸馏 + 增量再蒸馏都有文档化流程与提示词模板，任何人可重复执行
   （这是参考项目最大的缺失）。
4. **数据透明**：语料进 git、格式统一、进库流程成文，消灭"上游爬虫黑盒"。
5. **零配置可用**：无 API key、无第三方 Python 依赖（检索纯 stdlib）。

## 3. 非目标

- Web 聊天应用（明确不做；蒸馏产物日后可复用套壳）。
- 爬虫 / 采集器（语料由维护者按 INGEST.md 格式进库；采集在仓库外进行）。
- 向量检索 / Embedding / 模型微调（"蒸馏"= LLM 提炼 + 关键词 RAG，非训练；
  单作者约 5k 篇量级，关键词检索已验证够用）。

## 4. 反目标（做了即失败）

- 硬编码绝对路径（参考项目 `E:/project/...` 问题）。
- skill 安装后与仓库断联（copy 式安装问题）。
- 蒸馏知识无版本、无语料截止日期（使用者不知道知识有多旧）。

## 5. 已确认的方案选择

| 决策点 | 备选 | 选择 | 理由 |
|---|---|---|---|
| 安装/更新 | A clone 式 / B copy 式 / C 运行时自动检查远端 | **A clone 式** | `git pull` 一条命令同时更新语料+蒸馏+脚本；B 会断联（参考项目之坑）；C 不可控且每次检索多一次网络请求 |
| 多作者形态 | a 单 skill 按作者路由 / b 每作者一个 skill | **a，默认 yixiu** | 需求方指定 |
| Web 应用 | 要 / 不要 | **不要** | 需求方指定；消灭 prompt 双源 |
| 蒸馏引擎 | Claude Code 执行流程 / Python 调 LLM API | **Claude Code 执行** | 蒸馏本质是"LLM 读语料写框架"，Claude Code 即引擎；管道只提供流程+模板+增量计算脚本，零 API key 管理 |
| 检索实现 | 纯 Python 关键词 / SQLite FTS5 | **纯 Python 关键词**（移植 search_kb.py） | 零依赖；FTS5 默认分词对中文差；bigram+时间衰减方案已验证 |
| yixiu v1 蒸馏来源 | a 迁移参考项目旧蒸馏+增量验证 / b 全量重蒸 5k 篇 / c 只迁移不验证 | **a 迁移 + 增量验证** | 保留人工迭代的认知修正轨迹（伊瑟/mk 等）；小时级 vs 多会话级；增量验证让蒸馏管道在真实切片上得到检验 |
| skill 联网能力 | 允许并强制标注 / 严格离线 | **允许 WebSearch/WebFetch，强制标注** | 可补截止日期后的实时事实，但必须与作者知识库观点分开表述，知识截止日期照常自报 |

## 6. 仓库结构

```
author-distill/                        # 名字可改，暂定
├── SKILL.md                           # 入口 skill：作者路由 / 检索指令 / 更新触发 / 时效声明
├── authors/
│   └── yixiu/                         # 一位作者一个目录
│       ├── meta.json                  # 作者元数据 + 蒸馏版本、语料截止日期、changelog
│       ├── corpus/
│       │   └── posts.jsonl            # 标准语料（可多文件 *.jsonl）
│       └── distilled/
│           └── knowledge.md           # 蒸馏产出：方法论框架
├── tools/
│   ├── search.py                      # 检索：--author，默认 yixiu，仓库相对路径
│   ├── since.py                       # 列出某作者"自上次蒸馏截止日期以来"的新语料
│   ├── ingest_check.py                # 语料格式校验（进库前跑）
│   └── install.sh                     # clone 式安装（symlink 或 clone 进 skills 目录）
├── docs/
│   ├── superpowers/specs/2026-12-02-multi-author-distill-design.md  # 本文档
│   ├── INGEST.md                      # 新作者语料进库流程 + JSONL 格式规范
│   ├── DISTILL.md                     # 蒸馏/再蒸馏流程 + 提示词模板（核心文档）
│   └── INSTALL.md                     # 安装与更新教学
├── LICENSE                            # MIT
└── README.md
```

## 7. 各部分设计

### 7.1 语料格式（INGEST.md 规范）

- `authors/<id>/corpus/*.jsonl`，每行一个 JSON 对象：
  `{"id": str, "created_at": "YYYY-MM-DD HH:MM:SS", "text": str, "source": str, "url": str?}`
- `created_at` 必填（时间衰减依赖）；`id` 在作者内唯一；`text` 纯文本或轻 HTML（检索脚本清洗）。
- 进库前跑 `tools/ingest_check.py`（字段完整性、日期格式、重复 id）。
- **yixiu 初始语料**：从参考仓库 `web_app/data/xueqiu_stock.db` 的 `user_posts` +
  `column_articles` 导出（约 4900 + 110 条）。README 注明数据源自
  `as167888/yixiu-analysis-skill`（MIT）及"基于公开内容蒸馏、与原作者无关联、
  不构成投资建议"声明。

### 7.2 检索（tools/search.py）

- 移植 `search_kb.py` 并泛化：
  - 中文 bigram 切分、词频 `1+log(1+count)`、整句短语 +5.0、长度归一、
    半衰期 365 天时间衰减（参考点 = 该作者语料最新日期，避免硬编码锚点过期）。
  - `--author <id>` 选择语料目录，默认 `yixiu`。
  - **零硬编码路径**：以脚本自身位置定位仓库根。
  - `--silent` 输出 JSON 供 skill 调用；`--stats` 输出语料条数/时间范围/蒸馏截止日期。
- 纯 stdlib（json/re/math/sqlite 不需要，直接读 jsonl）。

### 7.3 蒸馏管道（docs/DISTILL.md）— 核心

把参考项目"人肉迭代 SKILL.md"的隐性过程显式化为可重复流程：

- **初始蒸馏**（新作者）：全量语料 → 按提示词模板产出 `knowledge.md`，蒸馏守则：
  1. 分层：长期有效框架（方法论）固化进 knowledge.md；时间敏感事实留给检索层；
  2. 保留观点修正轨迹（早期预估 ≠ 最终看法，以后期为准）；
  3. 误区反向蒸馏（把反复纠正的错误观点蒸成约束）；
  4. 章节带日期戳，meta.json 初始化 cutoff + changelog。
- **增量再蒸馏**（已有作者）：
  1. `python tools/since.py --author <id>` 列出 cutoff 之后的新语料；
  2. 在 Claude Code 会话中按 DISTILL.md 模板修订 knowledge.md
     （更新数字、记录修正、新增框架、删除过时结论）；
  3. 更新 meta.json 的 cutoff 日期 + 追加 changelog 条目；
  4. commit（消息注明"distill: <author> 更新至 <日期>"）。
- 引擎是 Claude Code 本身，不引入任何 LLM API 调用代码。
- **DISTILL.md 内含完整提示词模板**——即参考项目缺失的"如何蒸馏"教学。

**yixiu 的 v1 采用"迁移 + 增量验证"路径**（而非全量重蒸）：

1. **迁移**：把参考项目 SKILL.md 的蒸馏成果按新规范整理为 `authors/yixiu/distilled/knowledge.md`
   ——应用分层守则（时效性事实挪出框架层或标注日期）、保留全部认知修正轨迹、章节带日期戳；
   与参考项目 `web_app/prompt_builder.py` 中与 SKILL.md 分叉的内容对照，以后者（skill 侧）为准，
   遗漏的补入。meta.json 首条 changelog 注明"v1 迁移自 as167888/yixiu-analysis-skill (MIT)"。
2. **增量验证**：对参考项目蒸馏截止（2026-10）之后的新语料跑一次真实的增量再蒸馏，
   这既是知识更新，也是蒸馏管道模板的验收运行——管道上线即被真实数据检验过。

### 7.4 SKILL.md（入口，单源）

- frontmatter：name / description / allowed-tools（Read、Bash、WebSearch、WebFetch）。
- **作者路由**：显式指定 → `authors/<id>/`；未指定 → yixiu。
- **检索触发规则**（泛化自参考项目）：提到实体/概念先检索；数字类问题做近 3 个月
  交叉验证；区分"长期框架直接答"vs"时效数据必须检索"。
- **"更新知识库"触发**：执行 `git pull` + 汇报 changelog 变化。
- **自报时效**：回答可注明"知识截止 <cutoff>"（读 meta.json）。
- **联网规则**：允许 WebSearch/WebFetch 补充截止日期之后的实时事实（财报、股价、新闻），
  但要求——(1) 实时信息必须显式标注"（实时信息，非知识库）"；(2) 与作者知识库的观点分开
  表述，不得混写成作者观点；(3) 知识截止日期照常自报，不因联网而隐去。
- 引用规范：标注来源日期，不整段复制，提炼要点。
- 免责声明。

### 7.5 安装与更新（tools/install.sh + INSTALL.md）

两种模式（install.sh 自动判断）：

1. **开发者模式**：已有仓库 checkout（如 `~/Project/Android/github/author-distill`）
   → `ln -s <repo> ~/.claude/skills/author-distill`，更新 = 在 checkout 里 `git pull`。
2. **最终用户模式**：无 checkout → `git clone <url> ~/.claude/skills/author-distill`，
   更新 = 在该目录 `git pull`。

SKILL.md 的"更新知识库"指令对两种模式都指向同一动作：在 skill 所在目录 `git pull`。

### 7.6 更新闭环

1. **使用者**：skill 内说"更新知识库" → `git pull` → 汇报"新增哪些语料时段、哪些作者
   的蒸馏有修订"。
2. **维护者**：新语料按 INGEST 进库 → `since.py` → DISTILL 流程 → commit/push。
3. **版本可追溯**：meta.json 记录 cutoff + changelog；skill 回答自报知识截止日。

## 8. 参考项目问题修复对照

| 参考项目问题 | 本仓库修法 |
|---|---|
| 蒸馏层不更新就过时 | 再蒸馏管道 + meta.json 版本/cutoff + changelog |
| 无更新流程教学 | DISTILL.md / INGEST.md / INSTALL.md + skill 内置更新触发 |
| 硬编码 `E:/project/...` 路径 | 全部仓库相对路径，脚本自定位 |
| 数据上游黑盒（爬虫不在仓库） | 语料格式成文 + 数据进 git + INGEST 流程 |
| Skill/Web 两套 prompt 分叉 | 不做 web，SKILL.md 单源 |
| 安装后无法更新（copy 式） | clone 式安装，`git pull` 即更新 |

## 9. 约束

- Python 仅用 stdlib；脚本兼容 macOS/Linux。
- git 提交身份：`regancz <33657086+regancz@users.noreply.github.com>`。
- LICENSE：MIT；保留对 `as167888/yixiu-analysis-skill` 的出处致谢。
- 仓库默认公开与否、是否推 GitHub 远端：实现完成后**另行确认**，不自动推送。
- 工具脚本（tools/）除 `git pull`（install.sh 更新动作）外不做网络请求；
  **skill 回答时允许联网**（WebSearch/WebFetch），规则见 §7.4。

## 10. 留给实现者（builder 自行决定）

- `search.py` 移植细节（评分行为与参考实现保持一致即可）。
  实施记录：bigram 展开修复了参考实现的 off-by-one（原 `range(len-2)` 漏掉最后一个
  bigram），是"与参考一致"约束的唯一豁免，由实施计划的测试钉死。
- `install.sh` 两种模式的实现细节。
- yixiu 语料一次性导出脚本的放置（建议 `scripts/` 或 scratch，不进 tools/ 长期维护）。
- SKILL.md 触发词与措辞的具体写法。
- README 的写法与示例报告是否附带（examples/ 可选）。
