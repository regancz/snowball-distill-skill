#!/usr/bin/env python3
"""雪球作者语料采集 → 标准 JSONL（docs/INGEST.md 规范）。

原生 Chrome（无自动化标记，WAF 验证可正常通过）+ CDP 直连翻页：
起 Chrome 打开作者主页 → 用户在窗口里完成登录/验证（仅首次）→
CDP 在页面上下文逐页抓 user_timeline API → id 去重、断点续跑、按时间排序
落盘 `authors/<作者id>/corpus/posts.jsonl`。

数据获取与 yixiu 语料同源（雪球 user_timeline 公开接口），字段映射与
scripts/export_corpus.py 一致（id 前缀 user_posts-）。

用法：
    python3 scripts/scrape_xueqiu_corpus.py --user-id 1247347556 --author slowisquick
    python3 scripts/scrape_xueqiu_corpus.py --user-id ... --author ... --max-pages 5  # 试跑

注意：不要用 Playwright/Selenium 驱动 —— 自动化标记会被雪球 WAF 拦下，
验证永远失败。本脚本用裸 Chrome + CDP，页面指纹与手动打开一致。
"""

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import corpus  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEBUG_PORT = 9222
PAGE_COUNT = 20

FETCH_JS = """
async ({uid, page, count}) => {
  // 必须用相对路径：页面在 www.xueqiu.com，写死 https://xueqiu.com 会跨源被拒
  const url = `/v4/statuses/user_timeline.json?user_id=${uid}&page=${page}&count=${count}`;
  const r = await fetch(url, {
    headers: {'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json'},
    credentials: 'same-origin',
  });
  return {status: r.status, body: await r.text()};
}
"""

# WAF 限流时 fetch 只会拿到混淆的挑战 HTML（JS 不执行、cookie 设不上）。
# 用 iframe 加载 API URL，让挑战脚本在文档上下文里跑完 → cookie 落地 → fetch 复活。
SOLVE_WAF_JS = """
async ({uid}) => {
  return await new Promise(resolve => {
    const f = document.createElement('iframe');
    f.style.display = 'none';
    let done = false;
    const finish = (v) => { if (!done) { done = true; try { f.remove(); } catch(e) {} resolve(v); } };
    f.onload = () => setTimeout(() => finish('ok'), 3000);
    f.onerror = () => finish('error');
    f.src = `/v4/statuses/user_timeline.json?user_id=${uid}&page=1&count=1`;
    document.body.appendChild(f);
    setTimeout(() => finish('timeout'), 10000);
  });
}
"""


