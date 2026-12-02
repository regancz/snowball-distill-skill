# snowball-distill-skill — 多作者雪球知识蒸馏

把雪球博主的公开帖文/专栏**蒸馏**成可更新、可检索的 Claude Code Skill：
每位作者一套"蒸馏知识框架 + 原始语料检索"，回答问题时以作者的视角与方法论作答，
并引用带日期的历史帖文。支持多位作者，默认 `yixiu`（逸修1，游戏行业与投资）。

- **离线蒸馏**：LLM 把语料提炼成 `knowledge.md`（方法论/框架/观点修正轨迹），
  流程见 `docs/DISTILL.md`（初始蒸馏 + 增量再蒸馏，含提示词模板）
- **在线检索**：`tools/search.py` 纯 Python 关键词检索（中文 bigram + 时间衰减），
  回答时按需召回原始帖文，数字问题自动做近期交叉验证
- **可更新**：clone 式安装，`git pull` 一条命令同时更新语料、蒸馏知识与脚本；
  skill 内说"更新知识库"即触发

## 快速开始

```bash
git clone https://github.com/regancz/snowball-distill-skill.git
cd snowball-distill-skill
./tools/install.sh          # 软链进 ~/.claude/skills（见 docs/INSTALL.md）
```

重启 Claude Code 后：

```
/snowball-distill-skill 分析一下心动公司的 TapTap 业务
/snowball-distill-skill 对心动小镇 2026 年流水怎么看？
```

不指定作者默认用 yixiu 的知识体系；`authors/` 下有其他作者时可指定切换。

## 目录结构

```
snowball-distill-skill/
├── SKILL.md                  # 入口 skill：作者路由 / 检索触发 / 更新触发 / 联网标注
├── authors/
│   └── yixiu/                # 一位作者一个目录
│       ├── meta.json         # 蒸馏版本、语料截止日期、changelog
│       ├── corpus/posts.jsonl  # 标准语料（雪球帖文 + 专栏，2017-2026）
│       └── distilled/knowledge.md  # 蒸馏产出：知识体系框架
├── tools/
│   ├── search.py             # 检索（--author，默认 yixiu）
│   ├── since.py              # 增量语料计算（再蒸馏输入）
│   ├── ingest_check.py       # 语料进库校验
│   └── install.sh            # clone 式安装/卸载
├── docs/
│   ├── AUTHOR.md             # 新增作者流水线（含验收脚本）
│   ├── DISTILL.md            # 蒸馏/再蒸馏流程 + 提示词模板
│   ├── INGEST.md             # 语料格式与新作者进库
│   └── INSTALL.md            # 安装与更新
├── scripts/
│   ├── author_lint.py        # 新增作者验收（可挂 CI）
│   ├── scrape_xueqiu_corpus.py  # 雪球语料采集 → JSONL
│   ├── export_corpus.py      # 多作者语料导出（--user-id 过滤）
│   └── export_yixiu_corpus.py  # 一次性语料导出（迁移用）
└── tests/                    # unittest 测试（python3 -m unittest discover -s tests）
```

## 知识时效与联网

- 每位作者的 `meta.json` 记录**蒸馏截止日期**（`corpus_cutoff`）与修订历史
  （`changelog`）；skill 回答时效性判断时会自报"知识截止 <日期>"
- 涉及具体数字时 skill 会额外检索最近语料做交叉验证，作者的后期修正优先
- 允许联网查实时事实（财报/股价/新闻），但会标注"（实时信息，非知识库）"
  并与作者观点分开表述

## 新增作者 / 更新语料

新增作者按 `docs/AUTHOR.md` 流水线执行（含验收脚本）。

1. 按 `docs/INGEST.md` 把语料（JSONL）放进 `authors/<id>/corpus/` 并过校验
2. 按 `docs/DISTILL.md` 做初始蒸馏（或对已有作者做增量再蒸馏）
3. 提交后所有使用者 `git pull` 即得

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 致谢与声明

- yixiu 作者的语料与 v1 蒸馏成果源自 [as167888/yixiu-analysis-skill](https://github.com/as167888/yixiu-analysis-skill)（MIT），按本仓库蒸馏守则重新整理
- 语料为雪球公开内容；本项目与逸修1本人及雪球平台无关联，如有侵权请提 Issue
- **本 skill 基于公开内容蒸馏，仅供学习研究，不构成投资建议。投资有风险，决策需谨慎。**

## License

MIT
