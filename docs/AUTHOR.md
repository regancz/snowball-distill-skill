# 新增作者流水线

把一位雪球作者从零接入本仓库的标准流程：**调研 → 采集 → 导出 → 校验 → 蒸馏登记**，
终点是 `python3 scripts/author_lint.py <id>` 全绿。任何一步没过，不要进下一步。

## 总览

| 步骤 | 命令 | 验收标准 |
|---|---|---|
| 1 调研 | 雪球搜索 API 拿 profile | 拿到用户 id / 域名 / 简介 / 发文量 |
| 2 采集 | `python3 scripts/scrape_xueqiu_corpus.py --user-id <uid> --author <id>` | 行数接近接口 total，时间跨度完整 |
| 3 导出（可选） | `python3 scripts/export_corpus.py <src.db> --out authors/<id>/corpus/posts.jsonl --user-id <uid>` | 导出条数 = 目标用户非空文本行数 |
| 4 校验 | `python3 tools/ingest_check.py --author <id>` | 打印 `OK`（exit 0） |
| 5 蒸馏登记 | 按 `docs/DISTILL.md` 初始蒸馏 | `distilled/knowledge.md` + `meta.json` 就位 |
| 终检 | `python3 scripts/author_lint.py <id>` | `OK`（exit 0） |

## 步骤 1：调研

雪球搜索接口查作者档案（页面在 `www.xueqiu.com`，接口用相对路径调）：

```bash
# 打开作者主页确认身份后，用搜索接口拿结构化档案
curl -sL -c /tmp/xq.txt -A "Mozilla/5.0" https://xueqiu.com/ -o /dev/null
curl -sL -b /tmp/xq.txt -A "Mozilla/5.0" -H "Referer: https://xueqiu.com/" \
  "https://xueqiu.com/query/v1/search/user.json?q=<昵称URL编码>&count=5"
```

从返回里记下：`id`（数字用户 ID）、`domain`（雪球域名）、`screen_name`、`description`、
`status_count`（发文量）。

**定 id**：`authors/<id>/` 用 ASCII，推荐雪球域名（如 `slowisquick`）；`display_name`
用雪球昵称。两个名字之后都要用在命令里，先定死。

## 步骤 2：采集

```bash
python3 scripts/scrape_xueqiu_corpus.py --user-id <uid> --author <id>
```

- 产出：`authors/<id>/corpus/posts.jsonl`（INGEST 标准 JSONL，id 前缀 `user_posts-`）
- 验收：末行「✅ 完成」，条数接近接口 `total`（空文本行会被过滤，略少是正常的），
  时间跨度从注册年附近到当天
- 断点续跑：中断后原命令重跑，状态文件记录翻页进度，已抓的 id 自动去重
- 试跑：`--max-pages 5` 只抓前 5 页

**实测踩坑（别再踩）**：

1. **勿用 Playwright / Selenium 驱动浏览器** —— 自动化标记会被雪球 WAF 判定为爬虫，
   验证永远过不去。脚本用原生 Chrome + CDP，页面指纹与手动打开一致。
2. **fetch 必须用相对路径** `/v4/statuses/user_timeline.json?...` —— 页面在
   `www.xueqiu.com`，写死 `https://xueqiu.com/...` 会被浏览器跨源拒绝。
3. **翻页字段是 `page` / `maxPage` / `total`**（响应信封），没有 `next_page`。
4. **游客 token 限流**：约每 4 个请求一挡 WAF 挑战（HTML 混淆脚本）——脚本自动用
   iframe 过挑战自愈；接口报「操作过于频繁」（110017）是时间窗限流，脚本自动冷却 90s。
5. **不要用 Playwright 起的 Chrome 续跑本脚本** 的 profile 混搭；登录态在
   `~/.xueqiu_scraper_profile`，首次如需登录会在窗口里提示（多数公开作者无需登录）。

## 步骤 3：导出（多来源 DB 时才需要）

当语料来自既有 SQLite（如 xueqiu-scraper 的 `xueqiu_stock.db`）而不是直采时：

```bash
python3 scripts/export_corpus.py <src.db> --out authors/<id>/corpus/posts.jsonl --user-id <uid>
```

同库多作者时务必带 `--user-id` 过滤归属。字段映射与步骤 2 一致（专栏标题并入正文、
id 前缀 `column_articles-`）。规范见 `docs/INGEST.md`。

## 步骤 4：校验

```bash
python3 tools/ingest_check.py --author <id>    # 期望：OK
```

字段完整性、日期格式、id 唯一性全过才继续。JSONL 行格式规范见 `docs/INGEST.md`。

## 步骤 5：蒸馏登记

按 `docs/DISTILL.md` 的**初始蒸馏**流程执行：摸底 → 分批阅读 → 成文
`distilled/knowledge.md` → 登记 `meta.json`（`corpus_cutoff` = 语料最大 `created_at`
日期，`knowledge_version` 起 `1.0.0`，changelog 首条注明来源）。蒸馏守则与提示词模板
都在该文档，勿在此复制。规模大的作者（万条级）可按主题并行分片阅读后合成，
每条结论必须带语料原文引用 + id + 日期。

## 终检

```bash
python3 scripts/author_lint.py <id>            # 期望：OK
python3 scripts/author_lint.py <id> --json     # CI 用
```

检查项：语料过 ingest_check、meta 必填字段/类型、knowledge.md 非空、
`knowledge_version` 与 changelog 末项一致、`corpus_cutoff` ≥ 语料最大日期。

全绿后提交：

```bash
git add authors/<id> && git commit -m "distill: <id> 初始蒸馏"
```
