# Nature · Science 正刊选读

[电脑入口](https://ai.manslow.com/journals/)和[手机入口](https://ai.manslow.com/journals/index.html?view=mobile)共用 [journals/articles.json](../journals/articles.json)。两刊各显示**最新一期已正式编入目录的内容**。覆盖所有学科，逐项核对研究论文、综述、新闻、社论、评论、来信、书评、更正、撤稿和其他正式栏目。只要在本期目录里，较早在线发表的论文也收。刚上线但尚未编入本期的文章不收。子刊、广告、导航链接和招聘信息不计入。

## 每天先确定两刊各自的最新一期

本机 Codex 日常维护按纽约当地时间每天 06:30 运行，纽约冬令时对应北京时间 19:30，夏令时对应 18:30。每刊分别核查，核验通过后直接发布。不换期也要更新该刊实际核验时间并发布，保持页面上的时效判断准确。网站日常资讯采集不负责这项工作。计划启动时间不能用作实际核验时间。

1. 从 [Nature 卷期索引](https://www.nature.com/nature/volumes) 和 [Science 当前期](https://www.science.org/toc/science/current) 分别查找最新已刊目录。记录卷、期、刊期日和固定目录网址。检查是否有合刊、跨年或尚未正式出刊的预告。两刊可能在不同日期换期。
2. 逐栏展开目录，核对每个独立条目的标题、作者、原刊类型、页码或电子定位号、原文链接和 DOI（数字对象标识符）。以 DOI 和规范网址去重。更正、撤稿和编辑说明按各自的独立记录列出，保留与原文的关系。
3. 用 Crossref 按正刊 ISSN（国际标准连续出版物号）查询。Nature 用 `0028-0836`，Science 用 `0036-8075`。用刊期日期检查从本期到核查日是否出现更新的期次。按返回记录的卷、期和纸本刊期筛选，再按具体 DOI 补查早于刊期在线发表的条目。仅凭在线日期或网址域名不能认定归期。
4. 用 Europe PMC 按刊名、卷、期补查。核对返回记录的期刊标识、DOI、作者、电子发表日及摘要。两个数据库都要翻页到查完，比较两边独有的 DOI，复查疑似漏项。数据库只给月份时，不把该月 1 日当成真实发表日。索引里的 `Journal Article` 可能包括评论，优先采用原刊文类。
5. 官网无法直读时，用出版方登记的卷期记录和其他公开目录交叉确认。若能确认最新卷期，但只能读到部分目录，在 `coverage` 写明已核来源、数量及缺口。数据库可能漏掉没有 DOI 的栏目、未索引的短文或新近更正。没有 DOI 时回查官网的独立原文页，无法可靠收录的条目列入缺口，不虚构编号或材料。检索无结果不能当作没有新一期的证据。

## 换期、核验失败和过期

| 单刊核查结果 | 当次动作 |
| --- | --- |
| 确认换期 | 立即从该刊本栏列表及跨栏搜索移走旧期记录。用新卷期和已核实的新记录替换。若新期暂时只有目录，先标明已核范围与待补内容，不用旧期填空。 |
| 确认仍是原期 | 复查补录、更正与撤稿，保留已核导读，更新该刊 `checked_at`、`count` 和 `coverage`。 |
| 无法判断最新期次 | 保留该刊上次成功的卷期、条目与核验时间，记录失败原因。距上次核验超过 36 小时后，页面和跨栏搜索自动隐藏该刊过期内容。恢复核验后再显示。 |

36 小时从每刊的 `checked_at` 独立计算。已知换期时不等待 36 小时。核实一刊不能顺便刷新另一刊的时间。任何时候都不以当天日期、文章发表日、文件生成时间或最近一次部署时间代替成功核验时间。

## 数据与导读

- `issues.Nature`、`issues.Science` 各存一个对象。卷 `volume` 和期 `issue` 用字符串，刊期 `date` 用 `YYYY-MM-DD`，`url` 为本期固定目录网址，`checked_at` 为带时区的 ISO 8601 时间，`count` 等于该刊本期实际收录的独立条目数，`coverage` 说明来源与核查范围。
- `items` 每条的 `journal`、`volume`、`issue` 与所属期次一致。保留稳定的 `id`、`doi`、原刊直链 `url`、原题 `title`、作者 `author`、原刊文类 `article_type` 和发表日期 `published_date`。优先采用明确的在线发表日，缺失时用刊期并说明。补充学科 `field`、页码或电子定位号 `pages`。原刊未提供的细节不猜测。
- `type` 用“论文”“新闻”“社论”“评论”“其他”“更正”六类。综述归论文，新闻特写归新闻，政策观点归评论。其他文体保留具体原名。编辑说明、勘误与撤稿明确区分，不能把撤稿通知写成新研究。
- 有可靠证据时，`title_zh` 用简明中文问题，`summary` 用一段大白话说明文章要点。论文交代研究对象、关键比较、数值与条件。新闻区分线索与核实结果。社论和评论写明谁主张什么。本站的阅读建议单列在 `reader_note`，交代对什么任务有用。
- 每条都要写 `basis`，说明核到的是正文、摘要、导语、图注还是仅有题录，注明影响解释的重要限制。只核到题录时可缺 `summary` 和 `reader_note`，中文题目忠实转述原题，不能从标题推断结论。直达出版方，不保证免费。公开仓库只放可公开的题录、链接和原创导读，不上传订阅正文、私人材料、账号凭证或浏览器会话。

[顶刊周选](RESEARCH_AI_WEEKLY.md)继续按七日窗口介绍科研中的 AI 应用，[科研基本功](RESEARCH_CRAFT.md)保留教学案例和经典回读，慢老师的中文文章独立保存。与旧栏目同一原文沿用稳定编号，可用 `craft` 和 `reports` 关联对应内容。换期只影响本栏展示，不清理其他栏目、原文链接或读者已有的收藏。

## 2026 年 12 月 21 日的核验示例

按出版方登记的纸本刊期再独立查一次，[Nature 当期登记](https://api.crossref.org/journals/0028-0836/works?filter=from-print-pub-date:2026-12-17,until-print-pub-date:2026-12-17&rows=150)的 67 个 DOI 与原刊目录一致，[Science 当期登记](https://api.crossref.org/journals/0036-8075/works?filter=from-print-pub-date:2026-12-17,until-print-pub-date:2026-12-17&rows=150)的 42 个 DOI 也全部收录。核对两刊的 109 条题名和卷期后，107 条附中文导读，另 2 条只列题录。学科大类用 `field`，细分主题用 `topic`。后续每期按实际目录核对数量，不沿用本期篇数。

| 期刊 | 最新已刊目录 | 覆盖范围 |
| --- | --- | --- |
| Nature | [660 卷 8145 期，12 月 17 日](https://www.nature.com/nature/volumes/660/issues/8145) | 按官网目录核对 67 条。[Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=JOURNAL%3A%22Nature%22%20AND%20VOLUME%3A660%20AND%20ISSUE%3A8145&format=json&pageSize=100) 返回 63 条，条目数以原刊为准。 |
| Science | [394 卷 6830 期，12 月 17 日](https://www.science.org/toc/science/394/6830) | 官网目录直读受限。[Crossref](https://api.crossref.org/journals/0036-8075/works?filter=from-pub-date%3A2026-12-17%2Cuntil-pub-date%3A2026-12-21&rows=100) 的 47 条中有 42 条符合卷期，另 5 条尚无卷期。[Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=JOURNAL%3A%22Science%22%20AND%20VOLUME%3A394%20AND%20ISSUE%3A6830&format=json&pageSize=100) 的 40 条均已匹配，另两条为编辑说明和撤稿通知。可能遗漏未登记 DOI 的内容。 |

这些数字只用于回查该次核验。下一次运行时重新查目录、日期和数量，不能沿用固定篇数。

## 快速核验和发布

1. 在源码仓库核对本机改动、远端 `master` 和[线上数据](https://ai.manslow.com/journals/articles.json)。保留其他任务的修改。按上面的流程分别核查两刊，检查同一期内是否新增、撤回或更正了条目。
2. 核对两刊的卷期、时间、数量、原文链接与逐条依据。检查 `id`、DOI 和网址无重复，原题、日期和读者建议不串篇。确认本期之外的记录不会出现在列表和跨栏搜索。核实只更新一刊、超过 36 小时和缺导读三种情况。
3. 从仓库根目录运行 `node --test tests/journals.test.cjs`。涉及导航、搜索、收藏或展示逻辑时，再运行 `node --test tests/*.cjs` 和 `python -m pytest -q`，比对两端入口、脚本和离线缓存的版本标记。检查 `git diff --check` 及本次变更清单。
4. 发布前再核对远端，仅提交本轮已核准的文件，避免覆盖刚更新的内容。推送后确认 [Pages 部署](https://github.com/fengxia-pro/ai-news-radar/actions)成功，回读正式数据中的两刊卷期、时间和数量，与发布版本逐项比对。
5. 从[电脑首页](https://ai.manslow.com/)和[手机首页](https://ai.manslow.com/app/)实际进入，核对刊期、类型和学科筛选、搜索与清除、题录说明、原文跳转及旧收藏。检查普通刷新、后退、收藏导出与合并。独立专栏需联网，不能靠清空用户浏览器数据排除缓存问题。记录核验范围、未确认项和下次补查内容。
