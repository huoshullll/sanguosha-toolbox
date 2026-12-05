# 三国杀武将工具库

新月杀 / 三国杀武将辅助工具合集，纯静态站点，点击即开，无需登录。

- 在线访问：https://huoshullll.github.io/sanguosha-toolbox/
- 工具数量：29

## 结构

```
index.html        首页（搜索 / 排序 / 打开 / 下载）
tools/<id>.html   每个工具的原始 HTML
build_site.py     从导出包重新生成站点
```

## 更新工具

把新的 HTML 放进 `tools/`，并在 `index.html` 里对应修改条目的 `name` / `description` / `updated`；或从妙搭应用重新导出后跑一遍 `build_site.py`。
