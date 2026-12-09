#!/usr/bin/env python3
"""把导出的 tools-export.zip 生成一个纯静态工具库站点。

用法：
    python3 build_site.py <导出目录> <输出目录>

导出目录里需要有 manifest.json 和 tools/<id>.html。
输出目录会被创建；已有的 tools/ 与 index.html 会被覆盖，其他文件（如本脚本）保留。
"""
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone, timedelta

TZ = timezone(timedelta(hours=8))

LOGO_HTML = '<img src="logo.webp" alt="三国杀">'

DEFAULT_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/>'
    '<path d="M14 2v5h5"/><path d="m10 12-2 2 2 2"/><path d="m14 12 2 2-2 2"/>'
    "</svg>"
)

TOOL_BACKBAR = (
    '<a id="__tb_backbar" href="../index.html" aria-label="返回工具列表" '
    'style="position:fixed;left:12px;top:calc(10px + env(safe-area-inset-top));'
    "z-index:2147483647;display:inline-flex;align-items:center;gap:4px;"
    "padding:8px 13px;border-radius:999px;background:rgba(24,20,14,.85);"
    "border:1px solid rgba(214,178,96,.55);color:#e9cb7b;text-decoration:none;"
    "-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);"
    "box-shadow:0 3px 12px rgba(0,0,0,.4);-webkit-tap-highlight-color:transparent;"
    "font:600 13px/1 -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;"
    "white-space:nowrap\">"
    "\u2190 返回</a>"
    '<script id="__tb_chrome_js">(function(){var b=document.getElementById(\'__tb_backbar\');'
    "if(!b)return;"
    "function hitTop(){var r=b.getBoundingClientRect(),"
    "w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),n;"
    "while((n=w.nextNode())){var t=(n.textContent||'').trim();if(!t)continue;"
    "if(n.parentElement&&n.parentElement.closest('#__tb_backbar'))continue;"
    "var g=document.createRange();g.selectNodeContents(n);var rs=g.getClientRects();"
    "for(var i=0;i<rs.length;i++){var q=rs[i];"
    "if(q.width<5||q.height<5||q.top>170)continue;"
    "if(!(q.right<r.left||q.left>r.right||q.bottom<r.top||q.top>r.bottom))return true;}}"
    "return false;}"
    "var A='12px',T='calc(10px + env(safe-area-inset-top))',"
    "B='calc(16px + env(safe-area-inset-bottom))';"
    "var spots=[[A,'auto',T,'auto'],['auto',A,T,'auto'],"
    "['auto',A,'auto',B],[A,'auto','auto',B]];"
    "for(var i=0;i<spots.length;i++){"
    "b.style.left=spots[i][0];b.style.right=spots[i][1];"
    "b.style.top=spots[i][2];b.style.bottom=spots[i][3];"
    "if(i>=2||!hitTop())break;}})();</script>"
)


def inject_backbar(data):
    """给工具页注入悬浮返回按钮，从列表点进去后能一键回主界面。

    旧的按钮会先移除再注入，保证脚本改动后能生效；非 UTF-8 内容原样返回。
    """
    if isinstance(data, bytes):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return data
        was_bytes = True
    else:
        text, was_bytes = data, False

    # 先清掉历史注入的按钮，避免样式改动后残留旧版本
    text = re.sub(r'\s*<a id="__tb_backbar".*?</a>', "", text, flags=re.S)
    text = re.sub(r'\s*<script id="__tb_chrome_js">.*?</script>', "", text, flags=re.S)

    idx = text.lower().rfind("</body>")
    if idx == -1:
        text = text + "\n" + TOOL_BACKBAR + "\n"
    else:
        text = text[:idx] + TOOL_BACKBAR + "\n" + text[idx:]

    if was_bytes:
        try:
            return text.encode("utf-8")
        except UnicodeEncodeError:
            return data
    return text