class CDP:
    """极简 CDP 客户端：只用 Runtime.evaluate，不启用自动化模式。"""

    def __init__(self, ws_url: str):
        import websocket

        self.ws = websocket.create_connection(ws_url, timeout=60)
        self._id = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method}: {msg['error']}")
                return msg.get("result", {})

    def eval_js(self, expr: str, arg: dict | None = None) -> dict:
        """页面上下文求值（支持 async/await），返回 JSON 值。"""
        if arg is not None:
            expr = f"(async () => {{ const arg = {json.dumps(arg)}; return await ({expr})(arg); }})()"
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expr,
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        if result.get("exceptionDetails"):
            raise RuntimeError(result["exceptionDetails"].get("text", "JS 异常"))
        return (result.get("result") or {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def wait_for_cdp_target(timeout: float = 60) -> str:
    """轮询 Chrome 调试端口，返回 webSocketDebuggerUrl（优先雪球页面 target）。"""
    deadline = time.time() + timeout
    fallback = ""
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{DEBUG_PORT}/json/list", timeout=3) as resp:
                targets = json.loads(resp.read())
            for t in targets:
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    if "xueqiu.com" in (t.get("url") or ""):
                        return t["webSocketDebuggerUrl"]
                    if not fallback:
                        fallback = t["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.5)
    if fallback:
        return fallback
    raise RuntimeError(f"CDP 端口 {DEBUG_PORT} 无页面 target（Chrome 启动失败？）")


def parse_status(raw: dict) -> dict:
    """一条 API status → INGEST 标准记录（与 export_corpus.py 的映射一致）。"""
    created_ms = raw.get("created_at", 0)
    created = (
        datetime.fromtimestamp(created_ms / 1000).strftime("%Y-%m-%d %H:%M:%S")
        if created_ms
        else ""
    )
    return {
        "id": f"user_posts-{raw.get('id')}",
        "created_at": created,
        "text": raw.get("text") or raw.get("description") or "",
        "source": "post",
    }


def load_existing(path: Path) -> dict:
    records = {}
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and rec.get("id"):
            records[rec["id"]] = rec
    return records


def write_corpus(path: Path, records: dict) -> None:
    ordered = sorted(
        records.values(), key=lambda r: (r.get("created_at") or "￿", r["id"])
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        for rec in ordered:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")


def fetch_page(cdp: CDP, user_id: str, page_no: int) -> dict:
    return cdp.eval_js(FETCH_JS, {"uid": user_id, "page": page_no, "count": PAGE_COUNT}) or {}


def solve_waf(cdp: CDP, user_id: str) -> None:
    """触发 WAF 挑战脚本在 iframe 里执行，恢复后续请求。"""
    try:
        cdp.eval_js(SOLVE_WAF_JS, {"uid": user_id})
    except Exception:
        pass
    time.sleep(1.5)


def is_challenge(body: str) -> bool:
    body = (body or "").strip()
    return bool(body) and not body.startswith("{")


def load_state(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(path: Path, next_page: int, max_page: int) -> None:
    path.write_text(
        json.dumps({"next_page": next_page, "max_page": max_page}), encoding="utf-8"
    )


def api_ready(cdp: CDP, user_id: str) -> tuple:
    try:
        resp = fetch_page(cdp, user_id, 1)
    except Exception as exc:
        return False, f"请求异常: {exc}"
    body = (resp.get("body") or "").strip()
    if resp.get("status") == 200 and body.startswith("{"):
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return False, "响应不是合法 JSON"
        if data.get("error_description") or data.get("error_code"):
            desc = data.get("error_description") or str(data.get("error_code"))
            return False, f"接口报错: {desc}"
        return True, "ok"
    if is_challenge(body):
        solve_waf(cdp, user_id)
        return False, "WAF 挑战 → 已用 iframe 过验证"
    return False, f"HTTP {resp.get('status')}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", required=True, help="雪球用户 ID（如 1247347556）")
    parser.add_argument("--author", required=True, help="authors/ 下的作者 id")
    parser.add_argument("--max-pages", type=int, default=0, help="最多抓取页数（0 = 不限）")
    parser.add_argument("--out", default="", help="输出 JSONL 路径（默认 authors/<author>/corpus/posts.jsonl）")
    parser.add_argument("--profile", default=str(Path.home() / ".xueqiu_scraper_profile"),
                        help="Chrome 持久化 profile 目录（登录态存这里）")
    parser.add_argument("--login-timeout", type=int, default=900, help="等待登录/验证的秒数上限")
    args = parser.parse_args()

    repo_root = corpus.find_repo_root()
    out_path = Path(args.out) if args.out else repo_root / "authors" / args.author / "corpus" / "posts.jsonl"
    records = load_existing(out_path)
    print(f"[1/3] {'断点续跑：已有 %d 条' % len(records) if records else '全新采集'} → {out_path}")

    print(f"[2/3] 启动原生 Chrome（profile: {args.profile}）…")
    chrome_proc = subprocess.Popen(
        [
            CHROME,
            f"--user-data-dir={args.profile}",
            "--ignore-certificate-errors",
            f"--remote-debugging-port={DEBUG_PORT}",
            "--no-first-run",
            "--no-default-browser-check",
            f"https://xueqiu.com/u/{args.user_id}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp = None
    try:
        ws_url = wait_for_cdp_target()
        cdp = CDP(ws_url)
        print("    CDP 已连接")

        # 确保 target 停在雪球页（about:blank / chrome:// 上 fetch 会被浏览器拒绝）
        try:
            cdp.call("Page.navigate", {"url": f"https://xueqiu.com/u/{args.user_id}"})
            time.sleep(2)
        except Exception as exc:
            print(f"    导航到用户页失败（继续尝试）: {exc}")

        deadline = time.time() + args.login_timeout
        prompted = False
        last_status = ""
        while time.time() < deadline:
            ok, detail = api_ready(cdp, args.user_id)
            if ok:
                print("    接口已就绪")
                break
            if detail != last_status:
                print(f"    等待就绪：{detail}")
                last_status = detail
            if not prompted and ("登录" in detail or "WAF" in detail or "验证" in detail):
                print("\n    ⚠️  请在弹出的 Chrome 窗口里完成验证 / 登录雪球（只需这一次）…\n")
                prompted = True
            time.sleep(3)
        else:
            print(f"错误: 等待就绪超时（{args.login_timeout}s）: {detail}", file=sys.stderr)
            return 2

        print("[3/3] 抓取中…")
        state_path = out_path.parent / f".scrape_state_{args.user_id}.json"
        state = load_state(state_path)
        page_no = int(state.get("next_page") or 1)
        if page_no > 1:
            print(f"    断点续传：从第 {page_no} 页起（翻页请求额度只花在新页上）")
        added, retries, waf_hits, rate_hits = 0, 0, 0, 0
        max_page, total_hint, ok = 0, 0, False
        while True:
            if args.max_pages and page_no > args.max_pages:
                print(f"    达到 --max-pages={args.max_pages}，停止")
                ok = True
                break
            resp = fetch_page(cdp, args.user_id, page_no)
            body = (resp.get("body") or "").strip()

            # WAF 挑战页（HTML/空）→ iframe 过验证后重试本页，不计入硬失败
            if is_challenge(body):
                waf_hits += 1
                if waf_hits > 60:
                    print(f"错误: WAF 挑战重试超限，进度已保存（{len(records)} 条），可重跑续传", file=sys.stderr)
                    break
                print(f"    第 {page_no} 页撞 WAF 挑战，过验证后重试（{waf_hits}）…")
                solve_waf(cdp, args.user_id)
                continue

            try:
                data = json.loads(body or "{}")
            except json.JSONDecodeError as exc:
                retries += 1
                if retries > 5:
                    print(f"错误: 响应解析连续失败，进度已保存（{len(records)} 条）: {exc}", file=sys.stderr)
                    break
                print(f"    第 {page_no} 页响应异常（{exc}），{retries}/5 重试…")
                time.sleep(3 * retries)
                continue

            if data.get("error_code") or data.get("error_description"):
                desc = str(data.get("error_description") or data.get("error_code"))
                # 限流类错误是时间窗冷却，短重试没用 —— 等 90s 起步再续
                if "频繁" in desc or str(data.get("error_code")) == "110017":
                    rate_hits += 1
                    if rate_hits > 20:
                        print(f"错误: 限流冷却重试超限，进度已保存（{len(records)} 条），稍后重跑可续传", file=sys.stderr)
                        break
                    wait_s = 90
                    print(f"    第 {page_no} 页限流（{desc}），冷却 {wait_s}s 后续传（{rate_hits}/20）…")
                    time.sleep(wait_s)
                    continue
                retries += 1
                if retries > 5:
                    print(f"错误: 接口持续报错，进度已保存（{len(records)} 条）: {data}", file=sys.stderr)
                    break
                print(f"    第 {page_no} 页接口报错（{desc}），{retries}/5 重试…")
                time.sleep(3 * retries)
                continue

            statuses = data.get("statuses") or []
            # 翻页信封是 page/maxPage/total（没有 next_page 字段）
            max_page = data.get("maxPage") or max_page
            total_hint = data.get("total") or total_hint
            new_on_page = 0
            for raw in statuses:
                rec = parse_status(raw)
                if rec["text"] and rec["id"] not in records:
                    records[rec["id"]] = rec
                    new_on_page += 1
            added += new_on_page
            retries = 0
            save_state(state_path, page_no + 1, max_page)

            if page_no % 25 == 0 or not statuses:
                write_corpus(out_path, records)
            if page_no % 50 == 0 or page_no == 1 or not statuses:
                first = min((r["created_at"] for r in records.values() if r.get("created_at")), default="?")
                last = max((r["created_at"] for r in records.values() if r.get("created_at")), default="?")
                print(f"    第 {page_no}/{max_page or '?'} 页 +{new_on_page}（累计 {len(records)}，{first} → {last}）")

            if not statuses or (max_page and page_no >= max_page):
                print(f"    到底了（共 {max_page} 页 / 接口报 {total_hint} 条）")
                ok = True
                break
            page_no += 1
            time.sleep(1.2)

        # 全量到手后回扫前几页：抓取期间作者新发的帖补进来
        if ok and not args.max_pages:
            print("    回扫前 3 页补新…")
            for p in range(1, 4):
                try:
                    resp = fetch_page(cdp, args.user_id, p)
                    data = json.loads((resp.get("body") or "").strip() or "{}")
                    for raw in data.get("statuses") or []:
                        rec = parse_status(raw)
                        if rec["text"] and rec["id"] not in records:
                            records[rec["id"]] = rec
                except Exception:
                    pass
                time.sleep(1)
            state_path.unlink(missing_ok=True)
        write_corpus(out_path, records)
    finally:
        if cdp:
            cdp.close()
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            chrome_proc.kill()

    total = len(records)
    dates = sorted(r["created_at"] for r in records.values() if r.get("created_at"))
    span = f"{dates[0][:10]} → {dates[-1][:10]}" if dates else "无日期"
    head = "✅ 完成" if ok else "⚠️ 未跑完（进度已保存，重跑可续传）"
    print(f"\n{head}：{total} 条（本次新增 {added}）→ {out_path}")
    print(f"   时间跨度: {span}")
    print(f"下一步: python3 tools/ingest_check.py --author {args.author}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
