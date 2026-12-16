# 高校教师书架与科研基本功的每日更新

网站与独立手机版共用同一组数据。原有的 Update AI News Snapshot 每日运行一次，沿用原来设定的时间，不需要打开个人电脑。调度可能延后，以运行历史、实际数据和网页为准。

## 阅读入口

| 栏目 | 完整网站 | 手机与平板 |
| --- | --- | --- |
| 科研基本功 | [逐篇导读](https://fengxia-pro.github.io/ai-news-radar/#craft) | [逐篇导读](https://fengxia-pro.github.io/ai-news-radar/app/#craft) |
| 近期新文 | [近 28 天题录](https://fengxia-pro.github.io/ai-news-radar/#craft/latest) | [近 28 天题录](https://fengxia-pro.github.io/ai-news-radar/app/#craft/latest) |
| 高校教师书架 | [专题选读](https://fengxia-pro.github.io/ai-news-radar/#grant_books) | [专题选读](https://fengxia-pro.github.io/ai-news-radar/app/#grant_books) |
| 每日发现 | [新增选书线索](https://fengxia-pro.github.io/ai-news-radar/#grant_books/daily) | [新增选书线索](https://fengxia-pro.github.io/ai-news-radar/app/#grant_books/daily) |

## 检索和选读

- `scripts/update_book_ratings.py` 继续更新原来的豆瓣与京东榜单。豆瓣至少 8.5 分且至少 100 人评价。京东至少 98% 好评且同一商品至少 100 条评论。两个平台分别列示。
- `scripts/update_shelf_topics.py` 逐本核对专题选读的豆瓣条目、书名和 ISBN。每次检查评分和评价人数。低于门槛暂时不陈列，保留编辑写好的导读。读不到时仅复用同一版本的旧记录，保留实际核查日期。出现访问限制，本轮停止进一步请求。
- 「每日发现」每天检查认知心理学、教育心理学、市场营销、讲故事及数据可视化的公开主题榜。按选题、门槛和重复情况，每榜至多列出两本额外书目，允许为空。候选书只在编号与题名核对一致时显示导读。新书无导读时标明待核。原来的七份读书笔记仍在独立的 `data/grant-books.json`。
- `scripts/update_research_craft.py` 检索 Nature、Nature Methods、Nature Biotechnology、Nature Biomedical Engineering、Science、Science Advances。按纽约近 28 个自然日看公开题录，优先在线发表日。读取 Crossref 按期刊号列出的记录，核对刊名、DOI、日期和任务主题，排除重复、勘误、撤稿与 AI 专题。若题录服务不可用，改查该刊公开目录并提示覆盖范围。使用标题筛选会有漏检和误选。
- 「近期新文」是查找原文的入口，中文阅读问题依题名整理。它不代表已核读全文。已有导读的日期、原文概括、应用建议和适用范围分开保存。加入新导读需要查看原文，补齐依据并复核文章关系。每日采集保留这些编辑内容，也保留经典回读。
- 以上步骤在已有自动任务中执行。每次成功核查都记录时间，没有合格新内容时不凑数。某一栏目发生故障时不阻断其他栏目发布。不会额外调用付费服务。七日 AI 科研实践仍遵照 [独立的选文规则](RESEARCH_AI_WEEKLY.md)。

## 如何判断确实更新

1. 在 [更新历史](https://github.com/fengxia-pro/ai-news-radar/actions/workflows/update-news.yml) 中核实触发方式和新步骤日志。只看到总任务成功，仍可能有分项失败。
2. 查看 [书架核查](https://fengxia-pro.github.io/ai-news-radar/data/book-themes.json) 的逐本检查与各榜核查时间，以及 [科研基本功](https://fengxia-pro.github.io/ai-news-radar/data/research-craft.json) 中 discovery 下各期刊的实际状态、检索时间和上一次完整查询日期。不得把尝试时间写作成功日期。
3. 确认 [发布记录](https://github.com/fengxia-pro/ai-news-radar/actions) 对应最新数据提交，打开上述两端链接，对照「选书依据」「选文依据」。浏览器离线时以页面的缓存提示为准。
4. 调试这两项时可在项目依赖环境中分别执行以上两个新增脚本。它们只查公开书目与期刊题录。完整工作流还涉及其他新闻来源，排查这两项时无需手动启动整个流程。