SITE_URL = "https://huoshullll.github.io/sanguosha-toolbox"

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#2e1f14">
<title>三国杀武将工具库｜武将技能与状态记录工具</title>
<meta name="description" content="三国杀武将辅助工具集合，覆盖 OL、十周年、手杀、线下等版本的武将技能池、手牌记录、体力记录等工具，无需安装，手机和电脑打开即用。">
<meta name="robots" content="index,follow">
<link rel="canonical" href="https://huoshullll.github.io/sanguosha-toolbox/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="三国杀武将工具库">
<meta property="og:title" content="三国杀武将工具库｜武将技能与状态记录工具">
<meta property="og:description" content="三国杀武将辅助工具集合，覆盖 OL、十周年、手杀、线下等版本，无需安装，打开即用。">
<meta property="og:url" content="https://huoshullll.github.io/sanguosha-toolbox/">
<meta property="og:image" content="https://huoshullll.github.io/sanguosha-toolbox/logo.webp">
<meta name="twitter:card" content="summary">
<style>
*{{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
html{{-webkit-text-size-adjust:100%}}
body{{
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  background:#2e1f14;
  background-image:radial-gradient(120% 60% at 50% 0%,#4a331e 0%,#2e1f14 55%,#241708 100%);
  background-attachment:fixed;
  color:#f7efe3;
  min-height:100vh;
}}
.wrap{{max-width:720px;margin:0 auto;padding:0 16px calc(32px + env(safe-area-inset-bottom))}}

/* 顶栏 */
.top{{
  position:sticky;top:0;z-index:20;
  display:flex;align-items:center;gap:12px;
  padding:calc(14px + env(safe-area-inset-top)) 0 12px;
  background:linear-gradient(#2e1f14 70%,rgba(46,31,20,0));
}}
.logo{{
  width:48px;height:48px;flex:0 0 48px;border-radius:12px;overflow:hidden;
  border:1px solid rgba(214,178,96,.45);
  box-shadow:0 2px 10px rgba(0,0,0,.35);
}}
.logo img{{width:100%;height:100%;object-fit:cover;display:block}}
.titles{{flex:1;min-width:0}}
h1{{font-size:22px;font-weight:700;letter-spacing:.5px;line-height:1.2;color:#e8c88a}}
.sub{{font-size:12px;color:#b48b63;margin-top:3px;letter-spacing:.3px}}

/* 搜索 */
.search{{
  position:relative;display:flex;align-items:center;gap:8px;
  margin:4px 0 16px;
  background:rgba(247,239,227,.07);
  border:1px solid rgba(180,139,99,.28);
  border-radius:12px;padding:0 12px;height:42px;
  transition:border-color .18s,background .18s;
}}
.search:focus-within{{border-color:rgba(212,168,75,.7);background:rgba(247,239,227,.1)}}
.search svg{{width:17px;height:17px;color:#b48b63;flex:0 0 17px}}
.search input{{
  flex:1;min-width:0;background:none;border:0;outline:0;
  color:#f7efe3;font-size:14px;font-family:inherit;
}}
.search input::-webkit-search-cancel-button{{display:none}}
.search input::placeholder{{color:rgba(180,139,99,.75)}}
.clear{{
  border:0;background:rgba(180,139,99,.2);color:#e8d7bf;
  width:20px;height:20px;border-radius:50%;font-size:13px;line-height:1;
  display:none;align-items:center;justify-content:center;cursor:pointer;padding:0;
}}
.clear.on{{display:flex}}

/* 卡片 */
.list{{display:flex;flex-direction:column;gap:18px}}
.card{{
  display:flex;gap:12px;
  background:#f7efe3;border-radius:18px;
  padding:14px;
  text-decoration:none;color:inherit;
  box-shadow:0 4px 14px rgba(0,0,0,.18);
  border:1px solid rgba(180,139,99,.18);
  transition:transform .12s,box-shadow .12s;
}}
.card:active{{transform:scale(.985);box-shadow:0 2px 8px rgba(0,0,0,.22)}}
.ico{{
  width:40px;height:40px;flex:0 0 40px;border-radius:8px;
  background:linear-gradient(145deg,#e8bf62,#c1922f);
  display:flex;align-items:center;justify-content:center;
  color:#3a2712;
}}
.ico svg{{width:20px;height:20px}}
.ico img{{width:100%;height:100%;object-fit:cover;border-radius:9px;display:block}}
.body{{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}}
.name{{font-size:16px;font-weight:600;color:#3f2e21;line-height:1.3}}
.desc{{font-size:13px;color:#8a6f52;line-height:1.35;word-break:break-word}}
.meta{{
  display:flex;align-items:center;justify-content:space-between;gap:8px;
  margin-top:9px;
}}
.time{{font-size:10px;color:#a8917a;display:flex;align-items:center;gap:4px;white-space:nowrap;overflow:hidden}}
.time svg{{width:10px;height:10px;flex:0 0 10px;opacity:.8}}
.acts{{display:flex;align-items:center;gap:8px;flex:0 0 auto}}
.act{{
  border:0;background:transparent;padding:7px;border-radius:8px;
  color:#b48b63;cursor:pointer;display:flex;align-items:center;justify-content:center;
}}
.act:hover{{background:rgba(180,139,99,.14);color:#9a6f34}}
.act svg{{width:17px;height:17px}}

/* 空态 / 页脚 */
.empty{{display:none;text-align:center;padding:56px 16px;color:#b48b63;font-size:14px}}
.empty.on{{display:block}}
.empty p{{margin-bottom:14px}}
.empty button{{
  border:1px solid rgba(180,139,99,.5);background:none;color:#e8d7bf;
  padding:8px 18px;border-radius:9px;font-size:13px;font-family:inherit;cursor:pointer;
}}

@media (min-width:640px){{
  h1{{font-size:21px}}
  .list{{gap:14px}}
}}

/* 桌面：双列，卡片不再被拉得过宽 */
@media (min-width:760px){{
  .wrap{{max-width:1520px;padding-left:24px;padding-right:24px}}
  .list{{
    display:grid;
    grid-template-columns:repeat(auto-fill,minmax(280px,1fr));
    gap:16px;
  }}
  .tlabel{{display:none}}
  .acts{{gap:6px}}
  .act{{padding:5px}}
  .act svg{{width:15px;height:15px}}
}}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="logo">{logo_icon}</div>
    <div class="titles">
      <h1>三国杀武将工具库</h1>
      <div class="sub">共 {count} 个工具 · 点击即开</div>
    </div>
  </header>

  <div class="search">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
    <input id="q" type="search" placeholder="搜索武将 / 版本" autocomplete="off" enterkeyhint="search">
    <button class="clear" id="clear" aria-label="清空">×</button>
  </div>

  <main class="list" id="list"></main>
  <div class="empty" id="empty"><p>没有找到匹配的工具</p><button id="reset">显示全部</button></div>
</div>

<script>
const TOOLS = {tools_json};
const ICON = {icon_json};

const list = document.getElementById('list');
const q = document.getElementById('q');
const clearBtn = document.getElementById('clear');
const emptyBox = document.getElementById('empty');

const collator = new Intl.Collator('zh-Hans-CN', {{ numeric: true, sensitivity: 'base' }});

const sorted = TOOLS.slice().sort(function (a, b) {{
  const byName = collator.compare(a.name || '', b.name || '');
  if (byName !== 0) return byName;
  return collator.compare(a.description || '', b.description || '');
}});

const clock = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
const arrow = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v12"/><path d="m6 11 6 6 6-6"/><path d="M5 20h14"/></svg>';
const play = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6.2v11.6L19 12z"/></svg>';

function card(t) {{
  const a = document.createElement('a');
  a.className = 'card';
  a.href = 'tools/' + t.slug + '.html';

  const ico = document.createElement('div');
  ico.className = 'ico';
  ico.innerHTML = t.icon ? '<img loading="lazy" alt="" src="' + t.icon + '">' : ICON;

  const body = document.createElement('div');
  body.className = 'body';

  const name = document.createElement('div');
  name.className = 'name';
  name.textContent = t.name;

  const meta = document.createElement('div');
  meta.className = 'meta';

  const time = document.createElement('span');
  time.className = 'time';
  time.innerHTML = clock + '<span class="tlabel">最后更新 </span><span class="tval">' + t.updated + '</span>';

  const acts = document.createElement('span');
  acts.className = 'acts';

  const useBtn = document.createElement('button');
  useBtn.className = 'act';
  useBtn.type = 'button';
  useBtn.title = '使用';
  useBtn.setAttribute('aria-label', '使用');
  useBtn.innerHTML = play;
  useBtn.addEventListener('click', function (e) {{
    e.preventDefault();
    e.stopPropagation();
    location.href = a.href;
  }});
  acts.appendChild(useBtn);

  const dl = document.createElement('button');
  dl.className = 'act';
  dl.type = 'button';
  dl.title = '下载 HTML';
  dl.setAttribute('aria-label', '下载 HTML');
  dl.innerHTML = arrow;
  dl.addEventListener('click', function (e) {{
    e.preventDefault();
    e.stopPropagation();
    const link = document.createElement('a');
    link.href = a.href;
    link.download = t.name + '.html';
    document.body.appendChild(link);
    link.click();
    link.remove();
  }});

  acts.appendChild(dl);
  meta.appendChild(time);
  meta.appendChild(acts);
  body.appendChild(name);
  if (t.description) {{
    const desc = document.createElement('div');
    desc.className = 'desc';
    desc.textContent = t.description;
    body.appendChild(desc);
  }}
  body.appendChild(meta);
  a.appendChild(ico);
  a.appendChild(body);
  return a;
}}

function render(items) {{
  list.innerHTML = '';
  const frag = document.createDocumentFragment();
  items.forEach(function (t) {{ frag.appendChild(card(t)); }});
  list.appendChild(frag);
  emptyBox.classList.toggle('on', items.length === 0);
}}

function filter() {{
  const kw = q.value.trim().toLowerCase();
  clearBtn.classList.toggle('on', kw.length > 0);
  if (!kw) return render(sorted);
  render(sorted.filter(function (t) {{
    return (t.name + ' ' + t.description).toLowerCase().indexOf(kw) !== -1;
  }}));
}}

q.addEventListener('input', filter);
clearBtn.addEventListener('click', function () {{
  q.value = '';
  filter();
  q.focus();
}});
document.getElementById('reset').addEventListener('click', function () {{
  q.value = '';
  filter();
}});

render(sorted);
</script>
</body>
</html>
"""


def fmt_time(iso):
    if not iso:
        return "未知"
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ)
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return iso


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "tools-export"
    out = sys.argv[2] if len(sys.argv) > 2 else "site"
    icon_src = sys.argv[3] if len(sys.argv) > 3 else ""

    manifest = json.load(open(os.path.join(src, "manifest.json"), encoding="utf-8"))

    # 可选：图标包（icon-manifest.json + icons/<id>.webp）
    icon_map = {}
    if icon_src:
        icon_manifest_path = os.path.join(icon_src, "icon-manifest.json")
        if os.path.exists(icon_manifest_path):
            for it in json.load(open(icon_manifest_path, encoding="utf-8")):
                icon_map[it["id"]] = os.path.join(icon_src, it["iconFile"])

    out = os.path.abspath(out)
    tools_dir = os.path.join(out, "tools")
    icons_dir = os.path.join(out, "icons")
    os.makedirs(tools_dir, exist_ok=True)
    if icon_map:
        os.makedirs(icons_dir, exist_ok=True)
    for d in (tools_dir, icons_dir):
        if os.path.isdir(d):
            for name in os.listdir(d):
                os.remove(os.path.join(d, name))

    rows = []
    skipped = []
    for item in manifest:
        path = os.path.join(src, item["file"])
        if not os.path.exists(path):
            skipped.append((item["name"], "文件缺失"))
            continue
        size = os.path.getsize(path)
        if size < 200:
            skipped.append((item["name"], f"内容过短 {size}B"))
            continue
        slug = item["id"][:8]
        with open(path, "rb") as f:
            raw = f.read()
        with open(os.path.join(tools_dir, slug + ".html"), "wb") as f:
            f.write(inject_backbar(raw))

        icon_url = ""
        icon_file = icon_map.get(item["id"])
        if icon_file and os.path.exists(icon_file):
            ext = os.path.splitext(icon_file)[1].lower() or ".webp"
            shutil.copyfile(icon_file, os.path.join(icons_dir, slug + ext))
            icon_url = f"icons/{slug}{ext}"

        rows.append({
            "slug": slug,
            "name": item["name"],
            "description": item.get("description") or "",
            "updated": fmt_time(item.get("updatedAt")),
            "icon": icon_url,
        })

    html = PAGE.format(
        logo_icon=LOGO_HTML,
        count=len(rows),
        tools_json=json.dumps(rows, ensure_ascii=False, indent=0).replace("</", "<\\/"),
        icon_json=json.dumps(DEFAULT_ICON).replace("</", "<\\/"),
    )
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    open(os.path.join(out, ".nojekyll"), "w").close()

    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as f:
        f.write(
            "# 三国杀武将工具库\n\n"
            "新月杀 / 三国杀武将辅助工具合集，纯静态站点，点击即开，无需登录。\n\n"
            "- 在线访问：https://huoshullll.github.io/sanguosha-toolbox/\n"
            f"- 工具数量：{len(rows)}\n\n"
            "## 结构\n\n"
            "```\n"
            "index.html        首页（搜索 / 排序 / 打开 / 下载）\n"
            "tools/<id>.html   每个工具的原始 HTML\n"
            "build_site.py     从导出包重新生成站点\n"
            "```\n\n"
            "## 更新工具\n\n"
            "把新的 HTML 放进 `tools/`，并在 `index.html` 里对应修改条目的 "
            "`name` / `description` / `updated`；或从妙搭应用重新导出后跑一遍 "
            "`build_site.py`。\n"
        )

    print(f"生成完成：{out}")
    print(f"工具数：{len(rows)}")
    if skipped:
        print("跳过：")
        for n, r in skipped:
            print(f"  - {n}: {r}")


if __name__ == "__main__":
    main()
