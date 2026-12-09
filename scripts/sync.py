#!/usr/bin/env python3
"""从妙搭应用拉取全部工具数据，重建静态站点。

妙搭应用的读接口是匿名可访问的，但要求带上 CSRF token：
先用首页响应里的 cookie 取 suda-csrf-token，之后放进 x-suda-csrf-token 请求头。

用法：
    python3 scripts/sync.py            # 输出到仓库根目录
    MIAODA_BASE=... python3 scripts/sync.py

只用标准库，GitHub Actions 和本地都能直接跑。
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from build_site import (  # noqa: E402
    DEFAULT_ICON,
    LOGO_HTML,
    PAGE,
    SITE_URL,
    TZ,
    fmt_time,
    inject_backbar,
)

BASE = os.environ.get(
    "MIAODA_BASE",
    "https://4m3het1v67u2z.doubaoapps.com/app/app_17ehrp3f954",
).rstrip("/")
UA = "Mozilla/5.0 (compatible; sanguosha-toolbox-sync/1.0)"
MIN_HTML_BYTES = 200


class Session:
    def __init__(self):
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.token = None

    def _headers(self, referer=False):
        h = {"User-Agent": UA}
        if self.token:
            h["x-suda-csrf-token"] = self.token
        if referer:
            h["Referer"] = BASE + "/"
        return h

    def open(self, url, referer=False, timeout=60):
        req = urllib.request.Request(url, headers=self._headers(referer))
        return self.opener.open(req, timeout=timeout)

    def bootstrap(self):
        self.open(BASE + "/").read()
        for c in self.jar:
            if c.name == "suda-csrf-token":
                self.token = c.value
                break
        if not self.token:
            raise SystemExit("拿不到 suda-csrf-token，接口可能改版了")

    def json(self, path):
        with self.open(BASE + path, referer=True) as r:
            return json.loads(r.read().decode("utf-8"))

    def bytes(self, url, referer=False):
        with self.open(url, referer=referer) as r:
            return r.status, r.read()


def fetch_with_retry(fn, attempts=3, delays=(2, 5), min_bytes=0):
    """妙搭接口偶发超时/断连，重试几次再放弃，避免把可用内容误判成缺失。"""
    last = (0, b"")
    for i in range(attempts):
        try:
            st, body = fn()
            if st == 200 and len(body) >= min_bytes:
                return st, body
            last = (st, body)
        except urllib.error.HTTPError as e:
            last = (e.code, b"")
        except Exception:
            last = (0, b"")
        if i < attempts - 1:
            time.sleep(delays[min(i, len(delays) - 1)])
    return last


def write_if_changed(path, data, changed):
    """有变化才落盘，避免制造无意义的提交。"""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if os.path.exists(path):
        with open(path, "rb") as f:
            if f.read() == data:
                return False
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    changed.append(os.path.relpath(path, ROOT))
    return True


def write_sitemap(rows, changed):
    """每次同步重建 sitemap：首页 + 全部工具页。"""
    base = SITE_URL + "/"
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        f"  <url><loc>{base}</loc><lastmod>{today}</lastmod>"
        f"<changefreq>weekly</changefreq><priority>1.0</priority></url>",
    ]
    for r in sorted(rows, key=lambda x: x["slug"]):
        lastmod = (r.get("updated") or "")[:10] or today
        lines.append(
            f'  <url><loc>{base}tools/{r["slug"]}.html</loc><lastmod>{lastmod}</lastmod>'
            f"<changefreq>monthly</changefreq><priority>0.8</priority></url>"
        )
    lines.append("</urlset>")
    write_if_changed(os.path.join(ROOT, "sitemap.xml"), "\n".join(lines) + "\n", changed)


def write_robots(changed):
    txt = (
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n"
    )
    write_if_changed(os.path.join(ROOT, "robots.txt"), txt, changed)


def main():
    s = Session()
    s.bootstrap()

    items = s.json("/api/tools").get("items", [])
    print(f"接口返回 {len(items)} 条记录")

    tools_dir = os.path.join(ROOT, "tools")
    icons_dir = os.path.join(ROOT, "icons")
    os.makedirs(tools_dir, exist_ok=True)
    os.makedirs(icons_dir, exist_ok=True)

    changed = []
    rows = []
    keep_tools = set()
    keep_icons = set()
    failed = []

    for it in items:
        tid = it["id"]
        slug = tid[:8]
        html_path = os.path.join(tools_dir, slug + ".html")

        # 1) HTML 正文
        status, body = fetch_with_retry(
            lambda: s.bytes(f"{BASE}/api/tools/{tid}/content")
        )

        if status == 200 and len(body) >= MIN_HTML_BYTES:
            write_if_changed(html_path, inject_backbar(body), changed)
        elif os.path.exists(html_path):
            # 拉取失败但本地有旧文件：保留旧文件，仍收录
            failed.append((it["name"], f"内容拉取失败({status})，沿用旧文件"))
        else:
            failed.append((it["name"], f"内容为空({status}, {len(body)}B)，已跳过"))
            continue

        keep_tools.add(slug + ".html")

        # 2) 图标
        icon_url = ""
        icon_url_signed = it.get("iconUrl") or ""
        if icon_url_signed:
            ext = os.path.splitext(it.get("iconFilePath") or ".webp")[1].lower() or ".webp"
            icon_path = os.path.join(icons_dir, slug + ext)
            st, ib = fetch_with_retry(lambda: s.bytes(icon_url_signed), min_bytes=1)
            if st == 200 and ib:
                write_if_changed(icon_path, ib, changed)
            if os.path.exists(icon_path):
                keep_icons.add(slug + ext)
                icon_url = f"icons/{slug}{ext}"

        rows.append({
            "slug": slug,
            "name": it["name"],
            "description": it.get("description") or "",
            "updated": fmt_time(it.get("updatedAt")),
            "icon": icon_url,
        })

    # 3) 清掉妙搭里已经删除的工具
    for f in os.listdir(tools_dir):
        if f not in keep_tools:
            os.remove(os.path.join(tools_dir, f))
            changed.append(f"tools/{f} (删除)")
    for f in os.listdir(icons_dir):
        if f not in keep_icons:
            os.remove(os.path.join(icons_dir, f))
            changed.append(f"icons/{f} (删除)")

    # 4) 首页
    html = PAGE.format(
        logo_icon=LOGO_HTML,
        count=len(rows),
        tools_json=json.dumps(rows, ensure_ascii=False, indent=0).replace("</", "<\\/"),
        icon_json=json.dumps(DEFAULT_ICON).replace("</", "<\\/"),
    )
    write_if_changed(os.path.join(ROOT, "index.html"), html, changed)
    write_sitemap(rows, changed)
    write_robots(changed)

    print(f"收录 {len(rows)} 个工具")
    if failed:
        print("需要注意：")
        for n, r in failed:
            print(f"  - {n}: {r}")
    print(f"变更文件 {len(changed)} 个")
    for c in changed[:10]:
        print(f"  * {c}")
    if len(changed) > 10:
        print(f"  ... 另有 {len(changed) - 10} 个")

    # 输出给 Actions 用
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")
            f.write(f"count={len(rows)}\n")


if __name__ == "__main__":
    main()
