# 全球大事（网页版）

仿交易看板的做法：GitHub Actions 定时抓公开新闻 RSS，生成 `news.json`，
GitHub Pages 公开网页展示，不登录也能看，手机电脑都能打开。

## 文件

- `news.py` — 抓 RSS、去重、关键词分类（政治军事/经济金融/科技/社会/灾害天气）
  与重要性判定（突发/重大/重要/一般），输出 `news.json`（最多60条）。
  全部源失败时保留旧 `news.json`，不覆盖为空。
- `index.html` — 深色页面：分类页签、重要性徽标、点击跳原文，
  顶部显示更新时间与下次更新，页面每10分钟自动查新数据。
- `news.json` — 最新一期新闻数据（由脚本生成）。
- `news-workflow.yml` — 定时任务定义，每2小时跑一次并部署 Pages。

## 新闻源（公开 RSS）

- BBC中文 https://feeds.bbci.co.uk/zhongwen/simp/rss.xml
- BBC国际 https://feeds.bbci.co.uk/news/world/rss.xml
- 德国之声中文 https://rss.dw.com/rdf/rss-chi-all
- 中新网即时 https://www.chinanews.com.cn/rss/scroll-news.xml

分类与重要性为关键词自动判定，仅供参考；新闻内容以原文为准。

## 部署步骤（仓库建好后）

1. 把本目录文件推到新仓库根目录。
2. 把 `news-workflow.yml` 移到仓库的 `.github/workflows/news.yml`
   （GitHub App 不能写 workflow 文件，这一步需在网页端完成）。
3. 仓库 Settings → Pages → Source 选 **GitHub Actions**。
4. Actions 页手动 Run workflow 一次，确认成功后打开
   `https://<用户名>.github.io/<仓库名>/`。
