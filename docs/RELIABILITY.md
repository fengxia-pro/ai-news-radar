# AI+科研雷达公开站维护说明

## 哪些内容会公开

本说明适用于 fengxia-pro 的公开站。云端沿用每天 UTC 13:17 的采集计划。手动补跑也只走免费公开来源。旧的付费参数只供旧客户端识别，选中它会跳过采集。仓库中其他工具的本地使用说明不代表公开站已开启那些服务。

- 独立的只读任务处理公开内容。订阅文件在单独的一步中经过精确名单核验。预先审核公开来源，保存地址的 SHA-256 指纹和公开来源名，不把原件、内部备注、订阅地址或异常详情发给读者。新增订阅要先核实发布权、正文范围和网址中有无授权信息，然后单独评审名单。指纹仅用于匹配，不能当成保护机密的加密措施。
- 英文资讯优先使用已校对中文、上一期和本地词库。未命中的公开标题沿用原项目的 Google 翻译服务。仅发送允许来源的公开短标题，不发送读者查询、收藏、文章正文、私人订阅和账号资料。批次顺序、中文字符、产品版本号不对时保留英文，允许下次重试。中文与英文都能查到，原题可展开。翻译只帮助选读，请以原文为准。
- 生成新闻时分开记录发布时间、首次发现和时间未核实三类。基金和会议来源失败或空结果时，保留能找回的旧条目和旧日期。已验证入口取不到分数时，AI HOT 的公开订阅只作参考，不能冒充高分榜。Fundamental Research 备用题录按刊名和 DOI 校验。没有具体出版日的仅给月份或年份。两个 GitHub 周刊先查各自的公开目录。
- 发布任务在干净的检出目录接收限定的 16 个 JSON 文件，再次校验文件名、来源、链接、时间、条数、重复镜像、异常字段和栏目结构。采集任务拿不到写入权限。发布步骤只暂存允许的文件，主分支有不兼容变化就停止，绝不强制覆盖。发布凭据有仓库内容写权限，文件范围依靠本流程检查，同样要保护主分支和审查流程文件。
- 21 天去重档案与翻译缓存只在运行缓存中滚动。首次执行或缓存失效时，从仓库基线和上次已发布内容恢复。两份历史基线仍可公开读取，仅保留适合公开的内容。清理源文件不能撤回过去提交过的信息。若发现真实凭据外泄，先让它失效并更换，再决定怎样清理历史。
- 页面只加载本站脚本。桌面首页先读新闻、简报、来源、基金和笔记，其他栏目点开再取。浏览器没有动画能力时直接显示正文。手机首次打开时保存成功验证的内容，丢网或内容损坏时可读取本机副本。清空站点数据或设备空间不足会影响缓存。收藏可在「收藏」页导出并在另一台设备合并，备份文件应由读者自行妥善保管。

## 怎样判断已经更新

1. 打开 [更新记录](https://github.com/fengxia-pro/ai-news-radar/actions/workflows/update-news.yml)，区分计划运行和补跑。不要在一次采集仍在执行时再触发一次。GitHub 可能延迟计划任务，详情见[定时事件说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。
2. 对比 [新闻](https://fengxia-pro.github.io/ai-news-radar/data/latest-24h.json) 和 [来源](https://fengxia-pro.github.io/ai-news-radar/data/source-status.json) 的 generated_at、条数和上次记录。批次必须向前走。超过 24 小时、来源大面积失败、重要来源缺失、部分栏目沿用旧版或中文未补齐都要单独说明。
3. 检查[桌面站](https://fengxia-pro.github.io/ai-news-radar/?desktop=1#hot)与[手机版](https://fengxia-pro.github.io/ai-news-radar/app/)。网页应能读出标题、相同的更新时间及总数。云端只检查交付的网页、脚本和数据，真实浏览器另行验收。
4. 采集已完成而原网址仍旧时，先看 [Pages 构建](https://github.com/fengxia-pro/ai-news-radar/actions)。自动提交并不保证带动分支式 Pages 部署。验证任务会在缺少对应构建时尝试请求一次构建，再核实读者能否访问。见 [Pages 发布方式](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) 与 [请求 Pages 构建](https://docs.github.com/en/rest/pages/pages#request-a-github-pages-build)。
5. 页面代码有误时，先另存最新版本，在独立副本只恢复网页入口、assets 和 app，保留最新数据和安全检查。验收电脑、手机、平板、搜索和收藏，确认后普通提交恢复，不能直接用整包旧数据覆盖主分支。安全策略改变后还需再次检查旧界面能否读取新格式。

## 发布前检查

- 使用 Python 3.12，在独立环境里通过 requirements-dev.txt 安装开发依赖。执行 python -m pytest -q 与 node --test tests/*.cjs。云端只安装 requirements-public.lock 里校验过的二进制包。更新依赖和 GitHub Actions 时核对官方版本、指纹、权限和测试结果。[GitHub 安全建议](https://docs.github.com/en/actions/reference/security/secure-use)和 [pip 校验指纹说明](https://pip.pypa.io/en/stable/topics/secure-installs/)。
- 用公开样例检查第一次采集和复用上次缓存。模拟空新闻、日期倒退、混合批次、重点来源断开、附加私密字段、丢失栏目与登录要求。出现问题时保留上一版或停止发布，原始错误不对外展示。
- 检查首页请求数、窄屏溢出、中文和英文检索、键盘展开原题、离线重开、联网恢复与收藏合并。短时间重复采集时，已核对的模型榜允许在同一 UTC 日复用，历史指标继续标注。
- 维护本身不需要开放私有资料或使用付费数据。公开采集与期刊人工导读有独立核实要求，未经核实不能刷新文章导读日期。
