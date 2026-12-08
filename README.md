# 三国杀武将工具库

新月杀 / 三国杀武将辅助工具合集，纯静态站点，点击即开，无需登录。

- 在线访问：https://huoshullll.github.io/sanguosha-toolbox/
- 工具数量：以首页为准（随妙搭同步变化）
- 数据来源：妙搭应用（app_17ehrp3f954），这里只是镜像

## 结构

```
index.html                  首页（搜索 / 拼音排序 / 打开 / 下载）
tools/<id前8位>.html         每个工具的 HTML（自动注入左上角返回按钮）
icons/<id前8位>.webp         工具图标
build_site.py               从导出包生成站点
scripts/sync.py             从妙搭拉数据并重建
.github/workflows/sync.yml  定时自动同步
```

## 自动同步

GitHub Actions 每 6 小时（UTC 00:17 / 06:17 / 12:17 / 18:17）跑一次 `scripts/sync.py`：

1. 访问妙搭首页取 CSRF token，带 `x-suda-csrf-token` 请求头调 `/api/tools` 拿全部记录
2. 逐条拉正文和图标；正文小于 200 字节跳过，网络失败重试 3 次，仍失败沿用旧文件
3. 与仓库现有文件做字节比对，一致就不写盘
4. 妙搭里已删除的工具同步删除
5. 重建 `index.html`，有变更才提交推送

**注意**：GitHub 对公共仓库的定时任务有节流，实际触发常比设定时间晚几小时，这是平台行为，无法通过缩短间隔解决。

需要立刻生效时，手动触发：

```
gh workflow run sync.yml -R huoshullll/sanguosha-toolbox
```

或在网页上打开 Actions →「同步妙搭 → GitHub Pages」→ Run workflow。

## 手动重建

```
python3 scripts/sync.py                       # 从妙搭拉取并重建
python3 build_site.py <导出目录> <输出目录>     # 从导出的 zip 解压目录重建
```

## 功能边界

上传 / 编辑 / 更新 / 删除需要后端数据库，GitHub Pages 纯静态无法实现。GitHub 版定位为只读镜像供外部访问，日常管理仍在妙搭应用里进行。