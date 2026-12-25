#!/usr/bin/env python3
"""Aggregate updates from multiple AI news sites and produce 24h snapshot data."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.utils import parseaddr
import hashlib
import html as html_lib
import json
import math
import os
import random
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from dateutil import parser as dtparser
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from scripts.ai_relevance import add_ai_relevance_fields, score_ai_relevance
except ModuleNotFoundError:  # pragma: no cover - direct `python scripts/update_news.py`
    from ai_relevance import add_ai_relevance_fields, score_ai_relevance

if __package__:
    from . import funding_calls
else:
    import funding_calls

try:
    import feedparser
except ModuleNotFoundError:
    feedparser = None

UTC = timezone.utc
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
SH_TZ = ZoneInfo("Asia/Shanghai")
WAYTOAGI_DEFAULT = (
    "https://waytoagi.feishu.cn/wiki/QPe5w5g7UisbEkkow8XcDmOpn8e?fromScene=spaceOverview"
)
WAYTOAGI_HISTORY_FALLBACK = "https://waytoagi.feishu.cn/wiki/FjiOwWp2giA7hRk6jjfcPioCnAc"

RSS_FEED_REPLACEMENTS: dict[str, str] = {
    "https://rsshub.app/infoq/recommend": "https://www.infoq.cn/feed",
    "https://rsshub.app/huggingface/blog-zh": "https://huggingface.co/blog/feed.xml",
    "https://rsshub.app/readhub/daily": "https://readhub.cn/rss",
    "https://rsshub.app/36kr/hot-list": "https://36kr.com/feed",
    "https://rsshub.app/sspai/index": "https://sspai.com/feed",
    "https://rsshub.app/sspai/matrix": "https://sspai.com/feed",
    "https://rsshub.app/meituan/tech": "https://tech.meituan.com/feed",
    "https://mjg59.dreamwidth.org/data/rss": "http://mjg59.dreamwidth.org/data/rss",
}

RSS_FEED_SKIP_PREFIXES: tuple[str, ...] = (
    "https://rsshub.app/telegram/channel/",
    "https://rsshub.app/jike/",
    "https://rsshub.app/bilibili/",
    "https://rsshub.app/zhihu/",
    "https://rsshub.app/xiaoyuzhou/podcast/",
    "https://rsshub.app/xyzrank",
    "https://rsshub.app/mittrchina/hot",
    "https://wechat2rss.bestblogs.dev/",
    "https://werss.bestblogs.dev/",
    "http://47.122.94.119:18080/",
)

RSS_FEED_SKIP_EXACT: set[str] = {
    "https://rachelbythebay.com/w/atom.xml",
    "https://flak.tedunangst.com/rss",
}

OFFICIAL_AI_FEEDS: tuple[dict[str, str], ...] = (
    {
        "title": "OpenAI News",
        "xml_url": "https://openai.com/news/rss.xml",
        "html_url": "https://openai.com/news",
    },
    {
        "title": "Google DeepMind",
        "xml_url": "https://deepmind.google/blog/rss.xml",
        "html_url": "https://deepmind.google/blog",
    },
    {
        "title": "Google AI Blog",
        "xml_url": "https://blog.google/innovation-and-ai/technology/ai/rss/",
        "html_url": "https://blog.google/innovation-and-ai/technology/ai/",
    },
    {
        "title": "Hugging Face Blog",
        "xml_url": "https://huggingface.co/blog/feed.xml",
        "html_url": "https://huggingface.co/blog",
    },
    {
        "title": "GitHub AI & ML",
        "xml_url": "https://github.blog/ai-and-ml/feed/",
        "html_url": "https://github.blog/ai-and-ml/",
    },
    {
        "title": "GitHub Changelog",
        "xml_url": "https://github.blog/changelog/feed/",
        "html_url": "https://github.blog/changelog/",
    },
    {
        "title": "OpenAI Skills",
        "xml_url": "https://github.com/openai/skills/commits/main.atom",
        "html_url": "https://github.com/openai/skills",
        "include_keywords": "hatch,pet,migrate-to-codex",
    },
)
OFFICIAL_AI_MAX_AGE_DAYS = 45
CURATED_AI_MEDIA_MAX_AGE_DAYS = 30
SLOW_PROFESSOR_WECHAT_SITE_ID = "wechat_slow_professor"
SLOW_PROFESSOR_WECHAT_SOURCE = "公众号：慢教授的科研江湖"
SLOW_PROFESSOR_WECHAT_WINDOW_HOURS = 168
SLOW_PROFESSOR_WECHAT_DATA_FILE = "latest-slow-professor-7d.json"
SLOW_PROFESSOR_WECHAT_LEGACY_DATA_FILE = "latest-slow-professor-3d.json"
RABBIT_PROFESSOR_WECHAT_SITE_ID = "wechat_rabbit_professor"
RABBIT_PROFESSOR_WECHAT_SOURCE = "公众号：兔教授是我"
RABBIT_PROFESSOR_WECHAT_ARTICLES: tuple[dict[str, str], ...] = (
    {
        "title": "实测 Claude Science 写文献综述：它强在哪儿？",
        "url": "https://mp.weixin.qq.com/s/zXN92yhSewXnKijZhJddUA",
        "published_at": "2026-07-02T17:54:30+08:00",
        "summary": (
            "我本地实测了 Claude Science 写文献综述的能力。它不是直接一键生成，"
            "而是先搭框架，再查 PubMed、核验 DOI/PMID、整理参考文献、生成图表，"
            "最后写成综述。本文结合实测截图，拆解它的真实流程和最终成稿质量。"
        ),
    },
)
DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID = "wechat_digital_life_khazix"
DIGITAL_LIFE_KHAZIX_WECHAT_SOURCE = "公众号：数字生命卡兹克"
DIGITAL_LIFE_KHAZIX_WECHAT_ARTICLES: tuple[dict[str, str], ...] = (
    {
        "title": "GPT-5.6深夜上线，ChatGPT和Codex正式合并，一个时代结束了。",
        "url": "https://mp.weixin.qq.com/s/EqgGQ2TkKhSv1eCKVLD-Vg",
        "published_at": "2026-07-10T06:11:13+08:00",
        "summary": "屠龙少年回来了",
    },
    {
        "title": "记一个我被Claude Fable 5震撼的瞬间。",
        "url": "https://mp.weixin.qq.com/s/L6R_SPWlOBv6dI0wWWHQrg",
        "published_at": "2026-07-03T08:16:00+08:00",
        "summary": "为智能干杯",
    },
)
AI_WATTS_WECHAT_SITE_ID = "wechat_ai_watts"
AI_WATTS_WECHAT_SOURCE = "公众号：AI沃茨"
AI_WATTS_WECHAT_ARTICLES: tuple[dict[str, str], ...] = (
    {
        "title": "可算找到一个能统一管理所有Agent还不用额外订阅的开源项目了！",
        "url": "https://mp.weixin.qq.com/s/j0H4o9EFbpqILPFBuZqMdA",
        "published_at": "2026-07-09T12:03:23+08:00",
        "summary": "谁说没有原生态的Agent OS的",
    },
)
SLOW_PROFESSOR_WECHAT_ENV_NAMES = (
    "SLOW_PROFESSOR_WECHAT_FEED_URL",
    "WECHAT_SLOW_PROFESSOR_FEED_URL",
)
SLOW_PROFESSOR_WECHAT_SEED_ARTICLES: tuple[dict[str, str], ...] = (
    {
        "title": "慢教授的科研江湖：从顶刊文献中找到国自然科学问题",
        "url": "https://mp.weixin.qq.com/s/HuCpOPa38n6bfciXS8JBpQ",
        "original_published_at": "",
        "summary": (
            "这篇文章教你把顶刊论文摘要拆成五句话，重点盯住第二句里的"
            "“科学问题”，再把多篇顶刊的问题合并提炼，变成国自然申请书里更像样的"
            "科学问题。这是你明确给出的微信原文入口，不把它冒充为近一周新发文章。"
        ),
    },
)
SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES: tuple[dict[str, str], ...] = (
    # Public WeChat permalinks and original publication times. Untitled notes use the original opening sentence.
    {
        "title": "Nature发文：科研之外，我们首先是一个有血有肉的人",
        "url": "https://mp.weixin.qq.com/s/XccKVz2Rs-F6DYZKuCb7Yg",
        "published_at": "2026-12-19T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "科研与生活",
        "summary": "母亲去世后，进化生物学家 Pamela Yeh 发现，自己很难照常工作。慢老师读到她在《Nature》写下的经历，也想和忙着发论文、带学生的同行聊聊，遇到人生变故时，能不能允许自己慢一点。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然构思，是从已知世界中发现未知",
        "url": "https://mp.weixin.qq.com/s/KQPTURlpyPgCQh12-WvyLQ",
        "published_at": "2026-12-18T08:26:10+08:00",
        "article_type": "短文",
        "article_theme": "科研叙事",
        "summary": "选题时，自己先发现了一个还解释不了的现象。写申请书时，怎样让评审也看见它、想问个究竟？慢老师读《科学需要讲故事》，谈这两步之间的关系。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "慢老师做了一个网站，帮科研人省下寻找信息的时间",
        "url": "https://mp.weixin.qq.com/s/JGZpOz3AcctDY2KmSbc5dg",
        "published_at": "2026-12-18T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "科研信息检索",
        "summary": "查基金指南、跟踪学科前沿、看同行怎样用 AI，要来回打开多少个网站？慢老师介绍自己为什么做 AI+科研雷达，以及平时怎么用它挑出值得细读的几篇文章。",
        "date_status": "verified_wechat",
    },
    {
        "title": "ChatGPT中的Ask、Work、Codex，到底怎么搭配着用",
        "url": "https://mp.weixin.qq.com/s/Sjs6SvJjW_pSzkHwDf2Irw",
        "published_at": "2026-12-17T05:22:00+08:00",
        "article_type": "长文",
        "article_theme": "科研工具分工",
        "summary": "推敲一个选题、整理一批资料、写程序并检查结果，分别适合让谁来帮忙？慢老师用科研中的具体任务，讲清自己怎么在 Ask、Work 和 Codex 之间分工。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然两类研究属性与ABC体系",
        "url": "https://mp.weixin.qq.com/s/J5xWW3w26cKWO7TM0nyqqw",
        "published_at": "2026-12-16T05:29:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然选题",
        "summary": "从已有知识里找还没弄明白的地方，和从现实中做不到的事追问原因，起点有什么区别？两张图把自由探索和目标导向两类研究，放回研究基础、科学问题和创新这三个环节里看。",
        "date_status": "verified_wechat",
    },
    {
        "title": "AI时代，如何让大脑“不生锈”？",
        "url": "https://mp.weixin.qq.com/s/TpcG51PRuPfSvKrsY0vwqw",
        "published_at": "2026-12-15T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "学习与思考",
        "summary": "AI 给了答案，合上屏幕，你还能讲明白为什么吗？慢老师整理了芭芭拉·奥克利的一场演讲，谈经常用 AI 的人，怎样保留自己阅读、思考和判断的机会。",
        "date_status": "verified_wechat",
    },
    {
        "title": "写国自然本子，试试这四句话",
        "url": "https://mp.weixin.qq.com/s/ZZ72nqh28cpLlJApzXS2pQ",
        "published_at": "2026-12-14T05:11:00+08:00",
        "article_type": "长文",
        "article_theme": "立项依据写作",
        "summary": "自己觉得写得很顺，同事读完却没抓住重点。文章教你把一段里的几件事拆开，把最想说的那句话放到前面，再逐句看上下文能不能接得住。",
        "date_status": "verified_wechat",
    },
    {
        "title": "当 AI 智识超过 80% 的科研人，咱们写国自然到底在拼什么？",
        "url": "https://mp.weixin.qq.com/s/FTtvzXtWk3RXi4VmQSNXTQ",
        "published_at": "2026-12-13T05:32:00+08:00",
        "article_type": "长文",
        "article_theme": "科研判断",
        "summary": "查资料、写代码越来越快，可实验里偏偏出现了两个相互矛盾的结果。到底该追哪一个？慢老师从准备国自然的经历谈起，解释为什么提出值得研究的问题，越来越考验研究者自己。",
        "date_status": "verified_wechat",
    },
    {
        "title": "拿到新房钥匙那天",
        "url": "https://mp.weixin.qq.com/s/Ce4GuW78X3PAp1RGzORmuQ",
        "published_at": "2026-12-12T11:36:20+08:00",
        "article_type": "图文",
        "article_theme": "论文修改",
        "summary": "初稿刚写完，重读一遍都觉得累，怎么开始改？慢老师借《On Revision》讲两种改法。先决定这一轮要动整篇的结构，还是只磨句子，就更容易下手。",
        "date_status": "verified_wechat",
    },
    {
        "title": "一个万能遥控器：Nature Methods 这个开源工具箱，让 AI 替生物医药老师跑遍 2777 个科研工具",
        "url": "https://mp.weixin.qq.com/s/YYhwmA94hNuA0pUZHRFO4g",
        "published_at": "2026-12-09T11:02:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 与科研检索",
        "summary": "论证一个靶点，往往要查文献、蛋白、组织表达和临床试验记录。这篇介绍 ToolUniverse 如何让 AI 调用科研数据库，也提醒读者顺着出处回查答案。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然科学问题不清？多半是没往下沉一层",
        "url": "https://mp.weixin.qq.com/s/5nQ93S0UPaCMMdroJ2MPZw",
        "published_at": "2026-12-08T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "科学问题凝练",
        "summary": "“改性后性能更好”说清了做法和结果，中间还缺了什么？从烙饼为什么会鼓起来讲起，慢老师示范怎样继续追问结构变了哪里，传热和传质过程又发生了什么变化。",
        "date_status": "verified_wechat",
    },
    {
        "title": "逐段批注国自然科学问题的案例",
        "url": "https://mp.weixin.qq.com/s/fTf5t7b1TK8hPh3YvaePLQ",
        "published_at": "2026-12-07T05:42:00+08:00",
        "article_type": "长文",
        "article_theme": "案例精读",
        "summary": "同样是铜抗氧化的故事，这篇把原作者的论述拿出来逐段批注。想知道一句话怎样交代难题、下一句怎样把问题往前推，可以把原文和批注放在一起读。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然的科学问题是怎么问出来的？",
        "url": "https://mp.weixin.qq.com/s/Q7cxAbKzfw-JLawofVJSkA",
        "published_at": "2026-12-06T07:47:23+08:00",
        "article_type": "长文",
        "article_theme": "科学问题凝练",
        "summary": "铜容易氧化，加入其他金属又可能损失导电、导热性能。慢老师顺着一次意外发现，讲研究者怎样从“怎样让铜更耐用”追问到“铜表面的什么因素影响氧化”。",
        "date_status": "verified_wechat",
    },
    {
        "title": "坐地铁，咱们很少盯着窗外认路，抬头看一眼线路图就够了",
        "url": "https://mp.weixin.qq.com/s/R91tNvDxEWpbW0fm-YiIUg",
        "published_at": "2026-12-05T10:51:44+08:00",
        "article_type": "短文",
        "article_theme": "段落结构",
        "summary": "地铁线路图上少了一个站，乘客马上会发现。把论文每一段的中心句单独拎出来，连起来读一遍，哪两段之间漏了一步推理，也就容易看出来了。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "咱们逛超市时，如果货架上的东西挤成一团，找瓶牛奶都得费点劲",
        "url": "https://mp.weixin.qq.com/s/5_RCmjg1fN0u9Y2MlLNUSQ",
        "published_at": "2026-12-04T05:06:00+08:00",
        "article_type": "短文",
        "article_theme": "稿件排版",
        "summary": "东西都挤在一起，找瓶牛奶都费劲。文字也一样。文章从超市货架讲到稿件排版，提醒写作者在实际页面上看一看，行距和段间留白能否帮读者分清层次。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "伯克希尔公司宣布 沃伦·巴菲特去世，享年 96 岁",
        "url": "https://mp.weixin.qq.com/s/U9_t-kBD5kqHvmCsqIk1VA",
        "published_at": "2026-12-02T12:17:27+08:00",
        "article_type": "短文",
        "article_theme": "阅读与科研选择",
        "summary": "慢老师从《巴菲特致股东的信》读到一个做研究也绕不过去的问题。眼前能再多发一篇论文，和长期把一个重要问题追到底，会让我们作出怎样不同的选择？",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "先看一句 SCI 原稿",
        "url": "https://mp.weixin.qq.com/s/O1ItGOkVvB0QYy8TRbqtJQ",
        "published_at": "2026-12-02T11:05:00+08:00",
        "article_type": "短文",
        "article_theme": "SCI 改句示例",
        "summary": "一句讲阴极氢气泡的英文，主语和谓语之间插了太多背景。对照改稿前后，看看怎样先说清气泡可能起什么作用，再补充它通常带来的阻力。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "李连江教授在《不发表，就出局》里叮嘱过一句话：哪怕是三五百页的大部头著作，也必须能用三分钟、三五句话把主线讲清楚",
        "url": "https://mp.weixin.qq.com/s/lGXBsHIn6Sha3V3X1pWQ8Q",
        "published_at": "2026-12-01T05:32:00+08:00",
        "article_type": "短文",
        "article_theme": "基金写作",
        "summary": "几百页的著作尚且要能用几句话讲清，申请书的主线也值得这样试一试。先把核心意思说短，再把读者跟不上推理的地方补齐。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "国自然本子里，上句和下句到底怎么接？",
        "url": "https://mp.weixin.qq.com/s/ptcBqBk2VhjWP6Z83S6EAg",
        "published_at": "2026-11-30T11:20:00+08:00",
        "article_type": "长文",
        "article_theme": "句子衔接",
        "summary": "每句话单独看都对，连起来却让人费解。文章拿社区医疗的立项依据做修改示范，看看前一句留下的信息，怎样自然地成为后一句的起点。",
        "date_status": "verified_wechat",
    },
    {
        "title": "写国自然时，让句子的主语手拉手",
        "url": "https://mp.weixin.qq.com/s/UR6r2VxZt3SYvJywsihViQ",
        "published_at": "2026-11-29T11:04:06+08:00",
        "article_type": "短文",
        "article_theme": "句子衔接",
        "summary": "把一段话里每一句的主语圈出来，看看话题从哪里突然跳走。慢老师用这个小练习，帮写作者找到自己读着顺、评审却可能接不上的那一句。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "同一个发现，换个时态，分量差了一大截",
        "url": "https://mp.weixin.qq.com/s/k2rv5j7TwUpC2kNykwDaTg",
        "published_at": "2026-11-28T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "SCI 英文写作",
        "summary": "这次实验观察到了什么，哪些结论可以推广，哪些还只是推测？慢老师把同一个析氧反应的发现换几种英文写法，比较读者会从时态和语气里读出多大的把握。",
        "date_status": "verified_wechat",
    },
    {
        "title": "老司机开笔直的高速公路最容易犯困，反倒是开九曲十八弯的山路，越开越精神",
        "url": "https://mp.weixin.qq.com/s/dO-3t7UYCW4Phu0K3TAaHw",
        "published_at": "2026-11-27T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "论证节奏",
        "summary": "在笔直的路上开久了容易走神，连读几段平铺直叙的申请书也一样。这篇讨论怎样安排难点、设想和验证，让上一段引起的好奇在下一段得到回应。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "作为期刊编辑处理稿件时，慢老师总想和咱们碎碎念几句看稿的真实感受",
        "url": "https://mp.weixin.qq.com/s/Z34wp5tDMSvMmuNzEk13Uw",
        "published_at": "2026-11-26T05:38:00+08:00",
        "article_type": "短文",
        "article_theme": "SCI 引言",
        "summary": "一段引言列了十几篇论文，为什么还是看不出这项研究非做不可？从编辑看稿的角度，慢老师示范按主题和方法组织前人的工作，再引出自己要回答的问题。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "技能分享｜《慢老师的精修SCI论文初稿》",
        "url": "https://mp.weixin.qq.com/s/yWYK4d2-yxmzkNGeg-Tb5Q",
        "published_at": "2026-11-25T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 辅助改稿",
        "summary": "论文初稿写完后，怎样让 AI 帮自己看出表达上的毛病？慢老师介绍精修工具的设计思路，讲自己怎样把英文写作书里的方法和编辑看稿的经验用到改稿中。",
        "date_status": "verified_wechat",
    },
    {
        "title": "聂卫平的恩师过惕生先生讲过一句围棋名言：学围棋最难的功夫，不是布局，不是死活，也不是收官，而是要明白，棋是两个人下的",
        "url": "https://mp.weixin.qq.com/s/6iDJ_OKF8QR8-vimEoDdBA",
        "published_at": "2026-11-24T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "评审视角",
        "summary": "写完一段，先停下来想想，坐在对面的评审最可能质疑哪一句？慢老师借围棋说写作，谈怎样在下段及时拿出依据，回应读者心里的问号。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "国自然写到哪个深度，最让评审专家有最大的阅读快感？",
        "url": "https://mp.weixin.qq.com/s/-jlt1q9hjaoFAvxxTHRMVg",
        "published_at": "2026-11-23T05:33:00+08:00",
        "article_type": "长文",
        "article_theme": "基金申请写作",
        "summary": "写浅了，同行看不出新意。写深了，邻近领域的评审又跟不上。文章讨论怎样从读者熟悉的现象讲起，把真正出乎意料的地方和证据交代清楚。",
        "date_status": "verified_wechat",
    },
    {
        "title": "早上 5 点钟起床，处理了期刊部给我分配的 10 篇稿件，最终只有 3 篇送了外审",
        "url": "https://mp.weixin.qq.com/s/OfYIz2Hl5HlMd4CcPih5Aw",
        "published_at": "2026-11-22T09:33:34+08:00",
        "article_type": "短文",
        "article_theme": "编辑手记",
        "summary": "那天处理的 10 篇稿件中，慢老师只把 3 篇送了外审。文中选取“结果”部分的常见写法，示范怎样把发现放在句首，让图表作证，并把观察到的趋势和推断分开。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "咱们写论文、磨本子时最容易犯的傻，就是自作多情",
        "url": "https://mp.weixin.qq.com/s/XpjHqoESwQryqR1j_5S3eg",
        "published_at": "2026-11-21T11:23:04+08:00",
        "article_type": "短文",
        "article_theme": "读者视角",
        "summary": "作者知道全部实验背景，评审只能看到纸面上的几句线索。慢老师提醒写作者，改稿时留心那些被自己省掉的前提，别让第一次读的人费力猜上下句的关系。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "你的技术瓶颈写对了吗？",
        "url": "https://mp.weixin.qq.com/s/gi0kQ_ekQbEYAZF_50cUpA",
        "published_at": "2026-11-20T06:55:41+08:00",
        "article_type": "图文",
        "article_theme": "技术瓶颈",
        "summary": "写“材料稳定性较差”，评审怎么知道究竟差在哪儿？慢老师建议把条件、指标和差距写具体。读完可以回头查查，自己的瓶颈描述里有没有可核对的数字。",
        "date_status": "verified_wechat",
    },
    {
        "title": "写国自然小妙招",
        "url": "https://mp.weixin.qq.com/s/8OVniDKMSJ6DXfXCkdIfAA",
        "published_at": "2026-11-18T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "选题与综述",
        "summary": "先试写一版本子，就会发现哪个推断还缺证据。慢老师分享自己怎样带着这些疑问去写综述，再回头重做选题和论证，让读文献真正帮上申请书的忙。",
        "date_status": "verified_wechat",
    },
    {
        "title": "最近跟几位备战国自然的学员聊选题，发现大家还没动笔找问题，心里已经先砌起了三堵墙",
        "url": "https://mp.weixin.qq.com/s/wKD8Y5WOPDQp-QwhblJc7Q",
        "published_at": "2026-11-17T05:36:00+08:00",
        "article_type": "短文",
        "article_theme": "科研选题",
        "summary": "看到一个有意思的问题，却因为实验室没有某台仪器，马上把题目划掉了。文章谈选题前容易给自己设的限制，提醒我们把问题的价值和眼下能做的验证分开想。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "国自然选题怎么找？拆开这篇《中国科学基金》，看透找题的 3 条暗线",
        "url": "https://mp.weixin.qq.com/s/Ln4fp4ooEzuUmYVYZGk3zQ",
        "published_at": "2026-11-16T08:02:58+08:00",
        "article_type": "长文",
        "article_theme": "双清论坛与选题",
        "summary": "人能轻松拿起一枚鸡蛋，软体机器人为什么做起来这么难？从双清论坛的一篇综述出发，慢老师拆开感知、驱动和调节的难点，看工程需求怎样引出材料研究的问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "技能分享｜慢老师科研项目答辩 PPT 与逐字稿全案",
        "url": "https://mp.weixin.qq.com/s/gHu0FUg-VB0H5M9CGqeFWQ",
        "published_at": "2026-11-15T11:05:22+08:00",
        "article_type": "长文",
        "article_theme": "项目结题答辩",
        "summary": "手里有好几篇论文，怎么在一场答辩里讲清整个项目做成了什么？这篇介绍慢老师整理结题材料的方法，以及怎样把论文、数据图和汇报逐字稿对应起来。",
        "date_status": "verified_wechat",
    },
    {
        "title": "咱们平时读顶刊 SCI 论文，习惯从六个篮子里挑亮点：材料、结构、方法、性能、应用、机理",
        "url": "https://mp.weixin.qq.com/s/y6NuX3FiPQp35XMF9gPZ5w",
        "published_at": "2026-11-13T05:11:00+08:00",
        "article_type": "短文",
        "article_theme": "构效关系",
        "summary": "材料新、性能好，怎样再往前问一步？慢老师把读论文时常看的几类亮点分开，追问到底是哪种结构变化，通过什么过程影响了性能。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "慢老师的 YouMind 科研技能怎么用？附黑五五折入手指南",
        "url": "https://mp.weixin.qq.com/s/MJYjs2S0ffYYBKym28_jbg",
        "published_at": "2026-11-12T22:06:12+08:00",
        "article_type": "长文",
        "article_theme": "AI 科研工具",
        "summary": "读论文、构思国自然、修改英文稿、画示意图，哪些任务能在 YouMind 里接着做？文中整理了慢老师当时公开的 29 款技能，文末优惠信息对应 2026 年 11 月的活动。",
        "date_status": "verified_wechat",
    },
    {
        "title": "读顶刊学国自然构思｜普通电极 1 小时糊死，它凭啥在海水里连跑 5000 小时？",
        "url": "https://mp.weixin.qq.com/s/q2jRkK3pCcUgbiICRI4hjg",
        "published_at": "2026-11-12T05:38:00+08:00",
        "article_type": "长文",
        "article_theme": "海水电解与选题",
        "summary": "海水制氢时，水垢很快就会覆盖电极。慢老师拆解一项用碘修饰铂电极的研究，带着读者看作者怎样抓住结垢这个具体难点，设计实验检验自己的想法。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然：好文字的呼吸感，藏在一呼一吸的张弛里",
        "url": "https://mp.weixin.qq.com/s/rHByQiGDfLjk0-s9FBYWIw",
        "published_at": "2026-11-11T05:08:00+08:00",
        "article_type": "短文",
        "article_theme": "学术表达",
        "summary": "一句平常的话，为什么读完会让人停一停？从一条读者留言谈起，慢老师讨论长短句、具体的用词和停顿怎样改变一段申请书的阅读感受。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "AI 靠“做梦”变聪明：狂记 413 份笔记，为什么输给了 10 条真规矩？",
        "url": "https://mp.weixin.qq.com/s/NtYEVxFV-fyJvi5EJwo6-g",
        "published_at": "2026-11-10T11:00:00+08:00",
        "article_type": "长文",
        "article_theme": "智能体与科研笔记",
        "summary": "一个智能体存了几百份笔记，另一个只留少量规则，为什么后者在游戏里反而走得更远？慢老师借这次对比，讨论怎样从一次次尝试里提炼下次用得上的经验。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然写作：评审读起如何不费劲？",
        "url": "https://mp.weixin.qq.com/s/jkEJkamgOEwtiHgVGeSMjA",
        "published_at": "2026-11-09T05:28:00+08:00",
        "article_type": "长文",
        "article_theme": "基金申请写作",
        "summary": "把初稿交给隔壁课题组的同行，他能说清你到底要解决什么吗？文章从《写作是门手艺》谈起，解释哪些铺垫让人读着费劲，怎样帮读者尽早抓住主线。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然构思：到底什么样的科学问题，才算一个“好问题”？",
        "url": "https://mp.weixin.qq.com/s/FW9i_gNRCIpYPUKDwm4LUw",
        "published_at": "2026-11-06T05:30:00+08:00",
        "article_type": "微信付费阅读",
        "article_theme": "科学问题凝练",
        "summary": "微信付费阅读。文章围绕国自然选题时如何判断一个科学问题是否值得研究展开，具体论述见微信原文。",
        "date_status": "verified_wechat",
    },
    {
        "title": "慢老师的顶刊 SCI 构思和写作技能更新了20261105",
        "url": "https://mp.weixin.qq.com/s/agS6OD06DtzWeKiTHG9s0A",
        "published_at": "2026-11-05T13:28:33+08:00",
        "article_type": "长文",
        "article_theme": "SCI 结果与讨论",
        "summary": "“结果与讨论”写成了实验记录，该从哪儿改？这次更新专门处理两件事。每段先写发现，再检查手里的证据到底允许把结论说到哪一步。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然构思-漫画版",
        "url": "https://mp.weixin.qq.com/s/iZoiG3tXDhV30E3PAhG-bw",
        "published_at": "2026-11-05T06:10:49+08:00",
        "article_type": "长文",
        "article_theme": "国自然选题",
        "summary": "从熟悉的研究领域出发，找到一个具体做不好的环节，再追问背后的原因。这组漫画把选题过程逐步画出来，适合和学生一起检查创新方法能否回答前面提出的问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然构思本质上就是梳理出下面这条逻辑线：领域→特色领域→技术瓶颈/前沿问题→科学瓶颈→创新",
        "url": "https://mp.weixin.qq.com/s/xLjqhxyzyMyTRw8xkJq2gw",
        "published_at": "2026-11-04T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "研究构思",
        "summary": "已有特色、实际瓶颈、科学问题和创新做法之间，哪一步最容易接不上？文章把准备申请和发表论文放在一起比较，解释为什么方案要让人相信这个问题确实有望解决。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "之前，慢老师这边做过一本手册《“战略性科技创新合作”重点专项国际合作申报书提示词手册》",
        "url": "https://mp.weixin.qq.com/s/4oPwRaSH6f-dDXRxYz_jNw",
        "published_at": "2026-11-02T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "重点研发计划",
        "summary": "习惯了写国自然，转写国家重点研发计划时，哪些地方要换个思路？慢老师介绍配套手册和工具，重点放在读指南、对照考核指标和复算预算。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "周末，窗外淅淅沥沥下着雨，我躺在摇摇椅上，懒懒翻起之前读过的一本书",
        "url": "https://mp.weixin.qq.com/s/iciTPLg9bRNiyBDwyFwpkQ",
        "published_at": "2026-11-01T12:18:29+08:00",
        "article_type": "短文",
        "article_theme": "创新与科研叙事",
        "summary": "一句“他正在吃饭”，放到绝食十天的背景里，意义就变了。慢老师借《写作是门手艺》中的例子，谈怎样从看似平淡的数据里找出违背预期、值得追问的地方。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "让电极负责产碱，让晶种承接结晶：微孔阴极耦合晶种回收磷 WR解读",
        "url": "https://mp.weixin.qq.com/s/zMRlEdQ7OZoYfQqiluRoEg",
        "published_at": "2026-10-31T05:04:35+08:00",
        "article_type": "长文",
        "article_theme": "电化学回收磷",
        "summary": "回收磷需要阴极附近有足够的碱，可结晶又容易堵住电极。慢老师解读微孔阴极配合晶种的做法，逐一检查实验支持了哪些解释，还有哪些判断值得再验证。",
        "date_status": "verified_wechat",
    },
    {
        "title": "缘起：一位读者的私信",
        "url": "https://mp.weixin.qq.com/s/4-At9l2yQg64aitftZPDew",
        "published_at": "2026-10-30T11:26:15+08:00",
        "article_type": "短文",
        "article_theme": "读者来信",
        "summary": "一位读者想照着别人的方案做家庭规划，越看意见越多。慢老师借这次交流谈判断一条建议前，怎样先弄清它依赖哪些条件，哪些事实还得自己去查。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "都说国自然九分构思，一分写作",
        "url": "https://mp.weixin.qq.com/s/OwB2SzZr-3Q5otTyB2aLbw",
        "published_at": "2026-10-28T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "国自然构思",
        "summary": "听懂了选题方法，为什么回到自己的课题还是写不下去？文章借做菜谈构思，讲专业积累、判断问题的眼光，以及最后怎样用文字让评审看懂自己的想法。",
        "date_status": "verified_wechat",
    },
    {
        "title": "最近听到一个说法，挺有意思",
        "url": "https://mp.weixin.qq.com/s/rZRDQBQ_EePSLxxHP9qWGA",
        "published_at": "2026-10-27T05:20:00+08:00",
        "article_type": "短文",
        "article_theme": "阅读与成长",
        "summary": "一个人能怎样持续更新自己的认识？慢老师从“三个年龄”的说法谈到近来的写作主题阅读，也聊为什么教过写作、出过书，还要回去练习写句子。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "国自然的写作即思考",
        "url": "https://mp.weixin.qq.com/s/EqyIAEVbrF8792rDFKnyEQ",
        "published_at": "2026-10-26T06:14:23+08:00",
        "article_type": "图文",
        "article_theme": "基金写作",
        "summary": "知道了申请书的大致框架，为什么还是落不了笔？文章从实际写作时卡住的地方倒着找，看研究方向、技术瓶颈、科学问题和创新之间，哪一步还没想清楚。",
        "date_status": "verified_wechat",
    },
    {
        "title": "组会之我的探案过程",
        "url": "https://mp.weixin.qq.com/s/-2tBjy2CxR6EWPyM_WlGDw",
        "published_at": "2026-10-24T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "组会与指导",
        "summary": "学生说材料导电性不好，所以要加碳纳米管。慢老师先请她拿出电导率随膜厚变化的图。一段组会对话，把实验方案背后那个没说清的前提追了出来。",
        "date_status": "verified_wechat",
    },
    {
        "title": "这周收到一份邀请：一本一区 SCI 期刊请我去负责其中一个板块的编辑工作",
        "url": "https://mp.weixin.qq.com/s/L8Nm9Lr_W0g8i84G4MGU0A",
        "published_at": "2026-10-23T05:29:00+08:00",
        "article_type": "短文",
        "article_theme": "投稿与选刊",
        "summary": "收到期刊编辑邀请后，慢老师再次思考写论文时心里该装着谁。不同期刊的编辑和读者熟悉的背景不同，同一篇引言该保留哪些铺垫，哪些可以删掉？",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "国自然本质是做产品，需产品思维找瓶颈",
        "url": "https://mp.weixin.qq.com/s/Z5NDrMI0HqdTZplVAbEaZA",
        "published_at": "2026-10-22T05:00:00+08:00",
        "article_type": "微信付费阅读",
        "article_theme": "国自然选题",
        "summary": "微信付费阅读。慢老师从做产品的角度谈怎样寻找值得研究的技术瓶颈，具体案例见微信原文。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然的项目，说白了就两种：一种是救急的-目标导向类的，一种是看远的-自由探索类的",
        "url": "https://mp.weixin.qq.com/s/ve1Xzej42lbFkvyRTTZCPw",
        "published_at": "2026-10-21T06:15:51+08:00",
        "article_type": "短文",
        "article_theme": "研究属性选择",
        "summary": "一个课题解决的是眼下的实际困难，还是为未来补上基础认识？慢老师用生活中的例子，谈怎样分别讲清目标导向和自由探索两类研究的价值。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "内容都来自于和学生讨论课题的思考及昨晚散步听Leo老师分享感受",
        "url": "https://mp.weixin.qq.com/s/7FjsTl_rWpUbg8BSXiAzBg",
        "published_at": "2026-10-20T05:16:31+08:00",
        "article_type": "短文",
        "article_theme": "学生培养与选题",
        "summary": "学生说“不懂”，具体卡在概念、现象还是原因？从和学生讨论课题的经历出发，慢老师把“构思”拆开，先把问题越问越具体，再想可以用什么办法解决。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "文献阅读的本质是我们扩展特定领域的认知方法",
        "url": "https://mp.weixin.qq.com/s/cqCDts0ZdGFTWXaVFXqHQg",
        "published_at": "2026-10-19T05:30:00+08:00",
        "article_type": "短文",
        "article_theme": "文献阅读",
        "summary": "读完一篇论文，你能不能复述作者做了什么、讲出自己的理解、说清哪一步能用到手头的研究？这篇从三个动作讲起，最后回到打开文献前最该先问自己的问题。",
        "date_status": "verified_wechat",
        "title_source": "opening_sentence",
    },
    {
        "title": "学生说想入局AI",
        "url": "https://mp.weixin.qq.com/s/Gvr1WopbLxqYK4RUoufxyQ",
        "published_at": "2026-10-18T09:43:17+08:00",
        "article_type": "长文",
        "article_theme": "学生培养与方向选择",
        "summary": "一名准备读研的学生想从原专业转到具身智能。慢老师借这次谈话，结合自己读到的产业研究报告，谈年轻人怎样判断一个新方向适不适合自己。",
        "date_status": "verified_wechat",
    },
    {
        "title": "看透本质的人，究竟看透了什么",
        "url": "https://mp.weixin.qq.com/s/R_a8w_hWv-dcQgpBAhcizA",
        "published_at": "2026-10-16T07:24:12+08:00",
        "article_type": "长文",
        "article_theme": "批判性思维",
        "summary": "同一件事，有人看得准，有人却让情绪牵着走。文章把外部世界的运行规律和我们心里对它的理解分开来讲，提醒自己多问一句，手头的事实能支持这个判断吗？",
        "date_status": "verified_wechat",
    },
    {
        "title": "AI 之后的大学究竟是怎样的？",
        "url": "https://mp.weixin.qq.com/s/Tx6HXZzEcFo30EsdoRZKfA",
        "published_at": "2026-10-15T07:18:30+08:00",
        "article_type": "长文",
        "article_theme": "大学教学",
        "summary": "当学生随时能问 AI 要到知识和例题，老师走进课堂还能给他们什么？慢老师借《人工智能之后的大学》讨论怎样把课堂时间更多留给分析、评价和创造。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 B06 环境化学解析",
        "url": "https://mp.weixin.qq.com/s/Uhbq56SFOdtH7WIhqlBeZw",
        "published_at": "2026-10-14T07:26:05+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · B06",
        "summary": "同样做污染物去除，研究重点在材料、反应界面，还是污染物在环境中的行为？文章梳理环境化学各分支和相邻代码的边界，帮准备申请的人对照自己的科学问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "一本可以治愈内在自洽的年度好书",
        "url": "https://mp.weixin.qq.com/s/MjDeGs1meNZDUfuQ5VhinQ",
        "published_at": "2026-10-13T11:12:39+08:00",
        "article_type": "长文",
        "article_theme": "读书与思考",
        "summary": "怎样判断一句听起来很有道理的话靠不靠谱？读田洪鋆的《漫话批判性思维》，慢老师抓住两个问题反复练习。前提可靠吗？即便前提可靠，真的能推出这个结论吗？",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 B05 材料化学解析",
        "url": "https://mp.weixin.qq.com/s/WbWGOk35x81_pLuhanWs0g",
        "published_at": "2026-10-11T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · B05",
        "summary": "做出了一种新材料，就一定适合投材料化学吗？慢老师逐项介绍 B05 下的研究方向，再与相邻代码比较，帮读者判断自己的工作主要在回答哪类问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "化学科学部B的9个二代码之前的关系是什么呢？",
        "url": "https://mp.weixin.qq.com/s/S-_16bwxLTU0-yg6rGpemQ",
        "published_at": "2026-10-10T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "化学科学部选码",
        "summary": "申请代码一个个都认识，放在一起却分不清边界。这篇把化学科学部的九个方向放到同一张图里，先看各自研究什么，再判断一项交叉课题的重点落在哪里。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然风向｜一个\"老\"方向，怎么又成了前沿？",
        "url": "https://mp.weixin.qq.com/s/ur-z_KURFT0QwVGTXl3Y_Q",
        "published_at": "2026-10-09T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "双清论坛与选题",
        "summary": "传热、传质都是化工老问题，为什么双清论坛还要专门讨论？慢老师从新兴化工体系里的传递调控谈起，看看研究对象换了以后，旧问题又多出了哪些难点。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 B04 化学测量学解析",
        "url": "https://mp.weixin.qq.com/s/x4R-nEX7jGAPtMjKAu54mA",
        "published_at": "2026-10-08T11:00:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · B04",
        "summary": "课题里用到了检测技术，什么时候才算在研究测量本身？这篇逐项解释化学测量学的研究范围，再拿相邻代码来比，帮助读者分清研究问题和实验手段。",
        "date_status": "verified_wechat",
    },
    {
        "title": "14 本书，看着像 5 个行业，其实只讲了一件事",
        "url": "https://mp.weixin.qq.com/s/Qzd9l6nLTSe60Kbi5jdSPA",
        "published_at": "2026-10-07T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "学者阅读方法",
        "summary": "读一位学者的作品，怎么从零散书名里看出她长期在追问什么？慢老师以田洪鋆的 14 本书为例，按时间梳理她关心的问题、写作方向和贯穿其中的思考方法。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 B02 催化与表界面化学解析",
        "url": "https://mp.weixin.qq.com/s/lqO1N31f9H70uJTWMDJuOA",
        "published_at": "2026-10-06T07:21:19+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · B02",
        "summary": "既做材料又做催化，申请代码该怎么选？这篇拆开催化与表界面化学的研究范围，帮助读者按自己最想解释的现象，比较 B02 和相邻方向。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 B09 能源化学解析",
        "url": "https://mp.weixin.qq.com/s/zhAUgmpsvs1GJ9My5KkYPQ",
        "published_at": "2026-10-05T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · B09",
        "summary": "课题用在能源领域，是否就该投 B09？文章梳理能源化学的各个研究方向和交叉边界，适合拿着自己的项目摘要逐项对照。",
        "date_status": "verified_wechat",
    },
    {
        "title": "读完这篇，你就能把“世界模型”跟人讲明白",
        "url": "https://mp.weixin.qq.com/s/1qhGCdmzV91DVudGqhB05A",
        "published_at": "2026-10-03T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 概念入门",
        "summary": "如果机器人做出一个动作，接下来周围会发生什么？文章从“先在脑子里试一遍”讲起，解释世界模型怎样利用已有观察来预测动作的后果。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然 F06 申请代码 2026 换新：变与不变，一次讲清",
        "url": "https://mp.weixin.qq.com/s/4FvsDeNh_Yf-4cT0UPRfpw",
        "published_at": "2026-10-02T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然申请代码 · F06",
        "summary": "之前熟悉的人工智能申请代码，在 2026 年的分类里还能对应上吗？这篇把新旧代码放在一起比较，梳理各分支的研究范围。实际申报时请对照当年基金委指南。",
        "date_status": "verified_wechat",
    },
    {
        "title": "我从基金委项目指南中学习到了这些",
        "url": "https://mp.weixin.qq.com/s/h8twA53EfjwQjwtHbNNZVw",
        "published_at": "2026-10-01T07:02:48+08:00",
        "article_type": "微信付费阅读",
        "article_theme": "基金指南阅读",
        "summary": "微信付费阅读。慢老师分享自己读基金委项目指南时的收获，具体读法和例子见微信原文。",
        "date_status": "verified_wechat",
    },
    {
        "title": "署了名，却连自己写了啥都不知道",
        "url": "https://mp.weixin.qq.com/s/cgO6buB91t-KiO-iEuHgNg",
        "published_at": "2026-09-30T18:14:17+08:00",
        "article_type": "长文",
        "article_theme": "论文署名与责任",
        "summary": "投稿后，如果主编请每位署名人单独讲讲这篇论文，有几个人能说清楚？文章从一次送审前的询问谈起，提醒合作者在投稿前核对自己的贡献和对论文的理解。",
        "date_status": "verified_wechat",
    },
    {
        "title": "关于AI助力国自然的资料汇总和梳理",
        "url": "https://mp.weixin.qq.com/s/Dm_RMMNwFr3fvoCG6njj0g",
        "published_at": "2026-09-29T11:01:00+08:00",
        "article_type": "长文",
        "article_theme": "国自然资料索引",
        "summary": "想回头找一篇讲立项依据的文章，却忘了题目。慢老师把过去关于 AI 辅助国自然申请的资料集中列出来，方便按需要回查。部分链接指向微信付费文章。",
        "date_status": "verified_wechat",
    },
    {
        "title": "一切好研究，都始于一个好问题",
        "url": "https://mp.weixin.qq.com/s/ggknLmNHLCPs7tzaivbFaQ",
        "published_at": "2026-09-27T10:50:42+08:00",
        "article_type": "图文",
        "article_theme": "提问与 AI",
        "summary": "给智能体列一张“批判性思维清单”，就能帮我们问出好问题吗？慢老师从自己的尝试谈起，回到提问、前提和判断，讨论怎样把思考的方法放进科研对话。",
        "date_status": "verified_wechat",
    },
    {
        "title": "中秋晨记｜这个问题你在国自然中遇见了吗？",
        "url": "https://mp.weixin.qq.com/s/X7gE0sCL8chcoBQkAAqYAQ",
        "published_at": "2026-09-25T06:06:15+08:00",
        "article_type": "图文",
        "article_theme": "目标导向选题",
        "summary": "一位读者发现，自己一直在拿手头的研究去套行业难题。这则中秋随笔讲她怎么换了个顺序，先弄明白实际工作中卡在哪里，再看自己的研究能回答哪一部分。",
        "date_status": "verified_wechat",
    },
    {
        "title": "好的科学问题，从来不是天上掉下来的——新基石50²论坛",
        "url": "https://mp.weixin.qq.com/s/N5FQTWZaRLGCUb-HcRr4bA",
        "published_at": "2026-09-24T12:46:14+08:00",
        "article_type": "长文",
        "article_theme": "科学问题从哪里来",
        "summary": "一个好问题是怎样在长期研究中浮现的？文章整理新基石论坛上几位科学家的讨论，谈怎样盯住领域里迟迟攻不下的难点，也给意外发现留下时间。",
        "date_status": "verified_wechat",
    },
    {
        "title": "慢老师读肯学君：教创赛到底在考什么？",
        "url": "https://mp.weixin.qq.com/s/gyCwNpuy9MSnm-RDeKku7g",
        "published_at": "2026-09-23T12:17:57+08:00",
        "article_type": "长文",
        "article_theme": "教学创新大赛",
        "summary": "选哪门课参赛、报告写什么、课堂实录怎么拍？慢老师从“肯学君”的备赛经验入手，把这些环节放在一起来看，帮第一次参赛的老师找到准备的起点。",
        "date_status": "verified_wechat",
    },
    {
        "title": "教创赛备赛，慢老师推荐这五位老师和他们的书",
        "url": "https://mp.weixin.qq.com/s/dNEdNV73MNWZWBza1hpGvw",
        "published_at": "2026-09-22T17:40:57+08:00",
        "article_type": "长文",
        "article_theme": "教学创新大赛",
        "summary": "接到参赛通知，先读什么、向谁学？文章把五位老师的实践经验、相关书籍和公众号整理在一起，方便从自己的备赛难点出发挑着读。",
        "date_status": "verified_wechat",
    },
    {
        "title": "听窦贤康主任讲话小感：一个基金委主任，为什么要花两周去数论文",
        "url": "https://mp.weixin.qq.com/s/4ybsFnkuV7L7ZFF9kDIrYQ",
        "published_at": "2026-09-20T17:30:18+08:00",
        "article_type": "长文",
        "article_theme": "科研评价",
        "summary": "一次论坛发言前，为什么要花两周时间逐篇核对论文？慢老师结合窦贤康在新基石论坛上的讲话，聊科研评价、人才培养，以及数字背后值得追问的问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "如何找到想做的事skills分享",
        "url": "https://mp.weixin.qq.com/s/wVPwn7SoPPdgmM_c5MgjbA",
        "published_at": "2026-09-19T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "选题与职业选择",
        "summary": "想做什么一时答不上来，可以先回想哪些事没人催也愿意做，哪些细节你比别人更容易注意到。慢老师借八木仁平的书和配套工具，带读者梳理兴趣、长处和在意的事。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然申请代码怎么选？慢老师和您聊聊",
        "url": "https://mp.weixin.qq.com/s/6UwV4NuIZDifVKqr-rBJ6Q",
        "published_at": "2026-09-17T13:18:05+08:00",
        "article_type": "长文",
        "article_theme": "国自然选码",
        "summary": "同样做纳米材料，研究催化机理和研究材料本身，选码思路有什么不同？慢老师分享自己怎样参考有经验的同行意见，再对照课题真正要解释的科学问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "慢老师读《与生命和解》小感：余闲里，才藏着生命真正的答案",
        "url": "https://mp.weixin.qq.com/s/_fNlaMrodcg71WLgGHlpxg",
        "published_at": "2026-09-15T11:00:00+08:00",
        "article_type": "长文",
        "article_theme": "读书与生活",
        "summary": "好不容易闲下来，反而担心自己落后了。慢老师从朋友的经历谈到《与生命和解》，聊科研工作者为什么很难放心休息，以及留一点空闲对自己意味着什么。",
        "date_status": "verified_wechat",
    },
    {
        "title": "读者问：手机如何远程控制Codex/Claude Code-Paseo",
        "url": "https://mp.weixin.qq.com/s/Pw27OfyzfUoVg0_eUfih7g",
        "published_at": "2026-09-14T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 工具实践",
        "summary": "散步时想到一个问题，怎样接着和电脑里正在工作的智能体讨论？文中记录慢老师当时用 Paseo 在手机上连接 Codex 和 Claude Code 的体验，适合想了解使用场景的读者。",
        "date_status": "verified_wechat",
    },
    {
        "title": "分享一个慢老师的开题报告修改技能",
        "url": "https://mp.weixin.qq.com/s/PUKdIDRt4JvYkuaEo7_rVQ",
        "published_at": "2026-09-13T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "开题报告与指导",
        "summary": "导师改开题报告，从哪里开始最管用？这个工具先检查选题、科学问题和实验设计是否对应，再给原稿加批注，核对报告与答辩幻灯片里的说法是否一致。",
        "date_status": "verified_wechat",
    },
    {
        "title": "GPT-6 Astra 来了，推理等级怎么选？我的智能体课程还能跟上吗？",
        "url": "https://mp.weixin.qq.com/s/6Of8VhN-g3RJ9pg_ocUepQ",
        "published_at": "2026-09-11T17:28:28+08:00",
        "article_type": "长文",
        "article_theme": "AI 模型使用",
        "summary": "整理一篇论文的要点和推敲一个复杂课题，需要把推理等级开到同一档吗？慢老师按工作难度举例，回应模型更新后，原来学过的智能体用法哪些还能接着用。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然中的科学问题",
        "url": "https://mp.weixin.qq.com/s/h68QbJgPNwaiEI-ThWjzzQ",
        "published_at": "2026-09-08T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "科学问题凝练",
        "summary": "“怎样把性能做得更好”是一个待解决的任务，背后还有什么规律没有弄清？六张图帮助申请人区分技术、工程和临床上的困难与值得研究的科学问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "慢老师·国自然过往三年立项检索技能",
        "url": "https://mp.weixin.qq.com/s/8DF8k6YfYTRQWR3SrB8NEw",
        "published_at": "2026-09-07T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "国自然立项检索",
        "summary": "查到往年立项后，怎样留下日后能复核的出处？文中介绍把题目、负责人、单位、类别、代码和原始链接整理到一张表里的方法，也讲新名单来了怎样补充和去重。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然申请：6 句说到心坎里的话",
        "url": "https://mp.weixin.qq.com/s/md67jHTlvO6MCQ5I5fV7mg",
        "published_at": "2026-09-06T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "申请书自查",
        "summary": "申请书厚厚一叠，评审最先能记住什么？慢老师用六句话提醒读者，回头检查自己的研究积累、要回答的科学问题和创新做法，能不能在短时间内讲明白。",
        "date_status": "verified_wechat",
    },
    {
        "title": "Claude Code-9月14日额度调整明升暗降",
        "url": "https://mp.weixin.qq.com/s/FKSQR3_wO6Z1318r4HAxgw",
        "published_at": "2026-09-04T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "AI 工具用量",
        "summary": "基础额度上调，实际能用的量为什么反而可能变少？这篇回看 2026 年 9 月的调整，把基础额度和临时赠送分开算。文中的额度属于当时的记录。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然是果：底子是根，圈子是茎",
        "url": "https://mp.weixin.qq.com/s/4fH0lBwh8u7hRjKj1dM2Yw",
        "published_at": "2026-09-03T05:30:00+08:00",
        "article_type": "图文",
        "article_theme": "研究积累",
        "summary": "交完申请书，接下来几个月除了等结果还能做什么？慢老师借种葫芦的故事，谈怎样继续做实验、检验创新想法，并从同行交流中找到下一步值得追的问题。",
        "date_status": "verified_wechat",
    },
    {
        "title": "硕士、跨方向、没经费：她投了 6 年国自然，今年中了",
        "url": "https://mp.weixin.qq.com/s/U1v3WCnzkaJlZtyXlLFpqQ",
        "published_at": "2026-09-01T11:00:00+08:00",
        "article_type": "长文",
        "article_theme": "科研成长",
        "summary": "一位跨方向工作的硕士，前几年几乎没有实验经费，仍坚持申请了六年。慢老师根据她的来信，记录这段漫长的准备经历，也写给在资源有限的条件下做科研的人。",
        "date_status": "verified_wechat",
    },
    {
        "title": "我做了个慢老师国自然选题科研侦察兵技能",
        "url": "https://mp.weixin.qq.com/s/kStncz5b440azz_89QErSA",
        "published_at": "2026-08-31T05:30:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 辅助选题",
        "summary": "先定题目再去找政策，很容易把国家需求写得牵强。文中用具体课题演示怎样让智能体分开查政策、正式指南、会议讨论和既有立项，再回到原始出处做判断。",
        "date_status": "verified_wechat",
    },
    {
        "title": "我不想要一个总夸我国自然选题好的智能体",
        "url": "https://mp.weixin.qq.com/s/vz_bQvr1vhr0MWwFymEwUg",
        "published_at": "2026-08-29T11:30:00+08:00",
        "article_type": "长文",
        "article_theme": "AI 与科学判断",
        "summary": "加了磁场，锂回收率提高了。仅凭这组结果，能认定是界面传质发生了变化吗？慢老师用一个读者案例，讲怎样请 AI 挑出推断中的漏洞，再决定下一组实验做什么。",
        "date_status": "verified_wechat",
    },
    {
        "title": "计算机、医学、地学都能学吗？这套科研智能体课真正适合谁",
        "url": "https://mp.weixin.qq.com/s/KymlwBBJxilOT8hQG8Gggg",
        "published_at": "2026-08-21T05:31:00+08:00",
        "article_type": "长文",
        "article_theme": "科研智能体课程",
        "summary": "不同学科的老师能从同一门智能体课程里用到什么？这篇把课程介绍、课表、学习方法和实际案例汇在一起，方便读者先拿自己的科研任务对照，再判断是否适合。",
        "date_status": "verified_wechat",
    },
    {
        "title": "国自然放榜后，我想说几句实话",
        "url": "https://mp.weixin.qq.com/s/0uQVAg-NdX85-9uAIBYSdA",
        "published_at": "2026-08-28T07:16:26+08:00",
        "article_theme": (
            "从国自然放榜后的真实分化切入，讨论年龄段名额感受、情绪消化，"
            "以及尽早铺开 2027 年选题构思。"
        ),
        "summary": (
            "文章回看放榜后的不同结果：有人等待七年圆梦，也有成熟本子停在最后一步。"
            "作者提醒扩容名额未必平均落到 35—45 岁群体，与其长期消化情绪，"
            "不如尽早启动 2027 年构思，因为国自然项目的上限更取决于选题而不是文字技巧。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "开学季，关于国自然和文献的几句碎碎念",
        "url": "https://mp.weixin.qq.com/s/uKhmZOUyO6wPWBs38ptUXg",
        "published_at": "2026-08-26T07:09:55+08:00",
        "article_theme": (
            "面向新学期和新入校硕博，讨论如何把文献从“点”读成“线”，"
            "并在落笔前想透科学问题与创新。"
        ),
        "summary": (
            "文章提醒科研起步要先系统读文献：只读成点，只能理解已经发生的；"
            "把科学问题与创新的发展脉络读成线，才可能看到下一步。"
            "顶刊 SCI 和国自然真正“掐尖”的是独特想法，高手往往先把项目和灵魂想透，"
            "再处理文字表达。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "国自然最核心的ABC",
        "url": "https://mp.weixin.qq.com/s/y5rXCcMuJsw2ZP-i7yw7vQ",
        "published_at": "2026-08-24T05:30:00+08:00",
        "article_theme": "用 ABC 框架概括国自然选题的三个核心：扎根自身特色、识别科学问题、形成创新。",
        "summary": "文章用三项简洁框架概括国自然的核心：A 是自己扎根的特色，B 是科学问题，C 是创新。",
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "国自然结果前夕，我们聊点别的",
        "url": "https://mp.weixin.qq.com/s/ULEYFlMEaH3K1vbJ88vKUA",
        "published_at": "2026-08-22T05:30:00+08:00",
        "article_theme": (
            "在国自然结果公布前，讨论怎样判断一个科研选题是否值得继续投入五年，"
            "以及特色方向为何不能只在抽屉里预设。"
        ),
        "summary": (
            "文章从 Nature 首席编辑谈退稿的一句话和孟岩的投资箴言切入，"
            "把问题落在“这个国自然选题，究竟值不值得再押五年”。"
            "文中还借一根针在空间里转过的一百年，继续讨论科研选题与特色方向。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "她今年没再搜国自然的邪修",
        "url": "https://mp.weixin.qq.com/s/Q2YT4fqDLJ0Y_1rgvb-dSA",
        "published_at": "2026-08-20T08:08:13+08:00",
        "article_theme": (
            "从一位读者连续两年准备国自然的变化切入，讨论智能体体系化学习、"
            "科研效率与长期积累的关系。"
        ),
        "summary": (
            "文章从一位读者的自述切入：去年她刷遍全网寻找国自然申请的“邪修”，"
            "今年在智能体体系化学习之后，选择安静做短期看不出用处的积累。"
            "文章把这种变化解释为把根往下扎一年，也提醒科研人别让效率挤掉长期功夫。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "关键词学习法技能深度解读《国家自然科学基金项目申请攻略（第2版）》",
        "url": "https://mp.weixin.qq.com/s/15vcMF0yAlE_KglWdX2L8Q",
        "published_at": "2026-08-18T12:04:06+08:00",
        "article_theme": (
            "用关键词学习法技能深度拆解《国家自然科学基金项目申请攻略（第2版）》，"
            "展示从书籍 PDF 到结构化解读的方法。"
        ),
        "summary": (
            "文章以《2026年暑期智能体助力科研》课程中的关键词学习法为入口，"
            "演示将《国家自然科学基金项目申请攻略（第2版）》PDF 交给智能体技能，"
            "生成思维导图与结构化解读。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "SCI大综述更新V4-20260816",
        "url": "https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ",
        "published_at": "2026-08-17T05:30:00+08:00",
        "article_theme": (
            "将 SCI 综述手册迭代为适配 Claude Code 和 Codex 的 V4 技能，"
            "梳理更新后的综述工作流。"
        ),
        "summary": (
            "文章宣布 SCI 大综述技能 V4 上线；相较 2025 年 12 月 25 日的 V3，"
            "本次重点是把综述手册更新为适配 Claude Code 与 Codex 等智能体的技能，"
            "并展示其内容和步骤。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "智能体助力科研课程的卡片版本",
        "url": "https://mp.weixin.qq.com/s/CFY_am3Fl0GaJizfDr60wg",
        "published_at": "2026-08-16T05:30:00+08:00",
        "article_theme": "以卡片形式整理《智能体助力科研》课程内容，作为课程导航与查阅入口。",
        "summary": "《智能体助力科研》课程的详细卡片，请您查收。",
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "六个字，把我准备这门课的心情说完了",
        "url": "https://mp.weixin.qq.com/s/aXCLWhYMMDdrrbhhc13oZg",
        "published_at": "2026-08-15T10:03:18+08:00",
        "article_theme": "从学员留言与电子笔记切入，回看《暑期智能体助力科研》的课程设计与学习反馈。",
        "summary": (
            "立秋之后，《暑期智能体助力科研》上线后陆续收到学员留言和密集的电子笔记；"
            "文章借这些反馈回看课程线索，也提醒读者假期尚有时间把课程方法真正打通。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "18.5小时112节，完整《暑期智能体助力科研》课程表放出来了",
        "url": "https://mp.weixin.qq.com/s/NxMwFPWGczG2Paj-6xafMg",
        "published_at": "2026-08-14T07:24:30+08:00",
        "article_theme": "公开《暑期智能体助力科研》的完整课程表，帮助读者了解课程模块与学习范围。",
        "summary": (
            "文章公布《暑期智能体助力科研》的完整课程标题，并把课程学习与新一轮科学问题、"
            "既有文献积累和智能体方法训练连接起来。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "《暑期智能体助力科研》课程如何学习呢？",
        "url": "https://mp.weixin.qq.com/s/0eUdK5RsvDAUrcc2q11-YQ",
        "published_at": "2026-08-12T19:03:10+08:00",
        "article_theme": "分享《2026年暑期智能体助力科研》的课程学习方法与使用心得。",
        "summary": "慢老师分享《2026年暑期智能体助力科研》课程如何学习的一点心得。",
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "这门在脑子里盘旋了三个月的智能体助力科研的课，终于录完了",
        "url": "https://mp.weixin.qq.com/s/Ef-6FVsDsNJMxY76yQ8ClQ",
        "published_at": "2026-08-11T17:35:27+08:00",
        "article_theme": "回顾三个月的备课与录制过程，梳理智能体助力科研课程的形成。",
        "summary": "慢老师分享自己筹备三个月并完成智能体助力科研课程录制后的思考。",
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "写在看完《AI领导力》的这一天",
        "url": "https://mp.weixin.qq.com/s/vPy_ROOrBtHM0YrEN9MHnQ",
        "published_at": "2026-08-10T09:28:46+08:00",
        "article_theme": "从《AI领导力》与课程备课出发，思考科研人在智能体时代的方法、角色和判断责任。",
        "summary": (
            "文章在读完《AI领导力》和完成智能体助力科研课程备课的节点，围绕 Method、Mindset、"
            "Making、1+N 与 AI First，反思科研人如何带着方向感、审美和复盘能力使用智能体。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "看书发现一个好方法，怎样把它做成自己的 Skill呢？",
        "url": "https://mp.weixin.qq.com/s/9oMn0A9o1PppOnkcNVI9Jg",
        "published_at": "2026-08-09T05:30:00+08:00",
        "article_theme": "把《AI领导力》中的关键词学习法转译为有触发、输入、输出和验收边界的 Skill。",
        "summary": (
            "AI 工具变化很快，提问、访谈、阅读和归纳等原技能却不会轻易过时。"
            "文章以关键词学习法为例，演示怎样把书中的方法沉淀成自己的 Skill。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "同一个顶刊 SCI 项目开了很多对话，怎样让 Codex 不重头来？",
        "url": "https://mp.weixin.qq.com/s/19KZ6tMxERoUbzoyN33kQg",
        "published_at": "2026-08-08T08:33:06+08:00",
        "article_theme": "用 Memories、AGENTS.md 和项目进度记录，让同一 SCI 项目的多个 Codex 对话连续交接。",
        "summary": (
            "文章说明同一项目中的多个对话可以访问共同文件，却不会自动继承上一轮完整上下文；"
            "建议用 Memories 保留熟悉感，用 AGENTS.md 和《SCI项目进度与决策记录.md》保留确定性。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "和智能体沟通时，如何调用思维模型？《AI领导力》读书笔记",
        "url": "https://mp.weixin.qq.com/s/P8w2K70s2qCeD27b2_01hA",
        "published_at": "2026-08-06T08:00:00+08:00",
        "article_theme": "借《AI领导力》讨论如何用思维模型组织与智能体的沟通、分析和判断。",
        "summary": (
            "文章从《AI领导力》的阅读体验切入，关注的不是几个漂亮提示词或模型强弱，"
            "而是如何在与智能体沟通时调用思维模型。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "好科学问题，往往长在我们扎根的地方",
        "url": "https://mp.weixin.qq.com/s/E5NTz_XqV64EcucZlll1pQ",
        "published_at": "2026-08-05T05:30:00+08:00",
        "article_theme": "从长期扎根的特色领域 A 中凝练科学问题 B，再用有证据链的创新 C 回答问题。",
        "summary": (
            "文章以《Nature Human Behaviour》关于好研究问题的短评为引子，说明 A、B、C 的关系，"
            "并用三问帮助科研人检查特色领域、科学问题、创新与证据链是否彼此咬合。"
        ),
        "date_status": "user_confirmed_article",
        "date_label": "用户确认的公众号文章",
    },
    {
        "title": "硕士博士大论文修改技能V1.1，请查收哈",
        "url": "https://mp.weixin.qq.com/s/d5JUCR6p5lll6Zc6Vxklvg",
        "published_at": "2026-07-25T05:30:00+08:00",
        "article_theme": (
            "把硕博大论文修改拆成可调用 Skill V1.1：先读取学校模板，再检查主线、证据、结构、数据与交付质量。"
        ),
        "summary": (
            "微信付费文章的公开预览显示，这次升级围绕学校正式模板、论文主线、数据与单位、"
            "证据链、目录和公式以及最终交付质量组织修改流程；未公开的付费正文不作延伸概括。"
        ),
    },
    {
        "title": "别急着给智能体塞满技能：先装好两个元技能",
        "url": "https://mp.weixin.qq.com/s/0H8yEYDuZepfDGSECWDsag",
        "published_at": "2026-07-24T07:18:00+08:00",
        "article_theme": (
            "技能不是越多越好：先用 find-skills 找候选，再用 Snyk Agent Scan 做来源与安全检查。"
        ),
        "summary": (
            "文章建议先定义真实需求，再寻找候选技能，最后核查来源、权限和安全风险。"
            "两个元技能的价值，是把“找技能”和“装前审查”变成稳定入口。"
        ),
    },
    {
        "title": "一个社科老师讲\"故事化\"，理工科人要不要听？——慢老师读《写作是门手艺》小感",
        "url": "https://mp.weixin.qq.com/s/kh3HWqAcLY7F_jGzgXCtqA",
        "published_at": "2026-07-23T11:00:00+08:00",
        "article_theme": (
            "科研写作的故事化不是编故事，而是用定位、提炼、剪裁和展示，把证据组织成可信、易懂且有张力的论证。"
        ),
        "summary": (
            "文章从理工科科研写作的真实疑问出发，说明故事化要同时守住趣味、可理解性和可信度，"
            "并通过定位、提炼、剪裁、展示和情绪弧线让研究问题与证据更容易被读者理解。"
        ),
    },
    {
        "title": "顶刊SCI论文手册用户的新福利（一个技能）",
        "url": "https://mp.weixin.qq.com/s/pLfanzP5Zw9GLZmCbv0VJw",
        "published_at": "2026-07-22T18:11:00+08:00",
        "article_theme": (
            "把顶刊 SCI 手册升级为可调用技能，一次生成模块化解读、Word、PPTX、PDF、逐字稿、彩排提纲和 MP3。"
        ),
        "summary": (
            "文章介绍顶刊 SCI 论文手册用户可使用的新技能，并明确列出七类交付物："
            "13 模块 Markdown、Word、PPTX、PDF、逐字稿、彩排提纲和独立 MP3。"
        ),
    },
    {
        "title": "Codex 或 Claude Code 里fork如何使用呢？",
        "url": "https://mp.weixin.qq.com/s/f2MNdWHvfO6k1bE1tJ81Hw",
        "published_at": "2026-07-21T05:30:00+08:00",
        "article_theme": (
            "用 Fork 围绕同一科研问题并行比较机制创新、方法创新与工程性能路线，再用同一标准回收最优方案。"
        ),
        "summary": (
            "文章用科研路线比较解释 Fork：先保留共同起点，再分支尝试不同方案，"
            "用同一套评价标准比较，最后把最优结论和产物回收到主线，并注意文件输出目录隔离。"
        ),
    },
    {
        "title": "慢老师读《写作是门手艺》WSPC 的一点体会：写作要倒着来",
        "url": "https://mp.weixin.qq.com/s/bZMlvXdAZNC5UcMXmyhtiQ",
        "published_at": "2026-07-20T05:30:00+08:00",
        "article_theme": (
            "科研写作要倒着来：先明确核心概念，再提出问题、组织材料，最后动笔，即 C→P→S→W。"
        ),
        "summary": (
            "文章把《写作是门手艺》的 WSPC 重新理解为 C→P→S→W："
            "先想清楚核心概念和科学问题，再围绕问题选择材料、搭结构，最后才进入文字表达。"
        ),
    },
    {
        "title": "从选题到结题全程陪你：我把教改手册重做成了技能",
        "url": "https://mp.weixin.qq.com/s/XgadaOQ2fVVc1wExZQnLfg",
        "published_at": "2026-07-15T05:30:00+08:00",
        "article_theme": (
            "把教改申报与结题流程重做成可调用 Skill：让选题、模板、证据积累和结题材料形成连续工作流。"
        ),
        "summary": (
            "这篇文章说明慢老师把教改手册重做成技能系统，围绕教改申报到结题的全过程，"
            "让工具记住真实模板，帮助科研人持续积累证据、组织材料并推进结题。"
        ),
    },
    {
        "title": "Codex 把 5 小时限制拆了，趁现在",
        "url": "https://mp.weixin.qq.com/s/WZO8sfTCxR8A7lgIGL-OrQ",
        "published_at": "2026-07-13T07:22:10+08:00",
        "article_theme": (
            "围绕 Codex 使用限制和额度变化，提醒科研人趁工具窗口期整理长任务、批量任务和工作流资产。"
        ),
        "summary": (
            "这篇文章记录 Codex 相关使用限制变化带来的短期窗口，提示科研人把长任务、"
            "批量处理和可复用工作流尽快沉淀下来，避免只把工具当作临时聊天入口。"
        ),
    },
    {
        "title": "让 Codex 记住你：科研人必须掌握的三套记忆系统",
        "url": "https://mp.weixin.qq.com/s/8LWjXFwJYGnO6_9OKZgW9A",
        "published_at": "2026-07-13T05:30:00+08:00",
        "article_theme": (
            "科研人使用 Codex 的三套记忆系统：把个人偏好、项目规则和反复踩坑的稳定流程分层沉淀。"
        ),
        "summary": (
            "这篇文章从 Codex 容易忘记上下文的真实体验出发，讲清科研人应该如何区分全局偏好、"
            "项目规则和可复用流程记忆，让智能体逐步理解自己的工作方式。"
        ),
    },
    {
        "title": "读者问，第六版顶刊SCI究竟做了哪些升级呢？",
        "url": "https://mp.weixin.qq.com/s/3I8eZ-dz_gQOLSiIyqfbiw",
        "published_at": "2026-07-10T11:00:00+08:00",
        "article_theme": (
            "顶刊 SCI 写作手册第六版升级解读：从一本 Word 手册，变成 Claude Code、Codex "
            "可调用的论文全生命周期写作技能。"
        ),
        "summary": (
            "第六版把 SCI 写作手册从一本 Word，做成了能被 Claude Code、Codex 调用的技能。"
            "它先建论文档案替你记住主线，用研究雷达从六个维度判断方向值不值得做，"
            "再按论文全生命周期一路陪你写。四个重点升级、一张触发语速查、投稿前自审都在里面。"
        ),
    },
    {
        "title": "《写作是门手艺》核心逻辑梳理",
        "url": "https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ",
        "published_at": "2026-07-09T12:00:00+08:00",
        "article_theme": (
            "科研写作如何从作文思维转向知识生产：用《写作是门手艺》梳理论文写作的底层逻辑。"
        ),
        "summary": (
            "很多研究生写论文卡住，不是不会写字，而是还停在作文思维。"
            "本文用《写作是门手艺》十篇地图，拆解科研写作如何从表达自我走向生产知识。"
        ),
    },
    {
        "title": "认识自己这件事，也可以让 Codex/Claude Code 帮我们照一照",
        "url": "https://mp.weixin.qq.com/s/iWltAp671aETBDfJ6_ZL5g",
        "published_at": "2026-07-09T11:59:00+08:00",
        "article_theme": (
            "把 AI 当作工作流镜子：用 Codex/Claude Code 梳理自己的科研任务、模板、Skill 与记忆边界。"
        ),
        "summary": (
            "这篇文章提醒科研人，Codex/Claude Code 不只是写稿工具，也能成为工作流镜子，"
            "帮助我们梳理常做任务、模板、清单、Skill 与记忆边界，在使用 AI 中更清楚地认识自己，"
            "沉淀属于自己的科研方法。"
        ),
    },
    {
        "title": "已购用户请查收：顶刊 SCI 写作手册第六版，正式以技能形式更新",
        "url": "https://mp.weixin.qq.com/s/OLsdBnQ_BwGkBUFeRO-Cpg",
        "published_at": "2026-07-07T05:30:00+08:00",
        "article_theme": (
            "顶刊 SCI 写作手册第六版升级为可调用 Skill：把论文写作流程沉淀成智能体工作流。"
        ),
        "summary": (
            "这篇文章说明顶刊 SCI 写作手册第六版已升级为可被 Claude Code、Codex "
            "以及其他智能体调用的技能系统，把科学问题、创新点、期刊画像、图布局、"
            "参考文献核证、投稿自审和返修转投串成完整论文工作流。"
        ),
    },
    {
        "title": "演示一次就变成 Skill，我当场就羡慕了-一个好用的插件",
        "url": "https://mp.weixin.qq.com/s/JUK76dFQdVQ3BtjZBi4_wQ",
        "published_at": "2026-07-06T11:01:02+08:00",
        "article_theme": (
            "Record & Replay 把重复演示变成可复用 Skill：给科研报销、结题、归档等流程做自动化模板。"
        ),
        "summary": (
            "这篇文章从朋友用 Codex 报劳务费的现场演示说起，解释 Record & Replay "
            "如何把重复流程沉淀成可复用 Skill。对科研人的报销、结题、归档等重复工作很有参考价值。"
        ),
    },
    {
        "title": "科研人为什么要读《写作是门手艺》",
        "url": "https://mp.weixin.qq.com/s/Gsi_Jxjm0KABuGEfuE-gPA",
        "published_at": "2026-07-05T11:00:20+08:00",
        "summary": (
            "这篇文章把写作从天赋拉回到手艺，提醒科研人写作不是站在高处表达正确，"
            "而是在材料、读者和自己之间一遍遍把事情想清楚。"
        ),
    },
    {
        "title": "从一个撇号说起：科研人用 AI，不能只看好不好用",
        "url": "https://mp.weixin.qq.com/s/_D4yz4915Tu7qVmjKV34lw",
        "published_at": "2026-07-04T11:00:00+08:00",
        "summary": (
            "这篇文章从 Claude Code 隐藏识别代码被移除说起，提醒科研人使用 AI 工具时，"
            "不仅要看效果，也要看入口来源、权限范围、数据脱敏、操作留痕和可追溯性。"
        ),
    },
    {
        "title": "我做了一个 AI+科研雷达：既看国家研究方向，也看 AI 最新变化",
        "url": "https://mp.weixin.qq.com/s/VSJUFEYtfl6dLnfEDVcQHA",
        "published_at": "2026-07-03T05:30:00+08:00",
        "summary": (
            "很多科研人一边问国自然选题从哪来，一边问 AI 工具怎么选。"
            "其实这两件事都需要同一种能力，科研雷达。慢老师做的 AI+科研雷达，"
            "不是让大家多刷信息，而是把公开信号转译成可执行的选题判断和工具决策。"
        ),
    },
    {
        "title": "用中转服务访问 Claude 的朋友，请注意",
        "url": "https://mp.weixin.qq.com/s/WlN2ncbniAHgbh-oGUibCQ",
        "published_at": "2026-07-02T07:51:06+08:00",
        "summary": (
            "今早一位读者告诉我账号被封了，群里也有人反馈同样的情况。"
            "刚好看到一篇技术分析，有开发者拆开了 Claude Code 的代码，"
            "发现它会悄悄检查我们是不是通过中转服务在用。"
            "检查方式藏在一行日期文本的撇号里，肉眼完全看不出来，"
            "但每条请求都带着这个隐形标记。"
        ),
    },
    {
        "title": "专利事务所真正值钱的地方，就两个字",
        "url": "https://mp.weixin.qq.com/s/4Ts9LjEq1jexG0A2CUSmyA",
        "published_at": "2026-07-01T12:00:00+08:00",
        "summary": (
            "老师问我，AI 智能体这么厉害了，专利是不是可以自己申请不用找事务所了？"
            "可以少找，但不能不找。智能体能替我们整理材料、写初稿、跑检索，"
            "但事务所真正值钱的地方只有两个字。这两个字决定了我们的专利能不能授权、"
            "保护范围大不大、会不会被别人无效掉。"
        ),
    },
    {
        "title": "我用 Codex 管书稿项目的第一条经验：先别让它动文件",
        "url": "https://mp.weixin.qq.com/s/HuCpOPa38n6bfciXS8JBpQ",
        "published_at": "2026-06-30T05:30:39+08:00",
        "summary": "这篇文章提醒科研写作和书稿项目中，先让 Codex 帮你理解结构、列计划、确认风险，再决定是否动文件。",
    },
    {
        "title": "审别人的稿子，才是最快的写作训练-慢老师的技能",
        "url": "https://mp.weixin.qq.com/s/ymxMnNTiBjgcfBZh6vXVEQ",
        "published_at": "2026-06-29T05:30:47+08:00",
        "summary": "这篇文章讲如何通过审读他人的稿子训练自己的写作判断，适合科研写作和论文修改场景。",
    },
    {
        "title": "那些离开高校的人，并没有把学术还回去",
        "url": "https://mp.weixin.qq.com/s/2QdYvG0sZlgnwx3rps-6og",
        "published_at": "2026-06-28T10:56:58+08:00",
        "summary": "这篇文章讨论离开高校之后，学术训练、研究视角和表达能力如何继续留在个人工作方式里。",
    },
    {
        "title": "原来 Cover Letter 里还可以放图",
        "url": "https://mp.weixin.qq.com/s/dB9WjxcQQm3GVm_oPLVbJg",
        "published_at": "2026-06-25T05:31:07+08:00",
        "summary": "这篇文章围绕 SCI 投稿 Cover Letter 写作，提示可以用图更清楚地呈现文章亮点和审稿人需要快速理解的信息。",
    },
    {
        "title": "慢教授科研江湖近一周文章（用户确认）",
        "url": "https://mp.weixin.qq.com/s/b8yqugVgQ-wS3lCDIKmiFg",
        "published_at": "2026-06-30T12:00:00+08:00",
        "summary": "这是用户确认的慢教授科研江湖近一周微信原文链接。当前公开抓取无法读取标题，先作为已确认近一周文章保留。",
    },
)
CURATED_AI_MEDIA_FEEDS: tuple[dict[str, Any], ...] = (
    {
        "title": "The Decoder AI News",
        "xml_url": "https://the-decoder.com/feed/",
        "html_url": "https://the-decoder.com/",
        "max_entries": 10,
    },
    {
        "title": "TechCrunch AI",
        "xml_url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "html_url": "https://techcrunch.com/category/artificial-intelligence/",
        "max_entries": 8,
    },
    {
        # The Verge's AI topic RSS endpoint is not currently public/stable;
        # keep the all-site RSS behind strict title-level AI filtering.
        "title": "The Verge",
        "xml_url": "https://www.theverge.com/rss/index.xml",
        "html_url": "https://www.theverge.com/ai-artificial-intelligence",
        "include_keywords": "ai,artificial intelligence,openai,anthropic,claude,chatgpt,gpt,gemini,llm,agent,copilot",
        "max_entries": 6,
        "strict_title_filter": True,
    },
    {
        "title": "MarkTechPost Research",
        "xml_url": "https://www.marktechpost.com/feed/",
        "html_url": "https://www.marktechpost.com/",
        "include_keywords": "paper,research,arxiv,benchmark,dataset,model,llm,agent,diffusion,transformer,multimodal,reasoning,inference,training,open-source",
        "max_entries": 6,
        "strict_title_filter": True,
        "research_only": True,
    },
    {
        "title": "VentureBeat AI",
        "xml_url": "https://venturebeat.com/category/ai/feed",
        "html_url": "https://venturebeat.com/category/ai/",
        "max_entries": 8,
    },
    {
        "title": "Artificial Intelligence News",
        "xml_url": "https://www.artificialintelligence-news.com/feed/",
        "html_url": "https://www.artificialintelligence-news.com/",
        "max_entries": 8,
    },
    {
        "title": "Claude Code Releases",
        "xml_url": "https://github.com/anthropics/claude-code/releases.atom",
        "html_url": "https://github.com/anthropics/claude-code/releases",
        "max_entries": 6,
    },
)
AIBREAKFAST_JINA_URL = "https://r.jina.ai/https://aibreakfast.beehiiv.com/"
AIHOT_ITEMS_API_URL = "https://aihot.virxact.com/api/public/items"
AIHOT_MIN_SCORE = 60
AIHOT_API_TAKE = 100
AIHOT_API_MAX_PAGES = 5
AIHOT_API_UA = f"{BROWSER_UA} aihot-skill/0.2.0 AI-News-Radar/0.7"
AIHOT_FEED_URL = "https://aihot.virxact.com/feed.xml"
AIHOT_FALLBACK_FEED_URLS = (
    "https://aihot.virxact.com/rss.xml",
    "https://aihot.virxact.com/feed",
    "https://aihot.virxact.com/feed/daily.xml",
)
FOLLOW_BUILDERS_FEED_BASE = "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main"
HN_ALGOLIA_URL = "https://hn.algolia.com/api/v1/search_by_date"
HN_ALGOLIA_QUERIES: tuple[str, ...] = (
    "OpenAI",
    "Anthropic",
    "Claude Code",
    "Claude",
    "Gemini",
    "Google AI",
    "DeepSeek",
    "Qwen",
    "AI agent",
    "AI coding",
    "Codex",
    "Cursor",
    "MCP",
    "LLM",
    "GPT",
    "Sora",
    "Copilot",
    "Nvidia AI",
)
HN_ALGOLIA_KEYWORDS: tuple[str, ...] = (
    "openai",
    "anthropic",
    "claude",
    "claude code",
    "codex",
    "cursor",
    "mcp",
    "gemini",
    "deepseek",
    "qwen",
    "llm",
    "gpt",
    "sora",
    "copilot",
    "agent",
    "ai coding",
    "benchmark",
    "eval",
    "paper",
    "model",
    "inference",
)
HN_ALGOLIA_HITS_PER_QUERY = 35
HN_ALGOLIA_MIN_KEYWORD_SCORE = 0.38
HN_ALGOLIA_MIN_COMMENTS = 2
HN_ALGOLIA_MIN_POINTS = 10
HN_ALGOLIA_QUERY_PAUSE_SECONDS = 0.1
AGENTMAIL_API_BASE_DEFAULT = "https://api.agentmail.to"
AGENTMAIL_DIGEST_FILE = "email-digest.json"
AGENTMAIL_DEFAULT_LIMIT = 50
PAID_SOURCE_STATE_FILE = "paid-source-state.json"
PAID_SOURCE_DEFAULT_INTERVAL_HOURS = 24
PAID_SOURCE_DEFAULT_INTERVAL_HOURS_BY_PREFIX = {
    "SOCIALDATA": 12,
    "TIKHUB": 24,
}
PAID_SOURCE_MAX_INTERVAL_HOURS = 24 * 14
X_API_BASE_DEFAULT = "https://api.x.com"
X_API_POST_READ_COST_USD = 0.005
X_API_DEFAULT_QUERY = '(AI OR "artificial intelligence" OR "large language model" OR LLM) lang:en -is:retweet has:links'
X_API_DEFAULT_MAX_RESULTS = 20
X_API_MAX_QUERY_CHARS = 512
SOCIALDATA_API_BASE_DEFAULT = "https://api.socialdata.tools"
SOCIALDATA_TWEET_READ_COST_USD = 0.0002
SOCIALDATA_DEFAULT_QUERY = '(AI OR "artificial intelligence" OR LLM OR "large language model" OR 人工智能 OR 大模型 OR 大语言模型 OR AIGC OR 智能体 OR Agent) (lang:en OR lang:zh) -filter:retweets'
SOCIALDATA_DEFAULT_MAX_RESULTS = 20
SOCIALDATA_MAX_QUERY_CHARS = 512
# Curated X list "AI is cool, i guess" (owner @aiwarts). The list timeline pulls
# each member's own posts by identity, which is far higher-signal than the broad
# keyword search. No member is excluded by default; set SOCIALDATA_LIST_EXCLUDE
# (comma-separated handles) to drop specific accounts if needed.
SOCIALDATA_LIST_ID_DEFAULT = "1695376776867062037"
SOCIALDATA_LIST_DEFAULT_MAX_RESULTS = 50
SOCIALDATA_LIST_DEFAULT_EXCLUDE = ""
# Hard cap on list pagination so a heavily-filtered list can't page (and bill)
# without bound. Each page is a paid read.
SOCIALDATA_LIST_MAX_PAGES = 10
# Exact recency window for SocialData results, in days (search + list). Kept
# consistent with TikHub. Tweets older than this are dropped after fetch.
SOCIALDATA_RECENCY_DAYS = 4
# Keep only first-party posts; drop retweets and replies (conversational noise).
SOCIALDATA_LIST_ALLOWED_TYPES = frozenset({"tweet", "quote"})
TIKHUB_API_BASE_DEFAULT = "https://api.tikhub.io"
TIKHUB_DEFAULT_QUERY = "OpenAI,Claude,大模型,Agent,AI工具,人工智能,AI"
TIKHUB_DEFAULT_PLATFORMS = "douyin,xiaohongshu"
TIKHUB_DEFAULT_MAX_RESULTS = 20
TIKHUB_MAX_QUERY_CHARS = 256
TIKHUB_RESPONSE_SCAN_LIMIT = 100
TIKHUB_XHS_PROFILE_URL_BASE = "https://www.xiaohongshu.com/user/profile"
CREATOR_HOT_WINDOW_DAYS = 7
CREATOR_FRESHNESS_BONUS_HOURS = 24
CREATOR_FRESHNESS_BONUS_POINTS = 15.0
CREATOR_SITE_IDS = frozenset({
    "tikhub_douyin",
    "tikhub_xiaohongshu",
    RABBIT_PROFESSOR_WECHAT_SITE_ID,
    DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID,
    AI_WATTS_WECHAT_SITE_ID,
})
# --- TikHub search ranking / time-window tuning (edit here, no env var needed) ---
# Exact recency window for TikHub results, in days. Douyin/Xiaohongshu search
# only expose coarse buckets (不限/一天内/一周内/半年内), so we ask the API for
# 一周内 and then enforce the exact current-week window in code.
TIKHUB_RECENCY_DAYS = 7              # keep only current-week posts
# Douyin fetch_general_search_v2 enums (standard Douyin search filter):
#   sort_type:    0=综合, 1=最多点赞(most likes), 2=最新
#   publish_time: 0=不限, 1=一天内, 7=一周内, 180=半年内
TIKHUB_DOUYIN_SORT_TYPE = "1"        # 最多点赞 / most likes
TIKHUB_DOUYIN_PUBLISH_TIME = "7"     # 一周内; real cap = TIKHUB_RECENCY_DAYS
# Xiaohongshu search. app_v2 uses the app's filter labels; sort uses the
# popularity/time/general tokens (web_v3 already takes "time_descending").
#   sort:        general(综合) / time_descending(最新) / popularity_descending(最多点赞/最热)
#   note_type:   "不限"(app_v2, all) ; web_v3 uses 0 for "all"
#   time_filter: "不限" / "一天内" / "一周内" / "半年内"
TIKHUB_XHS_SORT = "popularity_descending"  # 最多点赞 / most likes
TIKHUB_XHS_NOTE_TYPE = "不限"               # all note types
TIKHUB_XHS_TIME_FILTER = "一周内"           # 一周内; real cap = TIKHUB_RECENCY_DAYS


@dataclass
class RawItem:
    site_id: str
    site_name: str
    source: str
    title: str
    url: str
    published_at: datetime | None
    meta: dict[str, Any]


PUBLIC_RAW_META_FIELDS: tuple[str, ...] = (
    "aihot_score",
    "aihot_category",
    "aihot_selected",
    "ai_label",
    "ai_score",
    "ai_relevance_score",
    "ai_is_related",
    "creator_metrics",
    "date_label",
    "date_status",
    "search_surface",
    "source_mode",
    "summary",
)

GRANT_POLICY_KEYWORDS: tuple[str, ...] = (
    "国家自然科学基金",
    "国自然",
    "自然科学基金",
    "基金委",
    "项目指南",
    "申报",
    "申请",
    "资助",
    "评审",
    "科研诚信",
    "基础研究",
    "科技计划",
    "青年科学基金",
    "重点项目",
    "重大项目",
    "科技管理",
    "科学基金",
    "香山科学会议",
    "中国科学院",
    "fundamental research",
    "national science foundation",
    "nsfc",
)

QSTHEORY_POLICY_KEYWORDS: tuple[str, ...] = (
    "科技",
    "科学",
    "创新",
    "基础研究",
    "人工智能",
    "AI",
    "数智",
    "数字",
    "具身智能",
    "新质生产力",
    "未来产业",
    "教育科技人才",
    "科技强国",
    "人才",
    "高校",
    "产学研",
    "专精特新",
    "新赛道",
)

GRANT_POLICY_SOURCE_IDS = frozenset(
    {
        "grant_qstheory",
        "grant_nsfc",
        "grant_nsfc_guides",
        "grant_bnsfc",
        "grant_fundamental_research",
        "grant_xssc",
        "grant_xssc_news",
        "grant_shuangqing",
        "grant_most_service",
        "grant_csb",
        "grant_casisd",
    }
)

GRANT_POLICY_SOURCES: tuple[dict[str, Any], ...] = (
    {
        "site_id": "grant_qstheory",
        "site_name": "求是网",
        "source": "求是",
        "url": "https://www.qstheory.cn/",
        "source_type": "policy",
        "section_urls": (
            "https://www.qstheory.cn/science/index.htm",
            "https://www.qstheory.cn/qswp.htm",
            "https://www.qstheory.cn/economy/index.htm",
        ),
        "max_items": 30,
        "kind": "qstheory_policy",
    },
    {
        "site_id": "grant_nsfc",
        "site_name": "国家自然科学基金委员会",
        "source": "国自然基金官网",
        "url": "https://www.nsfc.gov.cn/",
        "source_type": "official",
        "max_items": 12,
    },
    {
        "site_id": "grant_nsfc_guides",
        "site_name": "国家自然科学基金委员会",
        "source": "国自然项目指南",
        "url": "https://www.nsfc.gov.cn/p1/3381/2824/zntg.html",
        "source_type": "official",
        "max_items": 30,
    },
    {
        "site_id": "grant_fundamental_research",
        "site_name": "Fundamental Research",
        "source": "Fundamental Research 最近一期",
        "url": "https://www.sciencedirect.com/journal/fundamental-research/issues",
        "homepage_url": "https://www.sciencedirect.com/journal/fundamental-research",
        "source_type": "journal",
        "max_items": 80,
        "kind": "sciencedirect_latest_issue",
    },
    {
        "site_id": "grant_bnsfc",
        "site_name": "中国科学基金",
        "source": "中国科学基金",
        "url": "https://www.sciengine.com/BNSFC/home",
        "api_url": "https://www.sciengine.com/sci-open/api/v1/open/journalHome/journalDetailCurrentIssue?pageNo=1&pageSize=50&journalBaseId=221bb8ffec5b45d6a3ad2101d43b69b2",
        "source_type": "journal",
        "max_items": 50,
        "kind": "sciengine_current_issue",
    },
    {
        "site_id": "grant_shuangqing",
        "site_name": "国家自然科学基金委员会 · 双清论坛",
        "source": "双清论坛",
        "url": "https://www.nsfc.gov.cn/p1/4086/sqlt.html",
        "source_type": "conference",
        "max_items": 16,
        "kind": "nsfc_shuangqing",
    },
    {
        "site_id": "grant_xssc_news",
        "site_name": "香山科学会议 · 会后报道",
        "source": "香山科学会议 · 会后报道",
        "url": "https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/relatedDataListNew/ad6bcf267cbb49dc8623702f7ad20662/gdxw",
        "source_type": "conference",
        "max_items": 9,
        "kind": "xssc_news",
    },
    {
        "site_id": "grant_xssc",
        "site_name": "香山科学会议",
        "source": "香山科学会议",
        "url": "https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/homeNew",
        "source_type": "conference",
        "max_items": 16,
        "section_max_items": 8,
        "kind": "xssc_sections",
    },
    {
        "site_id": "grant_most_service",
        "kind": "national_calls",
        "site_name": "国家科技管理信息系统",
        "source": "国家科技管理信息",
        "url": "https://service.most.gov.cn/",
        "source_type": "official",
        "max_items": 10,
    },
    {
        "site_id": "grant_csb",
        "site_name": "科学通报",
        "source": "科学通报 最近一期",
        "url": "https://www.sciengine.com/CSB/home",
        "api_url": "https://www.sciengine.com/sci-open/api/v1/open/journalHome/journalDetailCurrentIssue?pageNo=1&pageSize=80&journalBaseId=tJmzTo54emWeubAbY",
        "source_type": "journal",
        "max_items": 80,
        "kind": "sciengine_current_issue",
    },
    {
        "site_id": "grant_casisd",
        "site_name": "中国科学院科技战略咨询研究院",
        "source": "中国科学院",
        "url": "http://www.casisd.cn/",
        "source_type": "research_policy",
        "max_items": 8,
    },
)

GRANT_POLICY_REFERENCE_SOURCES: tuple[dict[str, str], ...] = (
    {
        "site_id": "grant_ref_nsf",
        "site_name": "NSF Award Search",
        "source": "国际对标",
        "url": "https://www.nsf.gov/funding/award-search",
        "description": "美国 NSF 资助与项目检索入口，v1 仅作为对标入口。",
    },
    {
        "site_id": "grant_ref_nih",
        "site_name": "NIH RePORTER",
        "source": "国际对标",
        "url": "https://reporter.nih.gov/",
        "description": "美国 NIH 项目数据库入口，v1 不做全量抓取。",
    },
    {
        "site_id": "grant_ref_cordis",
        "site_name": "CORDIS Projects",
        "source": "国际对标",
        "url": "https://cordis.europa.eu/projects",
        "description": "欧盟 CORDIS 项目库入口，后续可按关键词做专题查询。",
    },
    {
        "site_id": "grant_ref_ukri",
        "site_name": "UKRI Gateway to Research",
        "source": "国际对标",
        "url": "https://gtr.ukri.org/",
        "description": "英国 UKRI 项目检索入口，v1 仅作为候选源。",
    },
)

GITHUB_PROJECT_SOURCES: tuple[dict[str, Any], ...] = (
    {
        "site_id": "github_hellogithub",
        "site_name": "HelloGitHub",
        "repo": "521xueweihan/HelloGitHub",
        "branch": "master",
        "path": "content",
        "file_pattern": r"HelloGitHub(\d+)\.md$",
        "issue_url_template": "https://github.com/521xueweihan/HelloGitHub/blob/master/content/{name}",
        "max_files": 3,
        "max_candidates": 48,
        "source_weight": 36,
        "source_note": "中文、有趣、入门级开源项目月刊",
    },
    {
        "site_id": "github_weekly",
        "site_name": "科技爱好者周刊",
        "repo": "ruanyf/weekly",
        "branch": "master",
        "path": "docs",
        "file_pattern": r"issue-(\d+)\.md$",
        "issue_url_template": "https://github.com/ruanyf/weekly/blob/master/docs/{name}",
        "max_files": 5,
        "max_candidates": 46,
        "source_weight": 28,
        "source_note": "长期技术周刊中的工具、项目和资源",
    },
    {
        "site_id": "github_awesome",
        "site_name": "Awesome",
        "repo": "sindresorhus/awesome",
        "branch": "main",
        "readme_url": "https://raw.githubusercontent.com/sindresorhus/awesome/main/readme.md",
        "source_url": "https://github.com/sindresorhus/awesome",
        "max_candidates": 42,
        "source_weight": 18,
        "source_note": "全球网友整理的高质量资源目录入口",
    },
)

GITHUB_PROJECT_SOURCE_IDS = frozenset(source["site_id"] for source in GITHUB_PROJECT_SOURCES)
GITHUB_PROJECT_EXCLUDED_REPOS = frozenset(
    {
        "521xueweihan/hellogithub",
        "ruanyf/weekly",
        "sindresorhus/awesome",
    }
)
GITHUB_PROJECT_META_LIMIT = 55
GITHUB_PROJECT_OUTPUT_LIMIT = 45
GITHUB_PROJECT_MIN_PER_SOURCE = 10
GITHUB_PROJECT_FUN_KEYWORDS: tuple[str, ...] = (
    "有趣",
    "好玩",
    "入门",
    "新手",
    "教程",
    "学习",
    "实战",
    "开箱即用",
    "轻量",
    "工具",
    "命令行",
    "桌面",
    "可视化",
    "自动化",
    "游戏",
    "awesome",
    "book",
    "course",
    "learn",
    "tool",
    "cli",
)


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def iso(dt: datetime | None) -> str | None:
    if not dt:
        return None
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_iso(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        dt = dtparser.parse(dt_str)
    except Exception:
        return None
    if not dt.tzinfo:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalize_url(raw_url: str) -> str:
    try:
        parsed = urlparse(raw_url.strip())
        if not parsed.scheme:
            return raw_url.strip()
        query = []
        for k, v in parse_qsl(parsed.query, keep_blank_values=True):
            lk = k.lower()
            if lk.startswith("utm_"):
                continue
            if lk in {
                "ref",
                "spm",
                "fbclid",
                "gclid",
                "igshid",
                "mkt_tok",
                "mc_cid",
                "mc_eid",
                "_hsenc",
                "_hsmi",
            }:
                continue
            query.append((k, v))
        parsed = parsed._replace(
            scheme=parsed.scheme.lower(),
            netloc=parsed.netloc.lower(),
            fragment="",
            query=urlencode(query, doseq=True),
        )
        normalized = urlunparse(parsed)
        return normalized.rstrip("/")
    except Exception:
        return raw_url.strip()


def host_of_url(raw_url: str) -> str:
    try:
        return urlparse(raw_url).netloc.lower()
    except Exception:
        return ""


def first_non_empty(*values: Any) -> str:
    for value in values:
        if value is None:
            continue
        s = str(value).strip()
        if s:
            return s
    return ""


def maybe_fix_mojibake(text: str) -> str:
    s = (text or "").strip()
    if not s:
        return s
    # Common mojibake signature from UTF-8 bytes decoded as Latin-1.
    if re.search(r"[Ãâåèæïð]|[\x80-\x9f]|æ|ç|å|é", s) is None:
        return s
    for enc in ("latin1", "cp1252"):
        try:
            fixed = s.encode(enc).decode("utf-8")
            if fixed and fixed != s:
                return fixed
        except Exception:
            continue
    return s


def htmlish_to_text(text: str) -> str:
    if "<" not in text and "&" not in text:
        return text
    return BeautifulSoup(text, "html.parser").get_text(" ", strip=True)


def clean_feed_summary_text(text: Any, max_chars: int = 360) -> str:
    raw = first_non_empty(text)
    if not raw:
        return ""
    plain = htmlish_to_text(raw)
    plain = maybe_fix_mojibake(re.sub(r"\s+", " ", plain).strip())
    if not plain:
        return ""
    lower = plain.lower()
    if (
        lower.startswith("publication date:")
        and " source:" in lower
        and " author(s):" in lower
        and not any(marker in lower for marker in (" abstract", " purpose:", " background:", " objective:"))
    ):
        return ""
    if len(plain) <= max_chars:
        return plain
    return plain[: max_chars - 1].rstrip() + "…"


def entry_summary_text(entry: Any) -> str:
    content_value = ""
    content = entry.get("content") if hasattr(entry, "get") else None
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, dict):
            content_value = first_non_empty(first.get("value"), first.get("content"))
        else:
            content_value = first_non_empty(first)
    return clean_feed_summary_text(
        first_non_empty(
            entry.get("summary") if hasattr(entry, "get") else None,
            entry.get("description") if hasattr(entry, "get") else None,
            entry.get("subtitle") if hasattr(entry, "get") else None,
            content_value,
        )
    )


def extract_wechat_article_meta_from_html(page_html: str) -> dict[str, str]:
    soup = BeautifulSoup(page_html or "", "html.parser")

    def meta_content(**attrs: str) -> str:
        node = soup.find("meta", attrs=attrs)
        return clean_feed_summary_text(node.get("content") if node else "", max_chars=520)

    def js_var(name: str) -> str:
        match = re.search(rf"var\s+{re.escape(name)}\s*=\s*(['\"])(.*?)\1", page_html or "", re.S)
        if not match:
            return ""
        value = html_lib.unescape(match.group(2).replace("\\/", "/"))
        if "\\" in value:
            try:
                value = json.loads(f'"{value}"')
            except Exception:
                pass
        return clean_feed_summary_text(value, max_chars=520)

    title = first_non_empty(
        meta_content(property="og:title"),
        meta_content(name="twitter:title"),
        js_var("msg_title"),
    )
    summary = first_non_empty(
        meta_content(property="og:description"),
        meta_content(name="description"),
        meta_content(name="twitter:description"),
        js_var("msg_desc"),
    )
    return {"title": title, "summary": summary}


def is_wechat_article_url(raw_url: str) -> bool:
    try:
        parsed = urlparse(raw_url or "")
    except Exception:
        return False
    return parsed.netloc.endswith("mp.weixin.qq.com") and parsed.path.startswith("/s/")


def fetch_wechat_article_meta(getter: Any, raw_url: str) -> dict[str, str]:
    if not is_wechat_article_url(raw_url):
        return {}
    try:
        resp = getter(
            raw_url,
            timeout=14,
            headers={
                "User-Agent": BROWSER_UA,
                "Referer": "https://mp.weixin.qq.com/",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
        )
        if hasattr(resp, "raise_for_status"):
            resp.raise_for_status()
        text = getattr(resp, "text", None)
        if not text and getattr(resp, "content", None):
            text = resp.content.decode("utf-8", errors="ignore")
        return extract_wechat_article_meta_from_html(str(text or ""))
    except Exception:
        return {}


def enrich_slow_professor_item_summaries(items: list[RawItem], getter: Any) -> None:
    for item in items:
        if item.site_id != SLOW_PROFESSOR_WECHAT_SITE_ID:
            continue
        meta = item.meta if isinstance(item.meta, dict) else {}
        existing_summary = clean_feed_summary_text(meta.get("summary"), max_chars=520)
        if existing_summary:
            continue
        article_meta = fetch_wechat_article_meta(getter, item.url)
        article_summary = clean_feed_summary_text(article_meta.get("summary"), max_chars=520)
        if article_summary:
            meta["summary"] = article_summary
            meta["summary_source"] = "wechat_article_meta"
        article_title = first_non_empty(article_meta.get("title"))
        if article_title and not item.title:
            item.title = article_title
        item.meta = meta


def abstract_from_openalex_inverted_index(inverted: Any) -> str:
    if not isinstance(inverted, dict) or not inverted:
        return ""
    positioned: list[tuple[int, str]] = []
    for word, positions in inverted.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            try:
                positioned.append((int(pos), str(word)))
            except Exception:
                continue
    if not positioned:
        return ""
    text = " ".join(word for _, word in sorted(positioned))
    text = re.sub(r"^abstract\s+", "", text, flags=re.IGNORECASE).strip()
    return clean_feed_summary_text(text, max_chars=1600)


def extract_pii_from_url(raw_url: str) -> str:
    m = re.search(r"/pii/([A-Za-z0-9]+)", raw_url or "")
    return m.group(1) if m else ""


def normalize_doi(raw_doi: str) -> str:
    doi = str(raw_doi or "").strip()
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = doi.strip().rstrip(".,;")
    return doi


def extract_doi_from_text(text: str) -> str:
    m = re.search(r"\b10\.\d{4,9}/[^\s\"'<>]+", text or "", flags=re.IGNORECASE)
    return normalize_doi(m.group(0)) if m else ""


def parse_publication_date_value(value: Any) -> datetime | None:
    raw = first_non_empty(value)
    if not raw:
        return None
    cleaned = re.sub(r"^available online\s+", "", raw, flags=re.IGNORECASE).strip()
    try:
        dt = dtparser.parse(cleaned, fuzzy=True)
    except Exception:
        return None
    if not dt.tzinfo:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def fetch_elsevier_coredata_meta(session: requests.Session, raw_url: str) -> dict[str, Any]:
    pii = extract_pii_from_url(raw_url)
    if not pii:
        return {}
    try:
        resp = session.get(
            f"https://api.elsevier.com/content/article/pii/{pii}",
            headers={"Accept": "application/json", "User-Agent": BROWSER_UA},
            timeout=20,
        )
        if resp.status_code != 200:
            return {}
        data = resp.json()
    except Exception:
        return {}
    core = data.get("full-text-retrieval-response", {}).get("coredata", {}) if isinstance(data, dict) else {}
    return {
        "doi": normalize_doi(first_non_empty(core.get("prism:doi"), core.get("dc:identifier"))),
        "published_at": parse_publication_date_value(
            first_non_empty(
                core.get("prism:coverDate"),
                core.get("prism:coverDisplayDate"),
                core.get("prism:onlineDate"),
                core.get("dc:date"),
            )
        ),
    }


def fetch_elsevier_coredata_doi(session: requests.Session, raw_url: str) -> str:
    return str(fetch_elsevier_coredata_meta(session, raw_url).get("doi") or "")


def fetch_openalex_work_meta(session: requests.Session, doi: str) -> dict[str, Any]:
    clean_doi = normalize_doi(doi)
    if not clean_doi:
        return {}
    try:
        resp = session.get(
            f"https://api.openalex.org/works/https://doi.org/{clean_doi}",
            headers={"User-Agent": BROWSER_UA},
            timeout=20,
        )
        if resp.status_code != 200:
            return {}
        data = resp.json()
    except Exception:
        return {}
    return {
        "summary": abstract_from_openalex_inverted_index(data.get("abstract_inverted_index")),
        "published_at": parse_publication_date_value(data.get("publication_date")),
    }


def fetch_openalex_abstract_by_doi(session: requests.Session, doi: str) -> str:
    return str(fetch_openalex_work_meta(session, doi).get("summary") or "")


def fetch_sciengine_article_meta(session: requests.Session, raw_url: str) -> dict[str, Any]:
    if "sciengine.com/doi/" not in (raw_url or "").lower():
        return {}
    try:
        resp = session.get(raw_url, headers={"User-Agent": BROWSER_UA}, timeout=20)
        if resp.status_code != 200:
            return {}
        resp.encoding = resp.encoding or resp.apparent_encoding
    except Exception:
        return {}
    soup = BeautifulSoup(resp.text, "html.parser")
    summary = ""
    for selector in (
        'meta[name="citation_abstract"]',
        'meta[name="description"]',
        'meta[property="og:description"]',
    ):
        node = soup.select_one(selector)
        if not node:
            continue
        summary = clean_feed_summary_text(node.get("content"), max_chars=1600)
        if summary:
            break

    published_at = None
    for selector in (
        'meta[name="citation_publication_date"]',
        'meta[name="citation_online_date"]',
        'meta[name="citation_date"]',
        'meta[name="dc.date"]',
        'meta[name="prism.publicationDate"]',
        'meta[property="article:published_time"]',
    ):
        node = soup.select_one(selector)
        if not node:
            continue
        published_at = parse_publication_date_value(node.get("content"))
        if published_at:
            break

    return {"summary": summary, "published_at": published_at}


def fetch_sciengine_article_summary(session: requests.Session, raw_url: str) -> str:
    return str(fetch_sciengine_article_meta(session, raw_url).get("summary") or "")


def has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def is_mostly_english(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    if has_cjk(s):
        return False
    letters = re.findall(r"[A-Za-z]", s)
    return len(letters) >= max(6, len(s) // 4)


def parse_feed_entries_via_xml(feed_xml: bytes) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    try:
        root = ET.fromstring(feed_xml)
    except Exception:
        return out

    for tag in (".//item", ".//{*}item", ".//entry", ".//{*}entry"):
        for node in root.findall(tag):
            title = (
                node.findtext("title")
                or node.findtext("{*}title")
                or ""
            ).strip()
            link = ""
            link_node = node.find("link")
            if link_node is None:
                link_node = node.find("{*}link")
            if link_node is not None:
                link = (link_node.get("href") or link_node.text or "").strip()
            if not link:
                link = (node.findtext("{*}link") or node.findtext("link") or "").strip()
            published = (
                node.findtext("pubDate")
                or node.findtext("{*}pubDate")
                or node.findtext("published")
                or node.findtext("{*}published")
                or node.findtext("updated")
                or node.findtext("{*}updated")
            )
            if title and link:
                key = (title, link)
                if key in seen:
                    continue
                seen.add(key)
                summary = clean_feed_summary_text(
                    node.findtext("description")
                    or node.findtext("{*}description")
                    or node.findtext("summary")
                    or node.findtext("{*}summary")
                    or node.findtext("{http://purl.org/rss/1.0/modules/content/}encoded")
                    or node.findtext("{*}encoded")
                )
                item = {"title": title, "link": link, "published": published}
                if summary:
                    item["summary"] = summary
                out.append(item)
    return out


def make_item_id(site_id: str, source: str, title: str, url: str) -> str:
    key = "||".join(
        [
            site_id.strip().lower(),
            source.strip().lower(),
            title.strip().lower(),
            normalize_url(url),
        ]
    )
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def parse_unix_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        n = float(value)
    except Exception:
        return None
    if n > 10_000_000_000:
        n /= 1000.0
    try:
        return datetime.fromtimestamp(n, tz=UTC)
    except Exception:
        return None


def parse_relative_time_zh(text: str, now: datetime) -> datetime | None:
    text = (text or "").strip()
    if not text:
        return None

    m = re.search(r"(\d+)\s*分钟前", text)
    if m:
        return now - timedelta(minutes=int(m.group(1)))

    m = re.search(r"(\d+)\s*小时前", text)
    if m:
        return now - timedelta(hours=int(m.group(1)))

    m = re.search(r"(\d+)\s*天前", text)
    if m:
        return now - timedelta(days=int(m.group(1)))

    if "刚刚" in text:
        return now

    if "昨天" in text:
        return now - timedelta(days=1)

    m = re.fullmatch(r"(?:今天)?\s*(\d{1,2}):(\d{2})", text)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2))
        candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate > now + timedelta(minutes=5):
            candidate -= timedelta(days=1)
        return candidate

    m = re.fullmatch(r"昨天\s*(\d{1,2}):(\d{2})", text)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2))
        return (now - timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)

    m = re.fullmatch(r"(?:\d{4}年\s*)?(\d{1,2})月(\d{1,2})日", text)
    if m:
        month = int(m.group(1))
        day = int(m.group(2))
        year = now.year
        try:
            candidate = datetime(year, month, day, tzinfo=UTC)
            if candidate > now + timedelta(days=2):
                candidate = datetime(year - 1, month, day, tzinfo=UTC)
            return candidate
        except Exception:
            return None

    return None


def parse_date_any(value: Any, now: datetime) -> datetime | None:
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.astimezone(UTC)

    if isinstance(value, (int, float)):
        return parse_unix_timestamp(value)

    s = str(value).strip()
    if not s:
        return None

    if s.startswith("$D"):
        s = s[2:]

    if re.fullmatch(r"\d{12,}", s):
        return parse_unix_timestamp(int(s))

    if re.fullmatch(r"\d{9,11}", s):
        return parse_unix_timestamp(int(s))

    dt = parse_relative_time_zh(s, now)
    if dt:
        return dt

    # TechURLs format: 2026-02-19 11:54:21AM UTC
    m = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}:\d{2}[AP]M)\s+UTC", s)
    if m:
        try:
            dt = datetime.strptime(m.group(1), "%Y-%m-%d %I:%M:%S%p")
            return dt.replace(tzinfo=UTC)
        except Exception:
            pass

    try:
        dt = dtparser.parse(s, tzinfos={"UT": 0, "UTC": 0, "GMT": 0})
        if not dt.tzinfo:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except Exception:
        return None


def clean_grant_policy_title(text: str) -> str:
    title = re.sub(r"\s+", " ", maybe_fix_mojibake(text or "")).strip()
    if "<" in title and ">" in title:
        title = BeautifulSoup(title, "html.parser").get_text(" ", strip=True)
        title = re.sub(r"\s+", " ", title).strip()
        title = re.sub(r"(?<=[A-Za-z])\s*-\s*(?=[A-Za-z])", "-", title)
    title = re.sub(r"^[\s·・|｜>\-—–:：]+", "", title).strip()
    return title


def grant_policy_keyword_hit(text: str) -> bool:
    hay = (text or "").lower()
    return any(keyword.lower() in hay for keyword in GRANT_POLICY_KEYWORDS)


def qstheory_policy_keyword_hit(text: str) -> bool:
    hay = (text or "").lower()
    return any(keyword.lower() in hay for keyword in QSTHEORY_POLICY_KEYWORDS)


def infer_grant_policy_date(text: str, now: datetime) -> datetime | None:
    s = text or ""
    patterns = (
        r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?",
        r"(\d{1,2})[-/.月](\d{1,2})日?",
    )
    for idx, pattern in enumerate(patterns):
        m = re.search(pattern, s)
        if not m:
            continue
        try:
            if idx == 0:
                year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            else:
                year, month, day = now.astimezone(SH_TZ).year, int(m.group(1)), int(m.group(2))
            candidate = datetime(year, month, day, tzinfo=SH_TZ).astimezone(UTC)
            if candidate > now + timedelta(days=2):
                candidate = datetime(year - 1, month, day, tzinfo=SH_TZ).astimezone(UTC)
            return candidate
        except Exception:
            continue
    return None


def nearest_grant_policy_context(anchor: Any, title: str, now: datetime, max_levels: int = 5) -> str:
    chunks: list[str] = []
    parent = getattr(anchor, "parent", None)
    for _ in range(max_levels):
        if parent is None or getattr(parent, "name", "") in {"body", "html"}:
            break
        text = parent.get_text(" ", strip=True)
        if text:
            chunks.append(text)
        if text and infer_grant_policy_date(text, now):
            break
        parent = getattr(parent, "parent", None)
    compact = " ".join(chunks)
    return f"{title} {compact}".strip()


def qstheory_article_date_from_url(raw_url: str) -> datetime | None:
    m = re.search(r"/(20\d{2})(\d{2})(\d{2})/", raw_url or "")
    if not m:
        return None
    try:
        return datetime(
            int(m.group(1)),
            int(m.group(2)),
            int(m.group(3)),
            tzinfo=SH_TZ,
        ).astimezone(UTC)
    except Exception:
        return None


def qstheory_policy_topic(title: str) -> str:
    text = title or ""
    if "基础研究" in text:
        return "基础研究政策"
    if "人工智能" in text or "AI" in text or "具身智能" in text or "数智" in text:
        return "人工智能政策"
    if "教育科技人才" in text or ("教育" in text and "科技" in text and "人才" in text):
        return "教育科技人才"
    if "未来产业" in text or "新质生产力" in text or "新赛道" in text:
        return "未来产业"
    return "科研政策"


def parse_qstheory_policy_items(page_html: str, source: dict[str, Any], now: datetime, base_url: str | None = None) -> list[RawItem]:
    soup = BeautifulSoup(page_html, "html.parser")
    out: list[RawItem] = []
    seen_urls: set[str] = set()
    max_items = int(source.get("max_items") or 20)
    page_url = str(base_url or source["url"])

    for anchor in soup.find_all("a"):
        href = str(anchor.get("href") or "").strip()
        if not href or href.startswith(("javascript:", "#", "mailto:")):
            continue
        url = normalize_url(urljoin(page_url, href))
        if not re.search(r"qstheory\.(?:cn|com)/20\d{6}/[^/]+/c\.html$", url):
            continue
        if url in seen_urls:
            continue

        title = clean_grant_policy_title(anchor.get_text(" ", strip=True) or str(anchor.get("title") or ""))
        if len(title) < 4:
            continue
        if len(title) > 180:
            title = title[:180].rstrip()
        context = nearest_grant_policy_context(anchor, title, now)
        if not qstheory_policy_keyword_hit(title):
            continue

        seen_urls.add(url)
        published = qstheory_article_date_from_url(url) or infer_grant_policy_date(context, now)
        meta = grant_policy_meta(source, qstheory_policy_topic(title))
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=str(source["source"]),
                title=title,
                url=url,
                published_at=published,
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


def grant_policy_meta(source: dict[str, Any], topic: str = "") -> dict[str, Any]:
    return {
        "grant_topic": topic or "科研政策",
        "grant_source_type": source.get("source_type") or "public",
        "summary": source.get("summary") or "",
    }


def metadata_only_journal_summary(text: Any) -> bool:
    summary = clean_feed_summary_text(text, max_chars=120)
    return bool(re.fullmatch(r"(image[,，]?\s*)?graphical abstract[.。]?", summary, flags=re.I))


def parse_grant_policy_feed_items(feed_content: bytes, source: dict[str, Any], now: datetime) -> list[RawItem]:
    entries: list[dict[str, Any]] = []
    if feedparser is not None:
        parsed = feedparser.parse(feed_content)
        entries = list(getattr(parsed, "entries", []) or [])
    if not entries:
        entries = parse_feed_entries_via_xml(feed_content)

    out: list[RawItem] = []
    max_items = int(source.get("max_items") or 10)
    for entry in entries:
        title = clean_grant_policy_title(first_non_empty(entry.get("title"), entry.get("name")))
        link = first_non_empty(entry.get("link"), entry.get("url"), entry.get("id"))
        if not title or not link:
            continue
        # feedparser may synthesize "updated" from "published". Use only the actual fields.
        dates = dict(entry)
        published = parse_date_any(dates.get("published"), now) or parse_date_any(dates.get("updated"), now)
        if published is None:
            parsed_parts = dates.get("published_parsed") or dates.get("updated_parsed")
            if isinstance(parsed_parts, tuple) and len(parsed_parts) >= 6:
                try:
                    published = datetime(*parsed_parts[:6], tzinfo=UTC)
                except (ValueError, TypeError, OverflowError):
                    pass
        if published and published > now + timedelta(days=2):
            published = None
        meta = grant_policy_meta(source, "基础研究期刊")
        summary = entry_summary_text(entry)
        if summary:
            meta["summary"] = summary
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=str(source["source"]),
                title=title,
                url=normalize_url(urljoin(str(source.get("homepage_url") or source["url"]), link)),
                published_at=published,
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


def parse_grant_policy_html_items(page_html: str, source: dict[str, Any], now: datetime) -> list[RawItem]:
    soup = BeautifulSoup(page_html, "html.parser")
    out: list[RawItem] = []
    seen_urls: set[str] = set()
    max_items = int(source.get("max_items") or 8)
    base_url = str(source["url"])
    source_type = str(source.get("source_type") or "")
    broad_journal_source = bool(source.get("allow_broad_html"))
    generic_nav_titles = {
        "home",
        "login",
        "more",
        "english",
        "author center",
        "advanced search",
        "all issues",
        "article collection",
        "books",
        "current issue",
        "fundamental research",
        "science bulletin",
        "chinese science bulletin",
        "most read",
        "most cited",
        "首页",
        "更多",
        "登录",
        "作者中心",
        "高级检索",
        "全部期刊",
        "所有期次",
        "图书",
        "中国科学院",
        "依申请公开",
    }

    for anchor in soup.find_all("a"):
        href = str(anchor.get("href") or "").strip()
        if not href or href.startswith(("javascript:", "#", "mailto:")):
            continue
        title = clean_grant_policy_title(anchor.get_text(" ", strip=True) or str(anchor.get("title") or ""))
        if len(title) < 4:
            continue
        if len(title) > 180:
            title = title[:180].rstrip()
        lower_title = title.lower()
        if lower_title in generic_nav_titles or lower_title == "中文":
            continue
        url = normalize_url(urljoin(base_url, href))
        if not url.startswith("http") or url in seen_urls:
            continue

        context = nearest_grant_policy_context(anchor, title, now)
        if not (grant_policy_keyword_hit(context) or broad_journal_source):
            continue

        published = infer_grant_policy_date(context, now)
        topic = "科研政策"
        if broad_journal_source:
            topic = "基础研究期刊"
        elif "指南" in context or "申报" in context or "申请" in context:
            topic = "项目申报"
        elif "评审" in context or "资助" in context:
            topic = "资助评审"
        elif "科研诚信" in context:
            topic = "科研诚信"

        seen_urls.add(url)
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=str(source["source"]),
                title=title,
                url=url,
                published_at=published,
                meta=grant_policy_meta(source, topic),
            )
        )
        if len(out) >= max_items:
            break

    return out


def enrich_grant_policy_journal_items(session: requests.Session, items: list[RawItem]) -> None:
    for item in items:
        meta = item.meta if isinstance(item.meta, dict) else {}
        if meta.get("from_crossref") or str(meta.get("grant_source_type") or "") != "journal":
            continue
        summary = clean_feed_summary_text(meta.get("summary"), max_chars=80)
        if summary and item.published_at:
            continue

        doi = extract_doi_from_text(item.url)
        article_meta = fetch_sciengine_article_meta(session, item.url)
        if not summary:
            summary = str(article_meta.get("summary") or "")
        if not item.published_at and article_meta.get("published_at"):
            item.published_at = article_meta.get("published_at")

        elsevier_meta: dict[str, Any] = {}
        if not doi and "sciencedirect.com" in item.url.lower():
            elsevier_meta = fetch_elsevier_coredata_meta(session, item.url)
            doi = str(elsevier_meta.get("doi") or "")
        if not item.published_at and elsevier_meta.get("published_at"):
            item.published_at = elsevier_meta.get("published_at")

        openalex_meta: dict[str, Any] = {}
        if doi and (not summary or not item.published_at):
            openalex_meta = fetch_openalex_work_meta(session, doi)
        if not summary and openalex_meta.get("summary"):
            summary = str(openalex_meta.get("summary") or "")
        if not item.published_at and openalex_meta.get("published_at"):
            item.published_at = openalex_meta.get("published_at")

        if doi:
            meta["doi"] = doi
        if summary:
            meta["summary"] = summary
            meta["summary_source"] = "article_abstract"
        item.meta = meta


def parse_sciengine_current_issue_items(
    payload: Any,
    source: dict[str, Any],
    now: datetime,
) -> list[RawItem]:
    if isinstance(payload, dict) and payload.get("success") is False:
        raise ValueError("Sciengine current issue request was unsuccessful")
    rows = payload if isinstance(payload, list) else payload.get("data", payload.get("list", [])) if isinstance(payload, dict) else []
    if not isinstance(rows, list):
        raise ValueError("Unexpected Sciengine current issue response")
    out: list[RawItem] = []
    max_items = int(source.get("max_items") or 8)
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_grant_policy_title(first_non_empty(row.get("title"), row.get("titleStr")))
        doi = first_non_empty(row.get("doi"), row.get("baseId"), row.get("id"))
        if not title or not doi:
            continue
        url = normalize_url(urljoin(str(source["url"]), f"/doi/{doi}"))
        published = parse_date_any(
            first_non_empty(
                row.get("pubDate"),
                row.get("purchaseDate"),
                row.get("createDate"),
                f"{row.get('pubYear')}-{row.get('pubMonth')}-01" if row.get("pubYear") and row.get("pubMonth") else "",
            ),
            now,
        )
        meta = grant_policy_meta(source, "基础研究期刊")
        summary = clean_feed_summary_text(
            first_non_empty(row.get("introStr"), row.get("intro"), row.get("abstract")),
            max_chars=900,
        )
        if summary:
            meta["summary"] = summary
            meta["summary_source"] = "sciengine_current_issue"
        if row.get("articleTypeStr"):
            meta["article_type"] = row.get("articleTypeStr")
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=str(source["source"]),
                title=title,
                url=url,
                published_at=published,
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


XSSC_HOME_URL = "https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/homeNew"
XSSC_DOC_API = "https://xssc.ac.cn/api/webDocList/queryAllByPageFront"
XSSC_PRE_EVENT_API = "https://xssc.ac.cn/api/preEvent/queryList"
XSSC_NOTICE_CHANNEL_ID = "b9639498240340128956fb789c4904d9"


def xssc_spa_detail_url(route: str, *parts: Any) -> str:
    clean_parts = [str(part).strip("/") for part in parts if str(part or "").strip()]
    suffix = "/".join([route.strip("/"), *clean_parts])
    return f"https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/{suffix}"


def xssc_topic_from_title(title: str) -> str:
    title = clean_grant_policy_title(title)
    match = re.search(r"[\"“](.+?)[\"”]", title)
    if match:
        return clean_grant_policy_title(match.group(1))
    title = re.sub(r"^香山科学会议", "", title)
    title = re.sub(r"学术讨论会.*$", "", title)
    return clean_grant_policy_title(title) or "相关科学问题"


def parse_xssc_notice_items(payload: Any, source: dict[str, Any], now: datetime) -> list[RawItem]:
    rows = payload if isinstance(payload, list) else []
    out: list[RawItem] = []
    max_items = int(source.get("section_max_items") or source.get("max_items") or 8)
    for row in rows:
        if not isinstance(row, dict):
            continue
        doc_id = first_non_empty(row.get("id"), row.get("docId"))
        title = clean_grant_policy_title(first_non_empty(row.get("docName"), row.get("title")))
        if not doc_id or not title:
            continue
        topic = clean_grant_policy_title(first_non_empty(row.get("docText"), xssc_topic_from_title(title)))
        summary = clean_feed_summary_text(
            f"会议公告：这场会围绕“{topic}”展开。重点看召开时间、会议主题和专家可能形成的主要共识。",
            max_chars=360,
        )
        meta = grant_policy_meta(source, "会议公告")
        meta["summary"] = summary
        meta["xssc_section"] = "会议公告"
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=f"{source['source']} · 会议公告",
                title=title,
                url=xssc_spa_detail_url("detailsNew", doc_id),
                published_at=parse_unix_timestamp(row.get("docDate")),
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


def parse_xssc_dynamic_items(payload: Any, source: dict[str, Any], now: datetime) -> list[RawItem]:
    rows = payload if isinstance(payload, list) else []
    out: list[RawItem] = []
    max_items = int(source.get("section_max_items") or source.get("max_items") or 8)
    for row in rows:
        if not isinstance(row, dict):
            continue
        prepare_id = first_non_empty(row.get("prepareSetupId"), row.get("id"))
        meeting_name = clean_grant_policy_title(first_non_empty(row.get("meetingName"), row.get("nameChinese")))
        if not prepare_id or not meeting_name:
            continue
        meeting_code = first_non_empty(row.get("meetingCode"))
        title = f"香山科学会议第{meeting_code}次：{meeting_name}" if meeting_code else f"香山科学会议：{meeting_name}"
        excerpt = clean_feed_summary_text(row.get("resume"), max_chars=260)
        lead = f"会议动态：这条记录的是“{meeting_name}”这场香山会议的背景和核心问题。"
        summary = clean_feed_summary_text(f"{lead}{excerpt}", max_chars=420) if excerpt else lead
        meta = grant_policy_meta(source, "会议动态")
        meta["summary"] = summary
        meta["xssc_section"] = "会议动态"
        if meeting_code:
            meta["meeting_code"] = meeting_code
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=f"{source['source']} · 会议动态",
                title=title,
                url=xssc_spa_detail_url("meetingdetailsNew", prepare_id, "jkxq"),
                published_at=parse_unix_timestamp(row.get("dateStart")),
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


XSSC_NEWS_CHANNEL_ID = "ad6bcf267cbb49dc8623702f7ad20662"


def parse_xssc_news_items(rows: Any, source: dict[str, Any], now: datetime) -> list[RawItem]:
    # The public news feed gives publication dates, unlike the events archive.
    items: list[RawItem] = []
    seen: set[str] = set()
    for entry in rows if isinstance(rows, list) else []:
        if not isinstance(entry, dict):
            continue
        doc_id = str(entry.get("id") or entry.get("docId") or "").strip()
        title = clean_grant_policy_title(str(entry.get("docName") or entry.get("title") or ""))
        when = parse_unix_timestamp(entry.get("docDate"))
        if not re.fullmatch(r"[a-fA-F0-9]{32}", doc_id) or doc_id in seen:
            continue
        if not when or when > now or when.year < 1993:
            continue
        if not re.search(r"香山(?:科学)?会议", title) or title.endswith(("...", "…")):
            continue
        if re.search(r"将于|拟于|预告|报名通知|会议计划", title):
            continue
        seen.add(doc_id)
        items.append(RawItem(
            site_id=source["site_id"], site_name=source["site_name"], source=source["source"],
            title=title, url=xssc_spa_detail_url("detailsNew", doc_id), published_at=when,
            meta=grant_policy_meta(source, "会后报道"),
        ))
    items.sort(key=lambda row: row.published_at, reverse=True)
    return items[:int(source["max_items"])]


def fetch_xssc_news_items(session: requests.Session, source: dict[str, Any], now: datetime) -> list[RawItem]:
    resp = session.post(
        f"{XSSC_DOC_API}/{XSSC_NEWS_CHANNEL_ID}/yes",
        params={"page": 1, "pageSize": source["max_items"], "queryKey": "", "orderKey": ""},
        data="null",
        headers={
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json;charset=UTF-8",
            "Referer": XSSC_HOME_URL,
            "User-Agent": BROWSER_UA,
        },
        timeout=25,
    )
    resp.raise_for_status()
    return parse_xssc_news_items(resp.json(), source, now)


def fetch_xssc_section_items(
    session: requests.Session,
    source: dict[str, Any],
    now: datetime,
) -> list[RawItem]:
    section_max_items = int(source.get("section_max_items") or 8)
    params = {"page": 1, "pageSize": section_max_items, "queryKey": "", "orderKey": ""}
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "Referer": XSSC_HOME_URL,
        "User-Agent": BROWSER_UA,
    }

    notice_resp = session.post(
        f"{XSSC_DOC_API}/{XSSC_NOTICE_CHANNEL_ID}/yes",
        params=params,
        data="null",
        headers=headers,
        timeout=25,
    )
    notice_resp.raise_for_status()
    notice_resp.encoding = notice_resp.encoding or notice_resp.apparent_encoding

    search_body = {
        "type": None,
        "researchArea": None,
        "keyword": None,
        "nameChinese": None,
        "meetingCode": None,
        "dataStart": None,
        "dataStartClose": None,
    }
    dynamic_resp = session.post(
        XSSC_PRE_EVENT_API,
        params=params,
        json=search_body,
        headers={key: value for key, value in headers.items() if key.lower() != "content-type"},
        timeout=25,
    )
    dynamic_resp.raise_for_status()
    dynamic_resp.encoding = dynamic_resp.encoding or dynamic_resp.apparent_encoding

    items = parse_xssc_notice_items(notice_resp.json(), source, now)
    items.extend(parse_xssc_dynamic_items(dynamic_resp.json(), source, now))
    return items[: int(source.get("max_items") or len(items))]


def jina_reader_url(url: str) -> str:
    return f"https://r.jina.ai/{url}"


def parse_sciencedirect_issue_items(
    issue_markdown: str,
    source: dict[str, Any],
    now: datetime,
) -> list[RawItem]:
    title_match = re.search(
        r"Title:\s*Fundamental Research\s*\|\s*(Vol\s+\d+,\s*Issue\s+\d+,\s*Pages\s+[^(\n]+(?:\([^)]+\))?)",
        issue_markdown,
        flags=re.I,
    )
    issue_label = clean_feed_summary_text(title_match.group(1), max_chars=120) if title_match else "最近一期"
    issue_date = parse_date_any(title_match.group(1) if title_match else "", now)
    out: list[RawItem] = []
    max_items = int(source.get("max_items") or 80)
    pattern = re.compile(
        r"select article\s+(?P<title>.+?)\n(?P<body>.*?)(?=\n\s*\d+\.\s+select article|\n\s*\d+\.\s+###|\Z)",
        flags=re.I | re.S,
    )
    for match in pattern.finditer(issue_markdown):
        title = clean_grant_policy_title(match.group("title"))
        body = match.group("body")
        if not title or title.lower() in {"outside front cover", "inside front cover"}:
            continue
        pdf_match = re.search(
            r"https://www\.sciencedirect\.com/science/article/pii/([^)/?#]+)",
            body,
            flags=re.I,
        )
        if not pdf_match:
            continue
        pii = pdf_match.group(1)
        article_url = f"https://www.sciencedirect.com/science/article/pii/{pii}"
        abstract = ""
        abstract_match = re.search(
            r"#####\s*Abstract\s*\n+(?P<abstract>.*?)(?=\n\s*\d+\.\s+select article|\n\s*\d+\.\s+###|\n\s*#####|\Z)",
            body,
            flags=re.I | re.S,
        )
        if abstract_match:
            abstract = clean_feed_summary_text(abstract_match.group("abstract"), max_chars=1400)
            if metadata_only_journal_summary(abstract):
                abstract = ""
        meta = grant_policy_meta(source, "基础研究期刊")
        meta["issue_label"] = issue_label
        if abstract:
            meta["summary"] = abstract
            meta["summary_source"] = "sciencedirect_latest_issue"
        out.append(
            RawItem(
                site_id=str(source["site_id"]),
                site_name=str(source["site_name"]),
                source=str(source["source"]),
                title=title,
                url=article_url,
                published_at=issue_date,
                meta=meta,
            )
        )
        if len(out) >= max_items:
            break
    return out


def crossref_issue_alternative(session: requests.Session, source: dict[str, Any], now: datetime) -> list[RawItem]:
    """Use verified bibliographic records only. 'Issued in December' has no publication day."""
    resp = session.get(
        "https://api.crossref.org/journals/2667-3258/works",
        params={
            "filter": f"type:journal-article,from-pub-date:{(now - timedelta(days=120)).date()},until-pub-date:{now.date()}",
            "sort": "issued", "order": "desc", "rows": 20,
            "select": "DOI,container-title,issued,published-online,title",
        }, timeout=15,
    )
    resp.raise_for_status()
    out, seen = [], set()
    for x in resp.json().get("message", {}).get("items", []):
        titles = x.get("title") or []
        text = clean_grant_policy_title(BeautifulSoup(titles[0], "html.parser").get_text(" ", strip=True)) if titles else ""
        doi = str(x.get("DOI") or "").lower()
        if ("Fundamental Research" not in (x.get("container-title") or []) or
                not re.fullmatch(r"10\.1016/j\.fmre\.[a-z0-9.-]+", doi) or doi in seen or not text or
                re.match(r"(?i)^(editorial board|contents|front matter|cover image)\b", text)):
            continue
        parts = (x.get("issued", {}).get("date-parts") or [[]])[0]
        try:
            if len(parts) not in (2, 3):
                continue
            day = date(*parts[:2], parts[2] if len(parts) == 3 else 1)
        except (TypeError, ValueError):
            continue
        if day > now.date() or day < (now - timedelta(days=151)).date():
            continue
        seen.add(doi)
        out.append(RawItem(
            site_id=source["site_id"], site_name=source["site_name"],
            source="Fundamental Research · Crossref 题录",
            title=text, url="https://doi.org/" + doi,
            published_at=datetime.combine(day, datetime.min.time(), tzinfo=UTC) if len(parts) == 3 else None,
            meta={"grant_source_type": "journal", "grant_topic": "期刊论文",
                  "index_month": day.strftime("%Y-%m"), "from_crossref": True},
        ))
    if not out:
        raise ValueError("No verified journal records in backup index")
    return out


def fetch_sciencedirect_latest_issue_items(
    session: requests.Session,
    source: dict[str, Any],
    now: datetime,
) -> list[RawItem]:
    issues_resp = session.get(jina_reader_url(str(source["url"])), timeout=35)
    issues_resp.raise_for_status()
    latest_match = re.search(
        r"\[Latest issue\]\((https://www\.sciencedirect\.com/journal/fundamental-research/vol/\d+/issue/\d+)\)",
        issues_resp.text,
    ) or re.search(
        r"\[Volume\s+\d+,\s*Issue\s+\d+\]\((https://www\.sciencedirect\.com/journal/fundamental-research/vol/\d+/issue/\d+)\)",
        issues_resp.text,
    )
    if not latest_match:
        raise ValueError("ScienceDirect latest issue link not found")
    issue_url = latest_match.group(1)
    issue_resp = session.get(jina_reader_url(issue_url), timeout=60)
    issue_resp.raise_for_status()
    return parse_sciencedirect_issue_items(issue_resp.text, source, now)


MEETING_IDS = frozenset({"grant_xssc", "grant_xssc_news", "grant_shuangqing"})


def parse_shuangqing_items(html: str, source: dict[str, Any], now: datetime) -> list[RawItem]:
    """Read only numbered forum reports with their own publishing date."""
    items: list[RawItem] = []
    seen_urls: set[str] = set()
    issues: set[int] = set()
    for anchor in BeautifulSoup(html, "html.parser").select("li a[href]"):
        title = clean_grant_policy_title(anchor.get("title") or anchor.get_text(" ", strip=True))
        issue = re.match(r"^第\s*(\d{1,6})\s*期\s*双清论坛", title)
        if not issue or title.endswith(("...", "…")):
            continue
        href = urlparse(urljoin(source["url"], str(anchor["href"]).strip()))
        if href.scheme != "https" or href.netloc not in {"nsfc.gov.cn", "www.nsfc.gov.cn"}:
            continue
        if not re.fullmatch(r"/p1/(?:\d+/)+\d+\.html", href.path):
            continue
        link = "https://www.nsfc.gov.cn" + href.path
        if link in seen_urls or int(issue[1]) in issues:
            continue
        # A meeting can take place weeks before NSFC reports it. Use the date
        # next to that row, never a day mentioned in a title or adjacent entry.
        row = anchor.find_parent("li")
        dates = [s.strip() for s in row.stripped_strings if re.fullmatch(r"20\d\d-\d\d-\d\d", s.strip())]
        if len(dates) != 1:
            continue
        try:
            when = datetime.strptime(dates[0], "%Y-%m-%d").replace(tzinfo=SH_TZ)
        except ValueError:
            continue
        if when > now:
            continue
        seen_urls.add(link)
        issues.add(int(issue[1]))
        items.append(RawItem(site_id=source["site_id"], site_name=source["site_name"], source=source["source"],
                             title=title, url=link, published_at=when.astimezone(UTC),
                             meta=grant_policy_meta(source, "双清论坛")))
    items.sort(key=lambda row: row.published_at, reverse=True)
    return items[:int(source["max_items"])]


def fetch_shuangqing_items(session: requests.Session, source: dict[str, Any], now: datetime) -> list[RawItem]:
    response = session.get(source["url"], timeout=25)
    response.raise_for_status()
    # The published page is UTF-8 even when the HTTP header defaults to Latin-1.
    return parse_shuangqing_items(response.content.decode("utf-8-sig"), source, now)


def retain_meeting_history(payload: dict[str, Any], previous: dict[str, Any], checked_at: str) -> None:
    """A failed source keeps its own last complete snapshot, never a fresh timestamp."""
    current = payload["items"]
    previous_sources = {s["site_id"]: s for s in previous.get("sources", []) if isinstance(s, dict) and s.get("site_id")}
    for source in payload["sources"]:
        site = source["site_id"]
        if site not in MEETING_IDS:
            continue
        source["attempted_at"] = checked_at
        if source["ok"] and source["item_count"]:
            source["last_success_at"] = checked_at
            continue
        old = previous_sources.get(site, {})
        stamp = old.get("last_success_at") or (previous.get("generated_at") if old.get("ok") else None)
        if not stamp:
            continue
        cached = [row for row in previous.get("items", []) if isinstance(row, dict) and row.get("site_id") == site]
        if cached:
            source.update(last_success_at=stamp, cached=True, retained=len(cached))
            current.extend(dict(row, meeting_cached_at=stamp) for row in cached)
    # The NSFC home page can carry the same report. Keep a single link and
    # prefer the numbered listing. Fragment routes on XSSC are distinct URLs.
    forum_links = {r["url"] for r in current if r.get("site_id") == "grant_shuangqing"}
    if forum_links:
        current[:] = [r for r in current if r.get("site_id") != "grant_nsfc" or r.get("url") not in forum_links]
    current.sort(key=lambda r: (r.get("grant_date_status") == "known",
                                parse_iso(r.get("published_at")) or datetime.min.replace(tzinfo=UTC)), reverse=True)
    payload["total_items"] = len(current)


def fetch_grant_policy_source(
    session: requests.Session,
    source: dict[str, Any],
    now: datetime,
) -> tuple[list[RawItem], dict[str, Any]]:
    start = time.perf_counter()
    error = None
    items: list[RawItem] = []
    try:
        if source.get("kind") == "qstheory_policy":
            seen_urls: set[str] = set()
            source_urls = [str(source["url"]), *[str(url) for url in source.get("section_urls", ())]]
            for page_url in source_urls:
                resp = session.get(page_url, timeout=25)
                resp.raise_for_status()
                resp.encoding = resp.encoding or resp.apparent_encoding
                for item in parse_qstheory_policy_items(resp.text, source, now, base_url=page_url):
                    if item.url in seen_urls:
                        continue
                    seen_urls.add(item.url)
                    items.append(item)
                    if len(items) >= int(source.get("max_items") or 20):
                        break
                if len(items) >= int(source.get("max_items") or 20):
                    break
        elif source.get("kind") == "sciengine_current_issue":
            resp = session.get(
                str(source.get("api_url") or source["url"]),
                timeout=25,
                headers={"Referer": str(source["url"])},
            )
            resp.raise_for_status()
            items = parse_sciengine_current_issue_items(resp.json(), source, now)
        elif source.get("kind") == "sciencedirect_latest_issue":
            try:
                items = fetch_sciencedirect_latest_issue_items(session, source, now)
                if not items:
                    raise ValueError("No verified articles")
            except (requests.RequestException, ValueError):
                items = crossref_issue_alternative(session, source, now)
        elif source.get("kind") == "xssc_news":
            items = fetch_xssc_news_items(session, source, now)
        elif source.get("kind") == "xssc_sections":
            items = fetch_xssc_section_items(session, source, now)
        elif source.get("kind") == "nsfc_shuangqing":
            items = fetch_shuangqing_items(session, source, now)
        else:
            resp = session.get(str(source["url"]), timeout=25)
            resp.raise_for_status()
        if source.get("kind") == "national_calls":
            items = [
                RawItem(site_id=source["site_id"], site_name=source["site_name"], source=source["source"],
                        title=row["title"], url=row["url"],
                        published_at=datetime.fromisoformat(row["date"]).replace(tzinfo=SH_TZ).astimezone(UTC),
                        meta=grant_policy_meta(source, "国家项目通知"))
                for row in funding_calls.most_rows(resp.content, now)[:source["max_items"]]
            ]
        elif source.get("kind") == "rss":
            items = parse_grant_policy_feed_items(resp.content, source, now)
        elif source.get("kind") not in {"qstheory_policy", "sciengine_current_issue", "sciencedirect_latest_issue", "xssc_sections", "xssc_news", "nsfc_shuangqing"}:
            resp.encoding = resp.encoding or resp.apparent_encoding
            items = parse_grant_policy_html_items(resp.text, source, now)
        if source["site_id"] in MEETING_IDS and not items:
            raise ValueError("No verified meeting reports returned")
        enrich_grant_policy_journal_items(session, items)
    except Exception as exc:
        error = str(exc)

    status = {
        "site_id": source["site_id"],
        "site_name": source["site_name"],
        "ok": error is None,
        "item_count": len(items),
        "duration_ms": int((time.perf_counter() - start) * 1000),
        "error": error,
        "source_group": "grant_policy",
        "source_url": source.get("homepage_url") or source.get("url"),
        "candidate": error is not None or len(items) == 0,
    }
    if items and items[0].meta.get("from_crossref"):
        status["fallback"] = "crossref"
    return items, status


def collect_grant_policy_sources(session: requests.Session, now: datetime) -> tuple[list[RawItem], list[dict[str, Any]]]:
    items: list[RawItem] = []
    statuses: list[dict[str, Any]] = []
    for source in GRANT_POLICY_SOURCES:
        source_items, status = fetch_grant_policy_source(session, source, now)
        items.extend(source_items)
        statuses.append(status)
    return items, statuses


def grant_policy_record_from_raw(raw: RawItem, now: datetime) -> dict[str, Any]:
    published = raw.published_at
    meta = raw.meta if isinstance(raw.meta, dict) else {}
    grant_source_type = str(meta.get("grant_source_type") or "public")
    tier_rank = 0 if grant_source_type in {"official", "policy"} else 1 if grant_source_type in {"research_policy", "conference"} else 3
    date_known = published is not None
    record_url = raw.url if raw.site_id in {"grant_xssc", "grant_xssc_news"} and "#/" in raw.url else normalize_url(raw.url)
    record = {
        "id": make_item_id(raw.site_id, raw.source, raw.title, raw.url),
        "site_id": raw.site_id,
        "site_name": raw.site_name,
        "source": raw.source,
        "title": clean_grant_policy_title(raw.title),
        "title_zh": clean_grant_policy_title(raw.title),
        "url": record_url,
        "published_at": iso(published),
        "first_seen_at": iso(now),
        "last_seen_at": iso(now),
        "grant_date_status": "known" if date_known else "unknown",
        "grant_date_label": "已核发布时间" if date_known else (
            f"{meta['index_month']} 刊期 · 日期未标明" if meta.get("index_month") else "日期待核"
        ),
        "ai_label": "research_policy",
        "ai_score": 0,
        "source_tier": "grant_policy",
        "source_tier_label": "国自然/科研政策",
        "source_tier_rank": tier_rank,
        "grant_topic": meta.get("grant_topic"),
        "grant_source_type": grant_source_type,
    }
    summary = clean_feed_summary_text(meta.get("summary"), max_chars=1600)
    if summary and not metadata_only_journal_summary(summary):
        record["summary"] = summary
    return sanitize_public_payload(record)


def add_grant_policy_journal_bilingual_fields(
    records: list[dict[str, Any]],
    session: requests.Session | None = None,
    cache: dict[str, str] | None = None,
    max_new_translations: int = 0,
) -> tuple[list[dict[str, Any]], dict[str, str] | None]:
    translated_now = 0
    translation_deadline = time.monotonic() + 30
    cache_map = cache if cache is not None else {}
    for record in records:
        if str(record.get("grant_source_type") or "") != "journal":
            continue
        title = clean_grant_policy_title(str(record.get("title") or ""))
        if title and is_mostly_english(title):
            record["title_en"] = title
            zh_title = str(record.get("title_zh") or "").strip()
            if zh_title == title or not has_cjk(zh_title):
                zh_title = cache_map.get(title, "")
            if (
                not zh_title
                and session is not None
                and translated_now < max(0, max_new_translations)
                and time.monotonic() < translation_deadline
            ):
                translated_now += 1
                translated = translate_to_zh_cn(session, title)
                if translated and has_cjk(translated):
                    zh_title = translated
                    cache_map[title] = translated

            if zh_title and has_cjk(zh_title):
                record["title_zh"] = clean_grant_policy_title(zh_title)
                record["title_bilingual"] = f"{record['title_zh']} / {title}"

        summary = clean_feed_summary_text(record.get("summary"), max_chars=1200)
        if summary and is_mostly_english(summary):
            cache_key = f"summary::{hashlib.sha1(summary.encode('utf-8')).hexdigest()}"
            zh_summary = str(record.get("summary_zh") or "").strip()
            if not has_cjk(zh_summary):
                zh_summary = cache_map.get(cache_key, "")
            if (
                not zh_summary
                and session is not None
                and translated_now < max(0, max_new_translations)
                and time.monotonic() < translation_deadline
            ):
                translated_now += 1
                translated = translate_to_zh_cn(session, summary)
                if translated and has_cjk(translated):
                    zh_summary = clean_feed_summary_text(translated, max_chars=1200)
                    cache_map[cache_key] = zh_summary
            if zh_summary and has_cjk(zh_summary):
                record["summary_zh"] = zh_summary

    return records, cache


def build_grant_policy_payload(
    items: list[RawItem],
    statuses: list[dict[str, Any]],
    *,
    generated_at: str,
    window_hours: int,
    now: datetime,
    session: requests.Session | None = None,
    title_cache: dict[str, str] | None = None,
    max_new_translations: int = 0,
) -> dict[str, Any]:
    records = [grant_policy_record_from_raw(item, now) for item in items]
    records, title_cache = add_grant_policy_journal_bilingual_fields(
        records,
        session=session,
        cache=title_cache,
        max_new_translations=max_new_translations,
    )
    records = dedupe_items_by_title_url(records, random_pick=False)
    records.sort(
        key=lambda item: (
            item.get("grant_date_status") == "known",
            parse_iso(item.get("published_at")) or datetime.min.replace(tzinfo=UTC),
        ),
        reverse=True,
    )
    sources = [
        {
            "site_id": status.get("site_id"),
            "site_name": status.get("site_name"),
            "site_display_name": (
                "Fundamental Research（基础研究，基金委主管/主办的期刊）"
                if status.get("site_id") == "grant_fundamental_research"
                else "中国科学基金（基金委主管/主办的期刊）"
                if status.get("site_id") == "grant_bnsfc"
                else status.get("site_name")
            ),
            "ok": status.get("ok"),
            "item_count": status.get("item_count"),
            "candidate": status.get("candidate"),
            "url": status.get("source_url"),
            "error": status.get("error"),
        }
        for status in statuses
    ]
    return {
        "generated_at": generated_at,
        "window_hours": window_hours,
        "topic": "国自然/科研政策",
        "total_items": len(records),
        "items": records,
        "sources": sources,
        "reference_sources": list(GRANT_POLICY_REFERENCE_SOURCES),
        "notes": [
            "微信公众号不混入国自然专题；慢教授公众号走独立专题。",
            "国际项目库 v1 仅作为对标入口，不做全量项目抓取。",
            "无稳定 RSS 的站点以公开页面轻量解析和状态候选方式接入。",
        ],
    }


MARKDOWN_LINK_RE = re.compile(r"(!?)\[([^\]]{0,180})\]\((https?://[^)\s]+)\)")


def github_api_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{BROWSER_UA} AI-News-Radar-GitHub-Project-Radar/0.1",
    }
    token = first_non_empty(os.getenv("GITHUB_TOKEN"), os.getenv("GH_TOKEN"))
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def github_api_get_json(session: requests.Session, url: str) -> Any:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.github.com":
        raise ValueError("Unrecognized repository API")
    resp = session.get(url, headers=github_api_headers(), timeout=25, allow_redirects=False)
    if 300 <= resp.status_code < 400:
        raise ValueError("Repository moved; review the configured source")
    resp.raise_for_status()
    return resp.json()


def github_repo_from_url(raw_url: str) -> tuple[str, str]:
    url = (raw_url or "").strip().replace("&amp;", "&")
    parsed = urlparse(url)
    if "hellogithub.com" in parsed.netloc.lower():
        target = dict(parse_qsl(parsed.query)).get("target") or ""
        if target:
            return github_repo_from_url(target)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        return "", ""
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        return "", ""
    owner, repo = parts[0].strip(), parts[1].strip()
    if owner.lower() in {"sponsors", "topics", "collections", "marketplace", "features"}:
        return "", ""
    repo = re.sub(r"\.git$", "", repo, flags=re.IGNORECASE)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        return "", ""
    full_name = f"{owner}/{repo}"
    if full_name.lower() in GITHUB_PROJECT_EXCLUDED_REPOS:
        return "", ""
    return full_name, f"https://github.com/{owner}/{repo}"


def clean_markdown_context(line: str, max_chars: int = 260) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", line or "")
    text = MARKDOWN_LINK_RE.sub(lambda m: m.group(2).strip() or " ", text)
    text = htmlish_to_text(text)
    text = re.sub(r"^\s*(?:[-*+]|\d+[、.)）])\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip(" -—：:。")
    text = maybe_fix_mojibake(text)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def meaningful_project_title(label: str, full_name: str) -> str:
    title = htmlish_to_text(label or "")
    title = re.sub(r"\s+", " ", title).strip()
    if not title or title.lower() in {"github", "github repo", "repo", "source", "源码", "开源", "项目", "代码", "地址", "via"}:
        title = full_name.rsplit("/", 1)[-1]
    return title[:100]


def github_project_base_score(candidate: dict[str, Any]) -> int:
    source_weight = int(candidate.get("source_weight") or 0)
    context = f"{candidate.get('mention_title') or ''} {candidate.get('summary') or ''}".lower()
    fun_bonus = min(18, sum(3 for keyword in GITHUB_PROJECT_FUN_KEYWORDS if keyword.lower() in context))
    chinese_bonus = 8 if has_cjk(context) else 0
    ai_bonus = 6 if re.search(r"\b(ai|llm|agent|codex|claude|gpt)\b|人工智能|大模型|智能体", context, flags=re.IGNORECASE) else 0
    return min(82, source_weight + fun_bonus + chinese_bonus + ai_bonus)


def parse_github_project_markdown(
    markdown: str,
    *,
    source: dict[str, Any],
    source_url: str,
    source_title: str,
    now: datetime,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in (markdown or "").splitlines():
        if "github.com" not in line.lower():
            continue
        for match in MARKDOWN_LINK_RE.finditer(line):
            if match.group(1) == "!":
                continue
            full_name, repo_url = github_repo_from_url(match.group(3))
            if not full_name or full_name.lower() in seen:
                continue
            seen.add(full_name.lower())
            summary = clean_markdown_context(line)
            out.append(
                {
                    "repo_full_name": full_name,
                    "repo_url": repo_url,
                    "mention_title": meaningful_project_title(match.group(2), full_name),
                    "summary": summary,
                    "site_id": source["site_id"],
                    "site_name": source["site_name"],
                    "source": source_title,
                    "source_url": source_url,
                    "source_note": source.get("source_note") or "",
                    "source_weight": source.get("source_weight") or 0,
                    "first_seen_at": iso(now),
                    "base_score": 0,
                }
            )
    for item in out:
        item["base_score"] = github_project_base_score(item)
    return out


def github_raw_url(repo: str, branch: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def fetch_github_source_markdowns(session: requests.Session, source: dict[str, Any]) -> list[tuple[str, str, str]]:
    if source.get("readme_url"):
        resp = session.get(str(source["readme_url"]), headers={"User-Agent": BROWSER_UA}, timeout=25)
        resp.raise_for_status()
        return [(str(source.get("source_url") or source["readme_url"]), str(source["site_name"]), resp.text)]

    repo = str(source["repo"])
    branch = str(source.get("branch") or "master")
    path = str(source.get("path") or "")
    pattern = re.compile(str(source.get("file_pattern") or r".*\.md$"))
    # Both publications maintain a public issue index. Only accept exact paths
    # in their own repository, never URLs embedded in arbitrary markdown.
    data = []
    if source["site_id"] in {"github_hellogithub", "github_weekly"}:
        try:
            index = session.get(github_raw_url(repo, branch, "README.md"), timeout=15)
            index.raise_for_status()
            entries = re.findall(r"\]\(\s*(?:\./|/)?" + re.escape(path) + r"/([\w.-]+\.md)\s*\)", index.text)
            data = [{"name": name} for name in dict.fromkeys(entries) if pattern.fullmatch(name)]
        except requests.RequestException:
            pass
    if not data:
        data = github_api_get_json(session, f"https://api.github.com/repos/{repo}/contents/{path}?ref={branch}")
    if not isinstance(data, list):
        raise ValueError("GitHub issue index unavailable")

    files: list[tuple[int, str, str]] = []
    for entry in data:
        name = str(entry.get("name") or "")
        m = pattern.search(name)
        if not m:
            continue
        try:
            order = int(m.group(1))
        except Exception:
            order = 0
        if not pattern.fullmatch(name):
            continue
        download_url = github_raw_url(repo, branch, f"{path}/{name}".strip("/"))
        files.append((order, name, download_url))
    files.sort(reverse=True)

    out: list[tuple[str, str, str]] = []
    for _, name, download_url in files[: int(source.get("max_files") or 3)]:
        resp = session.get(download_url, headers={"User-Agent": BROWSER_UA}, timeout=25)
        resp.raise_for_status()
        source_url = str(source.get("issue_url_template") or "").format(name=name) or download_url
        source_issue_name = re.sub(r"\.md$", "", name)
        source_title = f"{source['site_name']} · {source_issue_name}"
        out.append((source_url, source_title, resp.text))
    return out


def collect_github_project_sources(session: requests.Session, now: datetime) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    all_candidates: list[dict[str, Any]] = []
    statuses: list[dict[str, Any]] = []
    for source in GITHUB_PROJECT_SOURCES:
        start = time.perf_counter()
        error = None
        candidates: list[dict[str, Any]] = []
        try:
            for source_url, source_title, markdown in fetch_github_source_markdowns(session, source):
                candidates.extend(
                    parse_github_project_markdown(
                        markdown,
                        source=source,
                        source_url=source_url,
                        source_title=source_title,
                        now=now,
                    )
                )
            if not candidates:
                raise ValueError("No verified project links in issue index")
            candidates.sort(key=lambda item: item.get("base_score") or 0, reverse=True)
            candidates = candidates[: int(source.get("max_candidates") or 40)]
            all_candidates.extend(candidates)
        except Exception as exc:
            error = str(exc)
        statuses.append(
            {
                "site_id": source["site_id"],
                "site_name": source["site_name"],
                "ok": error is None,
                "item_count": len({item.get("repo_full_name") for item in candidates}),
                "duration_ms": int((time.perf_counter() - start) * 1000),
                "error": error,
                "source_group": "github_projects",
                "source_url": source.get("source_url") or f"https://github.com/{source.get('repo')}",
                "candidate": error is not None or len(candidates) == 0,
            }
        )
    return all_candidates, statuses


def select_github_repos_for_meta(candidates: list[dict[str, Any]], limit: int = GITHUB_PROJECT_META_LIMIT) -> list[str]:
    best: dict[str, int] = {}
    for item in candidates:
        full_name = str(item.get("repo_full_name") or "")
        if not full_name:
            continue
        best[full_name] = max(best.get(full_name, 0), int(item.get("base_score") or 0))
    return [
        full_name
        for full_name, _ in sorted(best.items(), key=lambda pair: pair[1], reverse=True)[:limit]
    ]


def fetch_github_repo_meta(session: requests.Session, full_name: str) -> dict[str, Any]:
    if getattr(session, "_radar_gh_limit", False):
        return {}
    try:
        data = github_api_get_json(session, f"https://api.github.com/repos/{full_name}")
    except requests.HTTPError as exc:
        if getattr(exc.response, "status_code", None) in (403, 429):
            session._radar_gh_limit = True
        return {}
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        "full_name": data.get("full_name") or full_name,
        "description": clean_feed_summary_text(data.get("description"), max_chars=360),
        "stars": int(data.get("stargazers_count") or 0),
        "forks": int(data.get("forks_count") or 0),
        "watchers": int(data.get("subscribers_count") or 0),
        "language": data.get("language") or "",
        "topics": [str(t) for t in (data.get("topics") or [])[:8]],
        "homepage": data.get("homepage") or "",
        "updated_at": data.get("updated_at") or "",
        "pushed_at": data.get("pushed_at") or "",
        "archived": bool(data.get("archived")),
        "disabled": bool(data.get("disabled")),
    }


def github_project_score(record: dict[str, Any], now: datetime) -> int:
    stars = max(0, int(record.get("stars") or 0))
    source_weight = int(record.get("source_weight") or 0)
    source_count = int(record.get("source_count") or 1)
    context = " ".join(
        [
            str(record.get("title") or ""),
            str(record.get("summary") or ""),
            str(record.get("description") or ""),
            " ".join(record.get("topics") or []),
        ]
    ).lower()
    fun_bonus = min(18, sum(3 for keyword in GITHUB_PROJECT_FUN_KEYWORDS if keyword.lower() in context))
    beginner_bonus = 12 if "github_hellogithub" in set(record.get("source_ids") or []) else 0
    weekly_bonus = 7 if "github_weekly" in set(record.get("source_ids") or []) else 0
    chinese_bonus = 7 if has_cjk(context) else 0
    multi_bonus = min(10, max(0, source_count - 1) * 5)
    star_score = min(24, int(math.log10(stars + 1) * 6)) if stars else 0
    updated = parse_iso(record.get("pushed_at") or record.get("updated_at"))
    freshness = 0
    if updated:
        days = max(0, (now - updated).days)
        if days <= 45:
            freshness = 8
        elif days <= 180:
            freshness = 5
        elif days <= 365:
            freshness = 2
    penalty = 18 if record.get("archived") or record.get("disabled") else 0
    return max(1, min(100, source_weight + fun_bonus + beginner_bonus + weekly_bonus + chinese_bonus + multi_bonus + star_score + freshness - penalty))


def github_project_reason(record: dict[str, Any]) -> str:
    mention_summaries = [str(item) for item in (record.get("mention_summaries") or []) if item]
    desc = first_non_empty(mention_summaries[0] if mention_summaries else "", record.get("description"), record.get("summary"), record.get("title"))
    desc = re.sub(r"^[^：:]{1,48}[：:]\s*", "", desc).strip() or desc
    sources_list = [str(item) for item in (record.get("recommend_sources") or []) if item]
    sources = "、".join(sources_list)
    stars = int(record.get("stars") or 0)
    language = first_non_empty(record.get("language"), "未标注语言")
    topics = [str(item) for item in (record.get("topics") or []) if item][:4]
    hay = " ".join(
        [
            str(record.get("title") or ""),
            str(record.get("description") or ""),
            str(record.get("summary") or ""),
            " ".join(mention_summaries),
            " ".join(topics),
        ]
    ).lower()
    fun_bits: list[str] = []
    if len(sources_list) > 1:
        fun_bits.append(f"被 {sources} 同时推荐")
    else:
        fun_bits.append(f"被 {sources or '公开 GitHub 来源'} 推荐")
    if stars:
        fun_bits.append(f"GitHub 约 {stars:,} stars，已有真实关注度")
    if language and language != "未标注语言":
        fun_bits.append(f"主要用 {language} 写成")
    if re.search(r"game|游戏|斗地主|poker|solar|visual|3d|browser|desktop|gui|可视化|桌面|浏览器", hay):
        fun_bits.append("能直接打开体验，反馈很直观")
    if re.search(r"ai|llm|mcp|agent|voice|speech|asr|whisper|claude|codex|gemini|智能|语音", hay):
        fun_bits.append("和 AI/Agent 工作流有连接点")
    if re.search(r"cli|terminal|docker|self-host|offline|local|本地|离线|自托管|命令行", hay):
        fun_bits.append("适合自己部署或顺手改造")
    if topics:
        fun_bits.append(f"主题标签：{' / '.join(topics)}")
    return f"项目用途：{desc} 好玩在哪里：{'；'.join(fun_bits[:4])}。"


def select_balanced_github_project_records(records: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    sorted_records = sorted(
        records,
        key=lambda item: (int(item.get("github_project_score") or 0), int(item.get("stars") or 0)),
        reverse=True,
    )
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()

    for source_id in (source["site_id"] for source in GITHUB_PROJECT_SOURCES):
        source_records = [
            item
            for item in sorted_records
            if source_id in set(item.get("source_ids") or [])
        ][:GITHUB_PROJECT_MIN_PER_SOURCE]
        for item in source_records:
            repo = str(item.get("repo_full_name") or item.get("id") or "")
            if repo and repo not in selected_ids:
                selected.append(item)
                selected_ids.add(repo)

    for item in sorted_records:
        if len(selected) >= limit:
            break
        repo = str(item.get("repo_full_name") or item.get("id") or "")
        if repo and repo not in selected_ids:
            selected.append(item)
            selected_ids.add(repo)

    return sorted(
        selected[:limit],
        key=lambda item: (int(item.get("github_project_score") or 0), int(item.get("stars") or 0)),
        reverse=True,
    )


def build_github_projects_payload(
    candidates: list[dict[str, Any]],
    statuses: list[dict[str, Any]],
    *,
    generated_at: str,
    now: datetime,
    session: requests.Session,
) -> dict[str, Any]:
    meta_by_repo = {
        full_name: fetch_github_repo_meta(session, full_name)
        for full_name in select_github_repos_for_meta(candidates)
    }

    by_repo: dict[str, dict[str, Any]] = {}
    for item in candidates:
        full_name = str(item.get("repo_full_name") or "")
        if not full_name:
            continue
        record = by_repo.setdefault(
            full_name,
            {
                "repo_full_name": full_name,
                "url": item.get("repo_url") or f"https://github.com/{full_name}",
                "title": item.get("mention_title") or full_name.rsplit("/", 1)[-1],
                "title_zh": item.get("mention_title") or full_name.rsplit("/", 1)[-1],
                "source_ids": [],
                "recommend_sources": [],
                "source_urls": [],
                "mention_summaries": [],
                "source_weight": 0,
                "first_seen_at": item.get("first_seen_at") or generated_at,
                "last_seen_at": generated_at,
            },
        )
        source_id = str(item.get("site_id") or "")
        if source_id and source_id not in record["source_ids"]:
            record["source_ids"].append(source_id)
        source_name = str(item.get("site_name") or item.get("source") or "")
        if source_name and source_name not in record["recommend_sources"]:
            record["recommend_sources"].append(source_name)
        source_url = str(item.get("source_url") or "")
        if source_url and source_url not in record["source_urls"]:
            record["source_urls"].append(source_url)
        summary = clean_feed_summary_text(item.get("summary"), max_chars=260)
        if summary and summary not in record["mention_summaries"]:
            record["mention_summaries"].append(summary)
        record["source_weight"] = max(int(record.get("source_weight") or 0), int(item.get("source_weight") or 0))

    records: list[dict[str, Any]] = []
    for full_name, record in by_repo.items():
        meta = meta_by_repo.get(full_name) or {}
        primary_source_id = record["source_ids"][0] if record["source_ids"] else "github_projects"
        primary_source_name = record["recommend_sources"][0] if record["recommend_sources"] else "GitHub项目"
        description = first_non_empty(meta.get("description"), record["mention_summaries"][0] if record["mention_summaries"] else "")
        title = record.get("title") or meta.get("full_name") or full_name
        merged = {
            "id": make_item_id(primary_source_id, primary_source_name, title, record["url"]),
            "site_id": primary_source_id,
            "site_name": primary_source_name,
            "source": primary_source_name,
            "title": title,
            "title_zh": title,
            "url": record["url"],
            "published_at": None,
            "first_seen_at": record.get("first_seen_at") or generated_at,
            "last_seen_at": generated_at,
            "ai_label": "github_project",
            "ai_score": 0,
            "source_tier": "github_projects",
            "source_tier_label": "GitHub好玩项目",
            "source_tier_rank": 1,
            "repo_full_name": full_name,
            "description": description,
            "summary": first_non_empty(description, record["mention_summaries"][0] if record["mention_summaries"] else ""),
            "mention_summaries": record["mention_summaries"][:4],
            "recommend_sources": record["recommend_sources"],
            "source_ids": record["source_ids"],
            "source_urls": record["source_urls"][:4],
            "source_count": len(record["source_ids"]),
            "source_weight": int(record.get("source_weight") or 0),
            "stars": int(meta.get("stars") or 0),
            "forks": int(meta.get("forks") or 0),
            "watchers": int(meta.get("watchers") or 0),
            "language": meta.get("language") or "",
            "topics": meta.get("topics") or [],
            "homepage": meta.get("homepage") or "",
            "updated_at": meta.get("updated_at") or "",
            "pushed_at": meta.get("pushed_at") or "",
            "archived": bool(meta.get("archived")),
            "disabled": bool(meta.get("disabled")),
            "github_project_date_label": "本次收录",
        }
        score = github_project_score(merged, now)
        merged["github_project_score"] = score
        merged["ai_score"] = score
        merged["github_project_reason"] = github_project_reason(merged)
        merged["ai_relevance_reason"] = merged["github_project_reason"]
        records.append(merged)

    records = select_balanced_github_project_records(records, GITHUB_PROJECT_OUTPUT_LIMIT)
    sources = [
        {
            "site_id": status.get("site_id"),
            "site_name": status.get("site_name"),
            "ok": status.get("ok"),
            "item_count": status.get("item_count"),
            "candidate": status.get("candidate"),
            "url": status.get("source_url"),
            "error": status.get("error"),
        }
        for status in statuses
    ]
    return {
        "generated_at": generated_at,
        "topic": "GitHub好玩项目",
        "ranking": "source_weight_beginner_fun_stars_freshness_v1",
        "total_items": len(records),
        "items": records,
        "sources": sources,
        "notes": [
            "只读取公开 GitHub README / Markdown / API 元数据，不需要 token。",
            "排序不是单纯 star 榜，HelloGitHub 的小白友好和周刊近期筛选会额外加权。",
            "Awesome 在 v1 中作为高质量资源目录入口，不展开每个 Awesome 子列表的二级项目。",
        ],
    }


def apply_public_raw_meta(record: dict[str, Any], raw: RawItem) -> None:
    """Promote safe source metadata needed by public scoring and UI ranking."""
    meta = raw.meta if isinstance(raw.meta, dict) else {}
    for key in PUBLIC_RAW_META_FIELDS:
        if key in meta and meta.get(key) is not None:
            record[key] = sanitize_public_value(meta.get(key))


def decode_escaped_json(raw: str) -> dict[str, Any] | None:
    s = raw.replace('\\"', '"').replace("\\/", "/")
    try:
        return json.loads(s)
    except Exception:
        return None


def extract_waytoagi_history_url(root_html: str) -> str:
    pattern = r'\{\\"id\\":\\"[^\"]+\\",\\"type\\":\\"mention_doc\\",\\"data\\":\{[^\}]+\}\}'
    for raw in re.findall(pattern, root_html):
        obj = decode_escaped_json(raw)
        if not obj:
            continue
        data = obj.get("data", {})
        title = str(data.get("title") or "")
        if "历史更新" in title or "更新日志" in title:
            raw_url = str(data.get("raw_url") or "").strip()
            if raw_url:
                return raw_url
    return WAYTOAGI_HISTORY_FALLBACK


def extract_feishu_client_vars(page_html: str) -> dict[str, Any]:
    marker = "window.DATA = Object.assign({}, window.DATA, { clientVars: Object("
    idx = page_html.find(marker)
    if idx == -1:
        raise ValueError("Cannot locate Feishu clientVars marker")

    start = idx + len(marker)
    depth = 1
    in_str = False
    escaped = False
    end = None

    for i, ch in enumerate(page_html[start:], start):
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue

        if ch == '"':
            in_str = True
            continue

        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                end = i
                break

    if end is None:
        raise ValueError("Cannot parse Feishu clientVars payload")

    payload = page_html[start:end]
    return json.loads(payload)


def block_text(block_data: dict[str, Any]) -> str:
    text_obj = block_data.get("text", {}) if isinstance(block_data, dict) else {}
    initial = text_obj.get("initialAttributedTexts", {}).get("text", {}) if isinstance(text_obj, dict) else {}
    if not isinstance(initial, dict):
        return ""

    def key_int(k: Any) -> int:
        try:
            return int(k)
        except Exception:
            return 0

    return "".join(str(v) for k, v in sorted(initial.items(), key=lambda kv: key_int(kv[0]))).strip()


def clean_update_title(text: str) -> str:
    text = text.replace("《 》", "").replace("《》", "")
    return re.sub(r"\s+", " ", text).strip()


def parse_ym_heading(text: str) -> tuple[int, int] | None:
    m = re.search(r"(20\d{2})\s*年\s*(\d{1,2})\s*月", text)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def parse_md_heading(text: str) -> tuple[int, int] | None:
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def infer_shanghai_year_for_month_day(now_sh: datetime, month: int, day: int) -> int | None:
    year = now_sh.year
    try:
        candidate = date(year, month, day)
    except Exception:
        return None
    if candidate > (now_sh.date() + timedelta(days=2)):
        year -= 1
    return year


def extract_waytoagi_recent_updates_from_block_map(
    block_map: dict[str, Any],
    now_sh: datetime,
    page_url: str,
) -> list[dict[str, Any]]:
    if not isinstance(block_map, dict) or not block_map:
        return []

    ym_by_heading2: dict[str, tuple[int, int]] = {}
    near_log_parent_ids: set[str] = set()

    for bid, block in block_map.items():
        bd = block.get("data", {})
        btype = bd.get("type")
        if btype not in {"heading1", "heading2", "heading3"}:
            continue
        heading_text = block_text(bd)
        if "近7日更新日志" in heading_text or "近 7 日更新日志" in heading_text:
            parent_id = str(bd.get("parent_id") or "").strip()
            if parent_id:
                near_log_parent_ids.add(parent_id)

    heading3_dates: dict[str, date] = {}

    for bid, block in block_map.items():
        bd = block.get("data", {})
        if bd.get("type") != "heading2":
            continue
        ym = parse_ym_heading(block_text(bd))
        if ym:
            ym_by_heading2[bid] = ym

    for bid, block in block_map.items():
        bd = block.get("data", {})
        if bd.get("type") != "heading3":
            continue
        md = parse_md_heading(block_text(bd))
        if not md:
            continue
        month, day = md
        parent = bd.get("parent_id")
        if near_log_parent_ids and parent not in near_log_parent_ids:
            continue
        year = ym_by_heading2.get(parent, (now_sh.year, month))[0]
        inferred = infer_shanghai_year_for_month_day(now_sh, month, day)
        if inferred is not None:
            year = inferred
        try:
            heading3_dates[bid] = date(year, month, day)
        except Exception:
            continue

    parent_map: dict[str, str] = {}
    for bid, block in block_map.items():
        bd = block.get("data", {})
        parent = str(bd.get("parent_id") or "").strip()
        if parent:
            parent_map[bid] = parent

    def nearest_heading_date(block_id: str) -> date | None:
        cur = parent_map.get(block_id)
        hops = 0
        while cur and hops < 20:
            if cur in heading3_dates:
                return heading3_dates[cur]
            cur = parent_map.get(cur)
            hops += 1
        return None

    updates: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for bid, block in block_map.items():
        bd = block.get("data", {})
        if bd.get("type") not in {"bullet", "text", "todo", "ordered"}:
            continue

        day = nearest_heading_date(bid)
        if not day:
            continue
        title = clean_update_title(block_text(bd))
        if not title:
            continue
        key = (day.isoformat(), title)
        if key in seen:
            continue
        seen.add(key)
        updates.append({"date": day.isoformat(), "title": title, "url": page_url})

    return updates


def fetch_waytoagi_recent_7d(session: requests.Session, now_utc: datetime, root_url: str) -> dict[str, Any]:
    now_sh = now_utc.astimezone(SH_TZ)
    root_html = session.get(root_url, timeout=30).text
    history_url = extract_waytoagi_history_url(root_html)

    root_client_vars = extract_feishu_client_vars(root_html)
    root_block_map = root_client_vars.get("data", {}).get("block_map", {})
    updates: list[dict[str, Any]] = extract_waytoagi_recent_updates_from_block_map(root_block_map, now_sh, root_url)

    if history_url and history_url != root_url:
        try:
            history_html = session.get(history_url, timeout=30).text
            history_client_vars = extract_feishu_client_vars(history_html)
            history_block_map = history_client_vars.get("data", {}).get("block_map", {})
            updates.extend(
                extract_waytoagi_recent_updates_from_block_map(history_block_map, now_sh, history_url)
            )
        except Exception:
            pass

    dedup_updates: dict[tuple[str, str], dict[str, Any]] = {}
    for item in updates:
        key = (str(item.get("date") or ""), str(item.get("title") or ""))
        if key[0] and key[1] and key not in dedup_updates:
            dedup_updates[key] = item

    start_date = now_sh.date() - timedelta(days=6)
    end_date = now_sh.date()
    recent = [
        u
        for u in dedup_updates.values()
        if start_date <= date.fromisoformat(str(u.get("date") or "1970-01-01")) <= end_date
    ]
    recent.sort(key=lambda x: (x["date"], x["title"]), reverse=True)
    latest_date = recent[0]["date"] if recent else None
    updates_today = [u for u in recent if u.get("date") == latest_date] if latest_date else []

    warning = "近7日未解析到更新条目" if not recent else None
    return {
        "generated_at": iso(now_utc),
        "timezone": "Asia/Shanghai",
        "root_url": root_url,
        "history_url": history_url,
        "window_days": 7,
        "latest_date": latest_date,
        "count_today": len(updates_today),
        "updates_today": updates_today,
        "count_7d": len(recent),
        "updates_7d": recent,
        "warning": warning,
        "has_error": False,
        "error": None,
    }


def waytoagi_updates_to_raw_items(payload: dict[str, Any], now: datetime) -> list[RawItem]:
    updates = payload.get("updates_today")
    if not isinstance(updates, list):
        updates = []
    out: list[RawItem] = []
    for update in updates:
        if not isinstance(update, dict):
            continue
        title = str(update.get("title") or "").strip()
        url = str(update.get("url") or payload.get("root_url") or WAYTOAGI_DEFAULT).strip()
        if not title or not url:
            continue
        update_date = str(update.get("date") or payload.get("latest_date") or "").strip()
        source = f"社区更新 · {update_date}" if update_date else "社区更新"
        out.append(
            RawItem(
                site_id="waytoagi",
                site_name="WaytoAGI",
                source=source,
                title=title,
                url=url,
                # WaytoAGI update logs only expose a date. Treat currently
                # visible latest-date entries as fresh community signals for
                # the 24h board while the 7d payload keeps exact date context.
                published_at=now,
                meta={"summary": title},
            )
        )
    return out


_PUBLIC_MODE = False


def create_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=1,
        connect=1,
        read=0,
        status=0,
        respect_retry_after_header=False,
        backoff_factor=0.8,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "POST"]),
    )
    if _PUBLIC_MODE:
        if __package__:
            from .public_transport import PublicAdapter
        else:
            from public_transport import PublicAdapter
        adapter = PublicAdapter(max_retries=retry)
        session.max_redirects = 6
    else:
        adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": BROWSER_UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    return session


def extract_next_f_merged(html: str) -> str:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S)
    if not chunks:
        return ""
    merged = "".join(chunks)
    try:
        return bytes(merged, "utf-8").decode("unicode_escape")
    except Exception:
        return merged


def extract_balanced_json(decoded: str, key: str) -> Any:
    idx = decoded.find(key)
    if idx == -1:
        raise ValueError(f"Key not found: {key}")

    start = idx + len(key)
    while start < len(decoded) and decoded[start] != ":":
        start += 1
    start += 1
    while start < len(decoded) and decoded[start] not in "[{":
        start += 1

    open_ch = decoded[start]
    close_ch = "}" if open_ch == "{" else "]"
    depth = 0
    in_str = False
    esc = False
    end = None

    for i, ch in enumerate(decoded[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break

    if end is None:
        raise ValueError(f"Cannot parse JSON block for key: {key}")

    snippet = decoded[start:end]
    snippet = snippet.replace("$undefined", "null")
    snippet = re.sub(r'"\$D([^\"]+)"', r'"\1"', snippet)
    return json.loads(snippet)


def extract_next_data_payload(html: str) -> dict[str, Any] | None:
    m = re.search(
        r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>\s*(\{.*?\})\s*</script>',
        html,
        re.S,
    )
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception:
        return None


def fetch_techurls(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "techurls"
    site_name = "TechURLs"
    r = session.get("https://techurls.com/", timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    out: list[RawItem] = []
    for block in soup.select("div.publisher-block"):
        primary = (
            block.select_one(".publisher-text .primary").get_text(strip=True)
            if block.select_one(".publisher-text .primary")
            else block.get("data-publisher", "unknown")
        )
        secondary = (
            block.select_one(".publisher-text .secondary").get_text(strip=True)
            if block.select_one(".publisher-text .secondary")
            else ""
        )
        source = f"{primary} · {secondary}" if secondary and secondary != primary else primary

        for link_row in block.select("div.publisher-link"):
            a = link_row.select_one("a.article-link")
            if not a or not a.get("href"):
                continue
            title = a.get_text(" ", strip=True)
            url = a["href"].strip()

            time_hint = ""
            aside = link_row.select_one(".aside .text")
            if aside:
                time_hint = aside.get("title", "") or aside.get_text(" ", strip=True)

            published = parse_date_any(time_hint, now)
            out.append(
                RawItem(
                    site_id=site_id,
                    site_name=site_name,
                    source=source,
                    title=title,
                    url=url,
                    published_at=published,
                    meta={"time_hint": time_hint},
                )
            )

    return out


def fetch_buzzing(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "buzzing"
    site_name = "Buzzing"
    r = session.get("https://www.buzzing.cc/feed.json", timeout=30)
    r.raise_for_status()
    payload = r.json()
    items = payload.get("items", [])

    out: list[RawItem] = []
    for it in items:
        title = (it.get("title") or "").strip()
        url = (it.get("url") or "").strip()
        if not title or not url:
            continue
        source = first_non_empty(
            it.get("source"),
            it.get("site_name"),
            it.get("channel"),
            it.get("category"),
            host_of_url(url),
            site_name,
        )
        published = parse_date_any(it.get("date_published") or it.get("date_modified"), now)
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=source,
                title=title,
                url=url,
                published_at=published,
                meta={"raw": {k: it.get(k) for k in ("source", "site_name", "channel", "category")}},
            )
        )
    return out


def fetch_iris(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "iris"
    site_name = "Info Flow"

    r = session.get("https://iris.findtruman.io/web/info_flow", timeout=30)
    r.raise_for_status()
    html = r.text

    m = re.search(r"const\s+feeds\s*=\s*\[(.*?)\]\s*;", html, re.S)
    if not m:
        return []

    section = m.group(1)
    feeds = re.findall(
        r"\{\s*name:\s*'([^']+)'\s*,\s*url:\s*'([^']+)'\s*\}",
        section,
        re.S,
    )

    out: list[RawItem] = []
    deadline = time.monotonic() + 60
    for feed_name, feed_url in feeds:
        if time.monotonic() >= deadline:
            print("[source] iris: subfeed time budget exhausted", flush=True)
            break
        try:
            feed_resp = session.get(feed_url, timeout=(5, 10))
            feed_resp.raise_for_status()
            if feedparser is not None:
                parsed = feedparser.parse(feed_resp.content)
                source_name = str(feed_name or getattr(parsed, "feed", {}).get("title") or "Iris Feed")
                for entry in parsed.entries:
                    title = str(entry.get("title", "")).strip()
                    url = str(entry.get("link", "")).strip()
                    if not title or not url:
                        continue
                    published = (
                        parse_date_any(entry.get("published"), now)
                        or parse_date_any(entry.get("updated"), now)
                        or parse_date_any(entry.get("pubDate"), now)
                    )
                    out.append(
                        RawItem(
                            site_id=site_id,
                            site_name=site_name,
                            source=source_name,
                            title=title,
                            url=url,
                            published_at=published,
                            meta={"feed_url": feed_url},
                        )
                    )
                continue

            entries = parse_feed_entries_via_xml(feed_resp.content)
            source_name = str(feed_name or "Iris Feed")
            for entry in entries:
                out.append(
                    RawItem(
                        site_id=site_id,
                        site_name=site_name,
                        source=source_name,
                        title=entry["title"],
                        url=entry["link"],
                        published_at=parse_date_any(entry.get("published"), now),
                        meta={"feed_url": feed_url},
                    )
                )
        except Exception:
            # Skip blocked/broken sub feeds and keep remaining feeds.
            continue
    return out


BESTBLOGS_BASE = "https://www.bestblogs.dev"
BESTBLOGS_FILE = "bestblogs-weekly.json"
BESTBLOGS_LIMIT = 10


def bestblogs_intro(card: Any) -> str:
    """Use a complete opening thought only. Never flatten the whole cover or its links."""
    block = card.select_one("[data-testid='issue-description'], div.line-clamp-3, div.line-clamp-4, p")
    if not block:
        return ""
    intro = re.sub(r"\s+", " ", block.get_text(" ", strip=True))[:420]
    if not has_cjk(intro):
        return ""
    intro = re.sub(r"^(?:大家好[！!]?\s*)?欢迎(?:阅读|来到)\s*BestBlogs[^。]{0,70}。\s*", "", intro)
    # The descriptions also contain adverts, a multi-item digest and a sign-off.
    sentences = re.findall(r"[^。！？]+[。！？]", intro)
    result = ""
    for part in sentences[:3]:
        part = part.strip()
        if (len(result + part) > 92 or re.search(r"(?i)https?://|BestBlogs|读见|内测|欢迎|下周见|扫码|本周有\s*\d+\s*个", part)
                or not has_cjk(part)):
            break
        result += part
        if len(result) >= 32 and not re.match(r"^上(?:周|期)", result):
            break
        if len(result) >= 52:
            break
    return result if len(result) >= 12 else ""


def bestblogs_issues(page: str) -> list[RawItem]:
    """The public issue index contains full essays inside <a>. Only h3 is the title."""
    soup = BeautifulSoup(page, "html.parser")
    rows: dict[int, RawItem] = {}
    for card in soup.select('a[href*="/newsletter/issue"]'):
        try:
            path = urlparse(urljoin(BESTBLOGS_BASE, card.get("href", "")))
        except ValueError:
            continue
        match = re.fullmatch(r"/(?:en/|zh/)?newsletter/issue([1-9]\d{0,7})/?", path.path)
        if not match or path.scheme not in {"http", "https"} or path.hostname not in {"www.bestblogs.dev", "bestblogs.dev"}:
            continue
        number = int(match[1])
        heading = card.select_one("h3, [data-testid='issue-title'], h2")
        if not heading or number in rows:
            continue
        title = re.sub(r"\s+", " ", heading.get_text(" ", strip=True))
        title = re.sub(rf"^(?:BestBlogs(?:\s*\.dev)?\s*)?(?:第\s*{number}\s*期|Issue\s*#?{number})\s*[:：·-]?\s*", "", title, flags=re.I)
        if not title or len(title) > 96 or re.search(r"欢迎阅读|https?://|Welcome to BestBlogs", title, re.I):
            continue
        date_label = ""
        # The current issue's date appears in the footer, not on its cover.
        time_tag = card.select_one("time[datetime]")
        stamp = time_tag.get("datetime", "")[:10] if time_tag else ""
        candidates = [stamp[5:]] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp) else []
        for value in (*candidates, *card.stripped_strings):
            if re.fullmatch(r"\d{2}-\d{2}", value):
                try:
                    date.fromisoformat("2000-" + value)
                    date_label = value
                    break
                except ValueError:
                    continue
        lang = "en" if path.path.startswith("/en/") else "zh"
        rows[number] = RawItem(
            site_id="bestblogs", site_name="BestBlogs", source="BestBlogs 精选周刊",
            title=title, url=f"{BESTBLOGS_BASE}/{lang}/newsletter/issue{number}",
            # MM-DD is a label, not a timestamp. Never replace it with scrape time.
            published_at=None,
            meta={"issue": number, "date_label": date_label, "summary": bestblogs_intro(card), "lang": lang},
        )
    return [rows[i] for i in sorted(rows, reverse=True)[:BESTBLOGS_LIMIT]]


def fetch_bestblogs(session: requests.Session, now: datetime) -> list[RawItem]:
    # Both public indexes have dedicated issue headings. The legacy list API can return 403.
    for language in ("zh", "en"):
        try:
            response = session.get(f"{BESTBLOGS_BASE}/{language}/newsletter",
                                   headers={"Accept-Language": "zh-CN,zh;q=0.9" if language == "zh" else "en"},
                                   timeout=15)
            response.raise_for_status()
            response.encoding = "utf-8"
            issues = bestblogs_issues(response.text)
            if issues:
                return issues
        except requests.RequestException:
            continue
    raise ValueError("BestBlogs 周刊目录未能读取有效期号和标题，保留上次成功的周刊。")


def write_bestblogs_weekly(path: Path, weekly: list[RawItem], now: datetime) -> None:
    """Keep ten issues across daily windows. Preserve reviewed notes on the same edition."""
    try:
        previous = json.loads(path.read_text("utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        previous = {}
    if not isinstance(previous, dict) or not isinstance(previous.get("items"), list):
        previous = {}
    rows = {row["issue"]: row for row in previous.get("items", [])
            if isinstance(row, dict) and isinstance(row.get("issue"), int)}
    if not weekly and not rows:
        return
    status = "ok" if weekly else "retained"
    if weekly and rows and max(it.meta["issue"] for it in weekly) < max(rows):
        status = "retained"
    if status == "ok":
        for it in weekly:
            n = it.meta["issue"]
            old = rows.get(n, {})
            if it.meta.get("lang") == "en" and old.get("lang") == "zh":
                continue
            item = dict(it.meta, title=it.title, url=it.url)
            if old.get("title") == it.title:
                for field in ("guide", "title_en", "date_label", "summary"):
                    if old.get(field) and not item.get(field):
                        item[field] = old[field]
            if item.get("guide"):
                item.pop("summary", None)
            rows[n] = item
    payload = {
        "checked_at": iso(now),
        "last_success": iso(now) if status == "ok" else previous.get("last_success"),
        "status": status,
        "items": [rows[n] for n in sorted(rows, reverse=True)[:BESTBLOGS_LIMIT]],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch_tophub(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "tophub"
    site_name = "TopHub"

    r = session.get("https://tophub.today/", timeout=30)
    r.raise_for_status()
    html = r.content.decode("utf-8", errors="replace")
    if "�" in html:
        for enc in ("gb18030", "utf-8"):
            try:
                candidate = r.content.decode(enc, errors="replace")
                if candidate.count("�") < html.count("�"):
                    html = candidate
            except Exception:
                continue
    soup = BeautifulSoup(html, "html.parser")

    out: list[RawItem] = []
    for block in soup.select(".cc-cd"):
        source_name_tag = block.select_one(".cc-cd-lb span")
        board_tag = block.select_one(".cc-cd-sb-st")
        source_name = source_name_tag.get_text(" ", strip=True) if source_name_tag else "TopHub"
        board_name = board_tag.get_text(" ", strip=True) if board_tag else ""
        source_name = maybe_fix_mojibake(source_name)
        board_name = maybe_fix_mojibake(board_name)
        source = f"{source_name} · {board_name}" if board_name else source_name

        for a in block.select(".cc-cd-cb-l a"):
            href = a.get("href", "").strip()
            row = a.select_one(".cc-cd-cb-ll")
            title_tag = row.select_one(".t") if row else None
            metric_tag = row.select_one(".e") if row else None

            title = (
                title_tag.get_text(" ", strip=True)
                if title_tag
                else a.get_text(" ", strip=True)
            )
            title = maybe_fix_mojibake(title)
            if not title or not href:
                continue

            full_url = href if href.startswith("http") else urljoin("https://tophub.today", href)
            row_text = row.get_text(" ", strip=True) if row else title
            published = parse_relative_time_zh(row_text, now)

            out.append(
                RawItem(
                    site_id=site_id,
                    site_name=site_name,
                    source=source,
                    title=title,
                    url=full_url,
                    published_at=published,
                    meta={"metric": metric_tag.get_text(" ", strip=True) if metric_tag else ""},
                )
            )

    return out


def fetch_zeli(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "zeli"
    site_name = "Zeli"
    out: list[RawItem] = []

    url = "https://zeli.app/api/hacker-news?type=hot24h"
    r = session.get(url, timeout=30)
    r.raise_for_status()
    body = r.json()
    posts = body.get("posts", [])
    for p in posts:
        title = str(p.get("title", "")).strip()
        link = str(p.get("url", "")).strip()
        if not title or not link:
            continue
        published = parse_unix_timestamp(p.get("time")) or now
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source="Hacker News · 24h最热",
                title=title,
                url=link,
                published_at=published,
                meta={"hn_id": p.get("id")},
            )
        )

    return out


def hn_algolia_keyword_score(title: str) -> float:
    blob = title.lower()
    hits = 0
    for keyword in HN_ALGOLIA_KEYWORDS:
        if re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", blob):
            hits += 1
    return min(1.0, hits / 3)


def parse_hn_algolia_hits(payloads: list[tuple[str, dict[str, Any]]], now: datetime) -> list[RawItem]:
    seen_ids: set[str] = set()
    out: list[RawItem] = []

    for query, payload in payloads:
        hits = payload.get("hits")
        if not isinstance(hits, list):
            continue

        for hit in hits:
            if not isinstance(hit, dict):
                continue
            object_id = str(hit.get("objectID") or "").strip()
            if not object_id or object_id in seen_ids:
                continue
            seen_ids.add(object_id)

            title = maybe_fix_mojibake(str(first_non_empty(hit.get("title"), hit.get("story_title"))))
            if not title or hn_algolia_keyword_score(title) < HN_ALGOLIA_MIN_KEYWORD_SCORE:
                continue

            try:
                comments = int(hit.get("num_comments") or 0)
            except Exception:
                comments = 0
            try:
                points = int(hit.get("points") or 0)
            except Exception:
                points = 0
            if comments < HN_ALGOLIA_MIN_COMMENTS and points < HN_ALGOLIA_MIN_POINTS:
                continue

            item_url = str(hit.get("url") or "").strip()
            hn_url = f"https://news.ycombinator.com/item?id={object_id}"
            published = parse_date_any(hit.get("created_at"), now) or parse_unix_timestamp(hit.get("created_at_i")) or now

            out.append(
                RawItem(
                    site_id="hackernews",
                    site_name="Hacker News",
                    source="HN Algolia · AI 24h",
                    title=title,
                    url=item_url or hn_url,
                    published_at=published,
                    meta={
                        "hn_id": object_id,
                        "hn_url": hn_url,
                        "hn_query": query,
                        "hn_comments": comments,
                        "hn_points": points,
                    },
                )
            )

    out.sort(
        key=lambda item: (
            int(item.meta.get("hn_comments") or 0),
            int(item.meta.get("hn_points") or 0),
            item.published_at or datetime.min.replace(tzinfo=UTC),
        ),
        reverse=True,
    )
    return out


def fetch_hacker_news_algolia(session: requests.Session, now: datetime) -> list[RawItem]:
    start_ts = int((now - timedelta(hours=24)).timestamp())
    payloads: list[tuple[str, dict[str, Any]]] = []
    errors: list[str] = []

    for query in HN_ALGOLIA_QUERIES:
        try:
            response = session.get(
                HN_ALGOLIA_URL,
                params={
                    "query": query,
                    "tags": "story",
                    "numericFilters": f"created_at_i>{start_ts}",
                    "hitsPerPage": HN_ALGOLIA_HITS_PER_QUERY,
                },
                headers={"Accept": "application/json"},
                timeout=16,
            )
            response.raise_for_status()
            payloads.append((query, response.json()))
        except Exception as exc:
            errors.append(f"{query}: {exc}")
        time.sleep(HN_ALGOLIA_QUERY_PAUSE_SECONDS)

    if not payloads and errors:
        raise ValueError(f"HN Algolia queries failed: {'; '.join(errors[:3])}")

    return parse_hn_algolia_hits(payloads, now)


def slow_professor_wechat_feed_url() -> str:
    for name in SLOW_PROFESSOR_WECHAT_ENV_NAMES:
        value = str(os.environ.get(name) or "").strip()
        if value:
            return value
    return ""


def is_http_url(raw_url: str) -> bool:
    try:
        parsed = urlparse(raw_url)
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_slow_professor_feed_descriptor(feed: dict[str, Any]) -> bool:
    title = str(feed.get("title") or feed.get("feed_title") or "").strip()
    feed_url = str(feed.get("xml_url") or feed.get("feed_url") or feed.get("effective_feed_url") or "").strip()
    html_url = str(feed.get("html_url") or "").strip()
    hay = f"{title} {feed_url} {html_url}"
    return "慢教授的科研江湖" in hay or "MP_WXS_3933506434" in hay


def parse_slow_professor_wechat_feed(
    content: bytes,
    *,
    feed_url: str,
    now: datetime,
) -> list[RawItem]:
    if feedparser is not None:
        entries = list(feedparser.parse(content).entries)
    else:
        entries = parse_feed_entries_via_xml(content)

    out: list[RawItem] = []
    for entry in entries[:8]:
        title = maybe_fix_mojibake(str(entry.get("title", "")).strip())
        link = str(entry.get("link", "")).strip()
        if not title or not link:
            continue
        published = (
            parse_date_any(entry.get("published"), now)
            or parse_date_any(entry.get("updated"), now)
            or parse_date_any(entry.get("pubDate"), now)
            or now
        )
        summary = entry_summary_text(entry)
        out.append(
            RawItem(
                site_id=SLOW_PROFESSOR_WECHAT_SITE_ID,
                site_name="微信公众号",
                source=SLOW_PROFESSOR_WECHAT_SOURCE,
                title=title,
                url=link,
                published_at=published,
                meta={
                    "summary": summary,
                    "feed_url": feed_url,
                    "source_mode": "wechat_rss",
                },
            )
        )
    return out


def fetch_slow_professor_wechat(session: requests.Session, now: datetime) -> list[RawItem]:
    if not env_flag_default("SLOW_PROFESSOR_WECHAT_ENABLED", True):
        return []

    feed_url = slow_professor_wechat_feed_url()
    if feed_url and is_http_url(feed_url):
        try:
            resp = session.get(
                feed_url,
                timeout=16,
                headers={
                    "User-Agent": BROWSER_UA,
                    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                },
            )
            resp.raise_for_status()
            items = parse_slow_professor_wechat_feed(resp.content, feed_url=feed_url, now=now)
            enrich_slow_professor_item_summaries(items, session.get)
            if items:
                return items
        except Exception:
            # Do not synthesize公众号文章 when the feed is unavailable.
            # The dedicated topic payload exposes a clear "needs feed" status.
            pass

    return []


def slow_professor_confirmed_entries(now: datetime) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for seed in SLOW_PROFESSOR_WECHAT_SEED_ARTICLES:
        title = first_non_empty(seed.get("title"), "慢教授的科研江湖确认入口")
        url = first_non_empty(seed.get("url"))
        if not url:
            continue
        published = parse_date_any(seed.get("original_published_at"), now)
        entries.append(
            sanitize_public_payload(
                {
                    "id": make_item_id(SLOW_PROFESSOR_WECHAT_SITE_ID, SLOW_PROFESSOR_WECHAT_SOURCE, title, url),
                    "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                    "site_name": "慢教授的科研江湖",
                    "source": SLOW_PROFESSOR_WECHAT_SOURCE,
                    "title": title,
                    "title_zh": title,
                    "url": normalize_url(url),
                    "published_at": iso(published),
                    "first_seen_at": iso(now),
                    "last_seen_at": iso(now),
                    "summary": seed.get("summary") or "",
                    "ai_label": "research_writing",
                    "ai_score": 0.88,
                    "source_tier": "slow_professor",
                    "source_tier_label": "慢教授公众号",
                    "source_tier_rank": 1,
                    "date_status": "confirmed_entry",
                    "date_label": "已确认入口",
                    "source_mode": "confirmed_entry",
                    "is_recent_7d": False,
                    "is_recent_3d": False,
                }
            )
        )
    return entries


def slow_professor_manual_recent_items(now: datetime) -> list[RawItem]:
    items: list[RawItem] = []
    for seed in SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES:
        title = first_non_empty(seed.get("title"), "慢教授科研江湖：近一周文章")
        url = first_non_empty(seed.get("url"))
        if not url:
            continue
        published = parse_date_any(seed.get("published_at"), now)
        items.append(
            RawItem(
                site_id=SLOW_PROFESSOR_WECHAT_SITE_ID,
                site_name="慢教授的科研江湖",
                source=SLOW_PROFESSOR_WECHAT_SOURCE,
                title=title,
                url=normalize_url(url),
                published_at=published,
                meta={
                    "summary": seed.get("summary") or "",
                    "article_theme": seed.get("article_theme") or "",
                    "article_type": seed.get("article_type") or "",
                    "title_source": seed.get("title_source") or "",
                    "source_mode": "manual_wechat_link",
                    "date_status": seed.get("date_status") or "user_confirmed_recent",
                    "date_label": seed.get("date_label") or (
                        "微信公众号原文" if seed.get("date_status") == "verified_wechat" else "用户确认的近一周文章"
                    ),
                },
            )
        )
    return items


def fetch_rabbit_professor_wechat(session: requests.Session, now: datetime) -> list[RawItem]:
    items: list[RawItem] = []
    for seed in RABBIT_PROFESSOR_WECHAT_ARTICLES:
        title = first_non_empty(seed.get("title"), "兔教授是我：近期文章")
        url = first_non_empty(seed.get("url"))
        if not url:
            continue
        published = parse_date_any(seed.get("published_at"), now)
        summary = clean_feed_summary_text(seed.get("summary"), max_chars=900)
        article_meta = fetch_wechat_article_meta(session.get, url)
        article_title = first_non_empty(article_meta.get("title"), title)
        article_summary = clean_feed_summary_text(article_meta.get("summary"), max_chars=900) or summary
        items.append(
            RawItem(
                site_id=RABBIT_PROFESSOR_WECHAT_SITE_ID,
                site_name="兔教授是我",
                source=RABBIT_PROFESSOR_WECHAT_SOURCE,
                title=article_title,
                url=normalize_url(url),
                published_at=published,
                meta={
                    "summary": article_summary,
                    "creator_metrics": {"likes": 0, "comments": 0, "collects": 0, "shares": 0},
                    "ai_label": "research_writing",
                    "ai_score": 0.9,
                    "ai_relevance_score": 0.9,
                    "ai_is_related": True,
                    "source_mode": "manual_wechat_link",
                    "date_status": "user_confirmed_recent",
                    "date_label": "用户确认的公众号文章",
                    "search_surface": "wechat_manual",
                },
            )
        )
    return items


def fetch_digital_life_khazix_wechat(session: requests.Session, now: datetime) -> list[RawItem]:
    items: list[RawItem] = []
    for seed in DIGITAL_LIFE_KHAZIX_WECHAT_ARTICLES:
        title = first_non_empty(seed.get("title"), "数字生命卡兹克：近期文章")
        url = first_non_empty(seed.get("url"))
        if not url:
            continue
        published = parse_date_any(seed.get("published_at"), now)
        summary = clean_feed_summary_text(seed.get("summary"), max_chars=900)
        article_meta = fetch_wechat_article_meta(session.get, url)
        article_title = first_non_empty(article_meta.get("title"), title)
        article_summary = clean_feed_summary_text(article_meta.get("summary"), max_chars=900) or summary
        items.append(
            RawItem(
                site_id=DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID,
                site_name="数字生命卡兹克",
                source=DIGITAL_LIFE_KHAZIX_WECHAT_SOURCE,
                title=article_title,
                url=normalize_url(url),
                published_at=published,
                meta={
                    "summary": article_summary,
                    "creator_metrics": {"likes": 0, "comments": 0, "collects": 0, "shares": 0},
                    "ai_label": "model_release",
                    "ai_score": 0.9,
                    "ai_relevance_score": 0.9,
                    "ai_is_related": True,
                    "source_mode": "manual_wechat_link",
                    "date_status": "user_confirmed_recent",
                    "date_label": "用户确认的公众号文章",
                    "search_surface": "wechat_manual",
                },
            )
        )
    return items


def fetch_ai_watts_wechat(session: requests.Session, now: datetime) -> list[RawItem]:
    items: list[RawItem] = []
    for seed in AI_WATTS_WECHAT_ARTICLES:
        title = first_non_empty(seed.get("title"), "AI沃茨：近期文章")
        url = first_non_empty(seed.get("url"))
        if not url:
            continue
        published = parse_date_any(seed.get("published_at"), now)
        summary = clean_feed_summary_text(seed.get("summary"), max_chars=900)
        article_meta = fetch_wechat_article_meta(session.get, url)
        article_title = first_non_empty(article_meta.get("title"), title)
        article_summary = clean_feed_summary_text(article_meta.get("summary"), max_chars=900) or summary
        items.append(
            RawItem(
                site_id=AI_WATTS_WECHAT_SITE_ID,
                site_name="AI沃茨",
                source=AI_WATTS_WECHAT_SOURCE,
                title=article_title,
                url=normalize_url(url),
                published_at=published,
                meta={
                    "summary": article_summary,
                    "creator_metrics": {"likes": 0, "comments": 0, "collects": 0, "shares": 0},
                    "ai_label": "agent_workflow",
                    "ai_score": 0.9,
                    "ai_relevance_score": 0.9,
                    "ai_is_related": True,
                    "source_mode": "manual_wechat_link",
                    "date_status": "user_confirmed_recent",
                    "date_label": "用户确认的公众号文章",
                    "search_surface": "wechat_manual",
                },
            )
        )
    return items


def slow_professor_record_from_raw(raw: RawItem, now: datetime) -> dict[str, Any]:
    meta = raw.meta if isinstance(raw.meta, dict) else {}
    published = raw.published_at
    summary = clean_feed_summary_text(meta.get("summary"), max_chars=900)
    article_theme = clean_feed_summary_text(meta.get("article_theme"), max_chars=240)
    date_known = published is not None
    recent_start = now - timedelta(hours=SLOW_PROFESSOR_WECHAT_WINDOW_HOURS)
    legacy_three_day_start = now - timedelta(hours=72)
    record = {
        "id": make_item_id(raw.site_id, raw.source, raw.title, raw.url),
        "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
        "site_name": "慢教授的科研江湖",
        "source": SLOW_PROFESSOR_WECHAT_SOURCE,
        "title": maybe_fix_mojibake(raw.title.strip()),
        "title_zh": maybe_fix_mojibake(raw.title.strip()),
        "url": normalize_url(raw.url),
        "published_at": iso(published),
        "first_seen_at": iso(now),
        "last_seen_at": iso(now),
        "summary": summary or "暂无摘要。建议打开微信原文查看文章导语和正文。",
        "article_theme": article_theme,
        "ai_label": "research_writing",
        "ai_score": 0.9,
        "source_tier": "slow_professor",
        "source_tier_label": "慢教授公众号",
        "source_tier_rank": 1,
        "date_status": str(meta.get("date_status") or ("known" if date_known else "unknown")),
        "date_label": str(meta.get("date_label") or ("近一周文章" if date_known else "日期待核")),
        "source_mode": meta.get("source_mode") or "wechat_rss",
        "is_recent_7d": bool(published and recent_start <= published <= now),
        "is_recent_3d": bool(published and legacy_three_day_start <= published <= now),
    }
    for key in ("article_type", "title_source"):
        if meta.get(key):
            record[key] = meta[key]
    return sanitize_public_payload(record)


def refresh_slow_professor_recency(record: dict[str, Any], now: datetime) -> dict[str, Any]:
    refreshed = dict(record)
    published = parse_iso(refreshed.get("published_at"))
    recent_start = now - timedelta(hours=SLOW_PROFESSOR_WECHAT_WINDOW_HOURS)
    legacy_three_day_start = now - timedelta(hours=72)
    refreshed["is_recent_7d"] = bool(published and recent_start <= published <= now)
    refreshed["is_recent_3d"] = bool(published and legacy_three_day_start <= published <= now)
    refreshed["is_historical"] = not refreshed["is_recent_7d"]
    return sanitize_public_payload(refreshed)


def load_json_payload(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def dedupe_slow_professor_records_by_url(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out_without_url: list[dict[str, Any]] = []
    by_url: dict[str, dict[str, Any]] = {}

    def quality(record: dict[str, Any]) -> tuple[int, int, float]:
        title = str(record.get("title") or "")
        has_theme = 1 if str(record.get("article_theme") or "").strip() else 0
        has_real_title = 0 if any(marker in title for marker in ("标题待核验", "标题待核实")) else 1
        seen = parse_iso(record.get("first_seen_at") or record.get("last_seen_at") or "") or datetime.min.replace(tzinfo=UTC)
        return has_theme, has_real_title, seen.timestamp()

    for record in records:
        url = normalize_url(str(record.get("url") or ""))
        if not url:
            out_without_url.append(record)
            continue
        existing = by_url.get(url)
        if existing is None or quality(record) > quality(existing):
            by_url[url] = record
    return [*out_without_url, *by_url.values()]


def append_approved_articles(records: list[dict[str, Any]], path: Path, now: datetime) -> None:
    """Accept only validated additions and keep the original edition of existing links."""
    if __package__:
        from .approved_inbox import read_approved
    else:
        from approved_inbox import read_approved

    known = {normalize_url(row["url"]) for row in records if row.get("url")}
    for item in read_approved(path, now):
        url = item["url"]
        if url in known:
            continue
        meta = {
            "summary": item["summary"],
            "article_theme": item["topic"],
            "article_type": item["kind"],
            "date_status": "user_confirmed_article",
            "date_label": "作者核对",
            "source_mode": "manual_wechat_link",
        }
        if item["kind"] == "短文":
            meta["title_source"] = "opening_sentence"
        raw = RawItem(
            site_id=SLOW_PROFESSOR_WECHAT_SITE_ID,
            site_name="慢教授的科研江湖",
            source=SLOW_PROFESSOR_WECHAT_SOURCE,
            title=item["title"],
            url=url,
            published_at=parse_iso(item["published_at"]),
            meta=meta,
        )
        record = slow_professor_record_from_raw(raw, now)
        # This is reviewed plain text, not an HTML feed. Preserve punctuation and literal entities.
        record.update(title=item["title"], title_zh=item["title"], summary=item["summary"], article_theme=item["topic"])
        records.append(sanitize_public_payload(record))
        known.add(url)


def build_slow_professor_payload(
    items: list[RawItem],
    statuses: list[dict[str, Any]],
    *,
    generated_at: str,
    now: datetime,
    existing_payload: dict[str, Any] | None = None,
    approved_path: Path | None = None,
) -> dict[str, Any]:
    # In the public workflow, the checked-in archive and the owner's approvals are
    # authoritative. A potentially rediscovered RSS entry cannot bypass review.
    if approved_path is not None:
        items = []
    recent_start = now - timedelta(hours=SLOW_PROFESSOR_WECHAT_WINDOW_HOURS)
    recent_feed_records = [
        slow_professor_record_from_raw(item, now)
        for item in items
        if item.published_at and recent_start <= item.published_at <= now
    ]
    manual_records = [
        slow_professor_record_from_raw(item, now)
        for item in slow_professor_manual_recent_items(now)
    ]
    records = [*recent_feed_records, *manual_records]
    records = dedupe_items_by_title_url(records, random_pick=False)
    records = dedupe_slow_professor_records_by_url(records)

    sources = [
        {
            "site_id": status.get("site_id"),
            "site_name": status.get("site_name"),
            "ok": status.get("ok"),
            "item_count": status.get("item_count"),
            "candidate": status.get("candidate"),
            "url": "configured" if (
                slow_professor_wechat_feed_url()
                or status.get("feed_url")
                or status.get("effective_feed_url")
            ) else "",
            "error": status.get("error"),
        }
        for status in statuses
        if status.get("site_id") == SLOW_PROFESSOR_WECHAT_SITE_ID
    ]
    if not sources:
        sources = [
            {
                "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "微信公众号：慢教授的科研江湖",
                "ok": True,
                "item_count": len(records),
                "candidate": not bool(records),
                "url": "configured" if slow_professor_wechat_feed_url() else "",
                "error": None,
            }
        ]

    existing = existing_payload if isinstance(existing_payload, dict) else {}
    if isinstance(existing.get("items"), list):
        cached_items = [
            refresh_slow_professor_recency(item, now)
            for item in existing.get("items", [])
            if isinstance(item, dict)
            and item.get("site_id") == SLOW_PROFESSOR_WECHAT_SITE_ID
        ]
        if cached_items:
            records = dedupe_items_by_title_url([*records, *cached_items], random_pick=False)
            records = dedupe_slow_professor_records_by_url(records)
            first_seen = {item.get("url"): item.get("first_seen_at") for item in cached_items if item.get("url")}
            for record in records:
                previous = first_seen.get(record.get("url"))
                if previous and (parse_iso(previous) or now) < (parse_iso(record.get("first_seen_at")) or now):
                    record["first_seen_at"] = previous

    if approved_path is not None:
        append_approved_articles(records, approved_path, now)

    records = [refresh_slow_professor_recency(record, now) for record in records]
    def archive_order(item: dict[str, Any]) -> datetime:
        # A dated addition can be listed without claiming a WeChat publication date.
        published = parse_iso(item.get("published_at"))
        if not published and item.get("date_status") == "collected_only":
            return parse_iso(item.get("first_seen_at")) or datetime.min.replace(tzinfo=UTC)
        return published or datetime.min.replace(tzinfo=UTC)

    records.sort(key=archive_order, reverse=True)
    recent_7d_count = sum(1 for record in records if record.get("is_recent_7d"))
    historical_count = len(records) - recent_7d_count

    confirmed_entries = slow_professor_confirmed_entries(now)
    feed_url = slow_professor_wechat_feed_url()
    record_modes = {
        str(record.get("source_mode") or "").strip()
        for record in records
        if str(record.get("source_mode") or "").strip()
    }
    source_mode = (
        "+".join(sorted(record_modes))
        if records
        else ("feed_configured_no_recent_items" if feed_url else "needs_public_feed_url")
    )
    return {
        "generated_at": generated_at,
        "window_hours": SLOW_PROFESSOR_WECHAT_WINDOW_HOURS,
        "topic": "慢教授的科研江湖文章",
        "total_items": len(records),
        "recent_7d_count": recent_7d_count,
        "historical_count": historical_count,
        "retention_mode": "cumulative_history",
        "items": records,
        "confirmed_entry_count": len(confirmed_entries),
        "confirmed_entries": confirmed_entries,
        "sources": sources,
        "source_mode": source_mode,
        "notes": [
            "本专题累计保留已经收录的慢教授科研江湖文章；近一周状态单独标记，历史文章不会因时间窗口自动删除。",
            "已核对的公众号原文按微信发布时间排序。没有独立标题的短文以原文首句为题，付费文章仅介绍公开信息。",
            "未配置公网 RSS/WeWe 地址时，不用第三方转载页冒充公众号文章。",
            "已确认入口只代表用户明确给过的微信原文，不代表最近一周新发。",
        ],
    }


def parse_anthropic_news_items(page_html: str, now: datetime) -> list[RawItem]:
    site_id = "official_ai"
    site_name = "Official AI Updates"
    soup = BeautifulSoup(page_html, "html.parser")
    out: list[RawItem] = []
    seen: set[str] = set()

    for a in soup.select('a[href^="/news/"]'):
        href = str(a.get("href") or "").strip()
        if not href or href == "/news/" or href == "/news":
            continue

        title_tag = a.select_one("h1, h2, h3, h4")
        title = title_tag.get_text(" ", strip=True) if title_tag else ""
        title = maybe_fix_mojibake(title)
        if not title or title.lower() == "news":
            continue

        url = urljoin("https://www.anthropic.com", href)
        if url in seen:
            continue
        seen.add(url)

        time_tag = a.select_one("time")
        published = None
        if time_tag:
            published = parse_date_any(time_tag.get("datetime") or time_tag.get_text(" ", strip=True), now)
        if not published:
            continue
        if now and published < now - timedelta(days=OFFICIAL_AI_MAX_AGE_DAYS):
            continue

        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source="Anthropic News",
                title=title,
                url=url,
                published_at=published,
                meta={"provider": "Anthropic"},
            )
        )

    return out


def parse_openai_codex_changelog_items(page_html: str, now: datetime) -> list[RawItem]:
    site_id = "official_ai"
    site_name = "Official AI Updates"
    soup = BeautifulSoup(page_html, "html.parser")
    out: list[RawItem] = []
    seen: set[str] = set()

    for node in soup.select("#codex-changelog-content li[id], li[id]"):
        item_id = str(node.get("id") or "").strip()
        if not item_id or item_id in seen:
            continue

        time_tag = node.select_one("time")
        title_tag = node.select_one("h3")
        if not time_tag or not title_tag:
            continue

        title = maybe_fix_mojibake(title_tag.get_text(" ", strip=True))
        published = parse_date_any(time_tag.get("datetime") or time_tag.get_text(" ", strip=True), now)
        if not title or not published:
            continue
        if now and published < now - timedelta(days=OFFICIAL_AI_MAX_AGE_DAYS):
            continue

        seen.add(item_id)
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source="OpenAI Codex Changelog",
                title=title,
                url=f"https://developers.openai.com/codex/changelog#{item_id}",
                published_at=published,
                meta={"provider": "OpenAI"},
            )
        )

    return out


def fetch_feed_as_official_items(
    session: requests.Session,
    feed: dict[str, str],
    now: datetime,
) -> list[RawItem]:
    site_id = "official_ai"
    site_name = "Official AI Updates"
    feed_url = feed["xml_url"]
    feed_title = feed["title"]

    resp = session.get(
        feed_url,
        timeout=20,
        headers={
            "User-Agent": BROWSER_UA,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
        },
    )
    resp.raise_for_status()

    entries: list[dict[str, Any]]
    if feedparser is not None:
        parsed = feedparser.parse(resp.content)
        entries = list(parsed.entries)
    else:
        entries = parse_feed_entries_via_xml(resp.content)

    out: list[RawItem] = []
    include_keywords = [
        keyword.strip().lower()
        for keyword in str(feed.get("include_keywords") or "").split(",")
        if keyword.strip()
    ]
    for entry in entries:
        title = str(entry.get("title", "")).strip()
        link = str(entry.get("link", "")).strip()
        if not title or not link:
            continue
        if include_keywords:
            haystack = f"{title} {link}".lower()
            if not any(keyword in haystack for keyword in include_keywords):
                continue
        published = (
            parse_date_any(entry.get("published"), now)
            or parse_date_any(entry.get("updated"), now)
            or parse_date_any(entry.get("pubDate"), now)
        )
        if not published:
            continue
        if published < now - timedelta(days=OFFICIAL_AI_MAX_AGE_DAYS):
            continue

        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=feed_title,
                title=maybe_fix_mojibake(title),
                url=link,
                published_at=published,
                meta={
                    "feed_url": feed_url,
                    "feed_home": feed.get("html_url") or "",
                },
            )
        )

    return out


def feed_entry_title_link_published(entry: dict[str, Any], now: datetime) -> tuple[str, str, datetime | None]:
    title = maybe_fix_mojibake(str(entry.get("title", "")).strip())
    link = str(entry.get("link", "")).strip()
    published = (
        parse_date_any(entry.get("published"), now)
        or parse_date_any(entry.get("updated"), now)
        or parse_date_any(entry.get("pubDate"), now)
    )
    return title, link, published


def feed_keywords(feed: dict[str, Any]) -> list[str]:
    return [
        keyword.strip().lower()
        for keyword in str(feed.get("include_keywords") or "").split(",")
        if keyword.strip()
    ]


def curated_feed_entry_allowed(feed: dict[str, Any], title: str, link: str) -> bool:
    include_keywords = feed_keywords(feed)
    if not include_keywords:
        return True
    haystack = title.lower()
    if not feed.get("strict_title_filter"):
        haystack = f"{haystack} {link.lower()} {feed.get('title', '').lower()}"
    return any(keyword in haystack for keyword in include_keywords)


def parse_curated_ai_media_feed_items(
    feed_content: bytes,
    feed: dict[str, Any],
    now: datetime,
) -> list[RawItem]:
    site_id = "curated_media"
    site_name = "Curated Media"
    feed_url = str(feed["xml_url"])
    feed_title = str(feed["title"])

    if feedparser is not None:
        parsed = feedparser.parse(feed_content)
        entries = list(parsed.entries)
    else:
        entries = parse_feed_entries_via_xml(feed_content)

    out: list[RawItem] = []
    seen_urls: set[str] = set()
    max_entries = max(1, int(feed.get("max_entries") or 8))
    for entry in entries:
        title, link, published = feed_entry_title_link_published(entry, now)
        if not title or not link or not published:
            continue
        if published < now - timedelta(days=CURATED_AI_MEDIA_MAX_AGE_DAYS):
            continue
        if not curated_feed_entry_allowed(feed, title, link):
            continue
        normalized_url = normalize_url(link)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=feed_title,
                title=title,
                url=link,
                published_at=published,
                meta={
                    "feed_url": feed_url,
                    "feed_home": feed.get("html_url") or "",
                    "research_only": bool(feed.get("research_only")),
                    "strict_title_filter": bool(feed.get("strict_title_filter")),
                },
            )
        )
        if len(out) >= max_entries:
            break

    return out


def fetch_curated_ai_media(session: requests.Session, now: datetime) -> list[RawItem]:
    out: list[RawItem] = []
    failures: list[str] = []

    for feed in CURATED_AI_MEDIA_FEEDS:
        try:
            resp = session.get(
                str(feed["xml_url"]),
                timeout=20,
                headers={
                    "User-Agent": BROWSER_UA,
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
                },
            )
            resp.raise_for_status()
            out.extend(parse_curated_ai_media_feed_items(resp.content, feed, now))
        except Exception:
            failures.append(str(feed.get("title") or feed.get("xml_url") or "unknown"))

    if not out and failures:
        raise ValueError(f"No curated media items parsed; failed feeds: {', '.join(failures[:4])}")
    return out


def fetch_official_ai_updates(session: requests.Session, now: datetime) -> list[RawItem]:
    out: list[RawItem] = []

    for feed in OFFICIAL_AI_FEEDS:
        try:
            out.extend(fetch_feed_as_official_items(session, feed, now))
        except Exception:
            continue

    try:
        r = session.get("https://www.anthropic.com/news", timeout=20)
        r.raise_for_status()
        out.extend(parse_anthropic_news_items(r.text, now))
    except Exception:
        pass

    try:
        r = session.get("https://developers.openai.com/codex/changelog", timeout=20)
        r.raise_for_status()
        out.extend(parse_openai_codex_changelog_items(r.text, now))
    except Exception:
        pass

    if not out:
        raise ValueError("No official AI update sources returned items")

    return out


def parse_ai_breakfast_items(markdown_text: str, now: datetime) -> list[RawItem]:
    site_id = "aibreakfast"
    site_name = "AI Breakfast"
    out: list[RawItem] = []
    seen: set[str] = set()
    pattern = re.compile(
        r"([A-Z][a-z]{2}\s+\d{1,2},\s+\d{4})\s+•\s+\d+\s+min read\s+###\s+\*\*(.*?)\*\*.*?"
        r"\]\((https?://aibreakfast\.beehiiv\.com/p/[^)]+)\)",
        re.S,
    )

    for date_text, title_text, url in pattern.findall(markdown_text or ""):
        url = url.strip()
        if not url or url in seen:
            continue
        published = parse_date_any(date_text, now)
        if not published:
            continue
        if now and published < now - timedelta(days=OFFICIAL_AI_MAX_AGE_DAYS):
            continue

        seen.add(url)
        title = re.sub(r"\s+", " ", title_text).strip()
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source="AI Breakfast",
                title=maybe_fix_mojibake(title),
                url=url,
                published_at=published,
                meta={"feed_home": "https://aibreakfast.beehiiv.com/"},
            )
        )

    return out


def parse_ai_breakfast_html(html: str, now: datetime) -> list[RawItem]:
    out: list[RawItem] = []
    seen: set[str] = set()
    for link in BeautifulSoup(html, "html.parser").select("a[href]"):
        url = urljoin("https://aibreakfast.beehiiv.com/", link.get("href", ""))
        if urlparse(url).hostname != "aibreakfast.beehiiv.com" or not urlparse(url).path.startswith("/p/"):
            continue
        title = str(link.get("aria-label") or "").strip()
        heading = link.find(["h2", "h3", "h4"])
        if not title and heading:
            title = heading.get_text(" ", strip=True)
        date_match = re.search(r"[A-Z][a-z]{2}\s+\d{1,2},\s+\d{4}", link.get_text(" ", strip=True))
        if not title or not date_match or url in seen:
            continue
        published = parse_date_any(date_match.group(), now)
        if not published or (now and published < now - timedelta(days=OFFICIAL_AI_MAX_AGE_DAYS)):
            continue
        seen.add(url)
        out.append(RawItem(
            site_id="aibreakfast", site_name="AI Breakfast", source="AI Breakfast",
            title=maybe_fix_mojibake(title), url=url, published_at=published,
            meta={"feed_home": "https://aibreakfast.beehiiv.com/"},
        ))
    return out


def fetch_ai_breakfast(session: requests.Session, now: datetime) -> list[RawItem]:
    try:
        direct = session.get("https://aibreakfast.beehiiv.com/", timeout=25, headers={"User-Agent": BROWSER_UA})
        direct.raise_for_status()
        items = parse_ai_breakfast_html(direct.text, now)
        if items:
            return items
    except requests.RequestException:
        pass  # Some runners cannot reach Beehiiv; retain the reader fallback.
    resp = session.get(
        AIBREAKFAST_JINA_URL,
        timeout=25,
        headers={
            "User-Agent": BROWSER_UA,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/plain, */*",
        },
    )
    resp.raise_for_status()
    out = parse_ai_breakfast_items(resp.text, now)
    if not out:
        raise ValueError("No AI Breakfast items parsed")
    return out


def parse_follow_builders_items(feeds: dict[str, dict[str, Any]], now: datetime) -> list[RawItem]:
    site_id = "followbuilders"
    site_name = "Follow Builders"
    out: list[RawItem] = []

    for builder in feeds.get("x", {}).get("x", []) or []:
        name = str(builder.get("name") or builder.get("handle") or "").strip()
        handle = str(builder.get("handle") or "").strip()
        source = f"Follow Builders · X · {name or handle}".strip(" ·")
        for tweet in builder.get("tweets", []) or []:
            text = str(tweet.get("text") or "").strip()
            url = str(tweet.get("url") or "").strip()
            published = parse_date_any(tweet.get("createdAt"), now)
            if not text or not url or not published:
                continue
            title = re.sub(r"\s+", " ", text)
            if len(title) > 220:
                title = title[:217].rstrip() + "..."
            out.append(
                RawItem(
                    site_id=site_id,
                    site_name=site_name,
                    source=source,
                    title=maybe_fix_mojibake(title),
                    url=url,
                    published_at=published,
                    meta={"handle": handle, "feed": "feed-x.json"},
                )
            )

    for article in feeds.get("blogs", {}).get("blogs", []) or []:
        title = str(article.get("title") or "").strip()
        url = str(article.get("url") or "").strip()
        published = parse_date_any(article.get("publishedAt"), now) or parse_date_any(
            feeds.get("blogs", {}).get("generatedAt"), now
        )
        if not title or not url or not published:
            continue
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=f"Follow Builders · Blog · {article.get('name') or 'Blog'}",
                title=maybe_fix_mojibake(title),
                url=url,
                published_at=published,
                meta={"feed": "feed-blogs.json"},
            )
        )

    for episode in feeds.get("podcasts", {}).get("podcasts", []) or []:
        title = str(episode.get("title") or "").strip()
        url = str(episode.get("url") or "").strip()
        published = parse_date_any(episode.get("publishedAt"), now) or parse_date_any(
            feeds.get("podcasts", {}).get("generatedAt"), now
        )
        if not title or not url or not published:
            continue
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=f"Follow Builders · Podcast · {episode.get('name') or 'Podcast'}",
                title=maybe_fix_mojibake(title),
                url=url,
                published_at=published,
                meta={"feed": "feed-podcasts.json"},
            )
        )

    return out


def fetch_follow_builders(session: requests.Session, now: datetime) -> list[RawItem]:
    feeds: dict[str, dict[str, Any]] = {}
    for key, filename in (
        ("x", "feed-x.json"),
        ("blogs", "feed-blogs.json"),
        ("podcasts", "feed-podcasts.json"),
    ):
        resp = session.get(
            f"{FOLLOW_BUILDERS_FEED_BASE}/{filename}",
            timeout=20,
            headers={
                "User-Agent": BROWSER_UA,
                "Accept": "application/json, */*",
            },
        )
        resp.raise_for_status()
        feeds[key] = resp.json()

    out = parse_follow_builders_items(feeds, now)
    if not out:
        raise ValueError("No Follow Builders items parsed")
    return out


def is_hubtoday_placeholder_title(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return True
    if "详情见官方介绍" in t:
        return True
    return t in {"原文链接", "查看详情", "点击查看", "详情"}


def is_hubtoday_generic_anchor_title(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return True
    if is_hubtoday_placeholder_title(t):
        return True
    return bool(re.search(r"\(AI资讯\)\s*$", t))


def normalize_aihubtoday_records(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_url: dict[str, list[dict[str, Any]]] = {}
    keep: list[dict[str, Any]] = []

    for item in items:
        if str(item.get("site_id") or "") != "aihubtoday":
            keep.append(item)
            continue
        url = normalize_url(str(item.get("url") or ""))
        if not url:
            continue
        by_url.setdefault(url, []).append(item)

    for group in by_url.values():
        if not group:
            continue
        preferred = [g for g in group if not is_hubtoday_generic_anchor_title(str(g.get("title") or ""))]
        source = preferred if preferred else group
        best = max(
            source,
            key=lambda x: (
                event_time(x) or datetime.min.replace(tzinfo=UTC),
                str(x.get("id") or ""),
            ),
        )
        keep.append(best)

    keep.sort(key=lambda x: event_time(x) or datetime.min.replace(tzinfo=UTC), reverse=True)
    return keep


AIHUBTODAY_RSS_URL = "https://hex2077.dev/rss-zh-CN.xml"


def fetch_ai_hubtoday(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "aihubtoday"
    site_name = "AI HubToday"
    # ai.hubtoday.app migrated to hex2077.dev (a Next.js SPA), so the old HTML
    # selectors no longer match and produced 0 usable items. Read the site's
    # structured RSS feed instead: every entry has a real title, link and date,
    # which is far more robust than scraping a client-rendered page.
    r = session.get(AIHUBTODAY_RSS_URL, timeout=30)
    r.raise_for_status()
    if feedparser is not None:
        entries = list(feedparser.parse(r.content).entries)
    else:
        entries = parse_feed_entries_via_xml(r.content)

    out: list[RawItem] = []
    seen_urls: set[str] = set()
    for entry in entries:
        title, link, published = feed_entry_title_link_published(entry, now)
        if len(title) < 5 or not link.startswith("http"):
            continue
        if is_hubtoday_placeholder_title(title):
            continue
        key_url = normalize_url(link)
        if key_url in seen_urls:
            continue
        seen_urls.add(key_url)
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source="Daily Digest",
                title=title,
                url=link,
                published_at=published,
                meta={"feed_url": AIHUBTODAY_RSS_URL},
            )
        )
    return out

def fetch_aibase(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "aibase"
    site_name = "AIbase"

    r = session.get("https://www.aibase.com/zh/news", timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    out: list[RawItem] = []
    for a in soup.select("a[href^='/news/']"):
        h3 = a.select_one("h3")
        if not h3:
            continue
        title = h3.get_text(" ", strip=True)
        href = a.get("href", "").strip()
        if not title or not href:
            continue

        time_text = ""
        time_tag = a.select_one("div.text-sm.text-gray-400 span")
        if time_tag:
            time_text = time_tag.get_text(" ", strip=True)

        published = parse_date_any(time_text, now)
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=site_name,
                title=title,
                url=urljoin("https://www.aibase.com", href),
                published_at=published,
                meta={"time_hint": time_text},
            )
        )

    return out


def parse_aihot_feed_items(feed_content: bytes, now: datetime, feed_url: str = AIHOT_FEED_URL) -> list[RawItem]:
    site_id = "aihot"
    site_name = "AI HOT"
    source_name = site_name
    if feedparser is not None:
        parsed = feedparser.parse(feed_content)
        entries = list(parsed.entries)
        source_name = first_non_empty(getattr(parsed, "feed", {}).get("title"), site_name)
    else:
        entries = parse_feed_entries_via_xml(feed_content)

    out: list[RawItem] = []
    seen_urls: set[str] = set()
    for entry in entries:
        title = maybe_fix_mojibake(str(entry.get("title") or "").strip())
        link = str(entry.get("link") or "").strip()
        if not title or not link:
            continue
        normalized_url = normalize_url(link)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        published = (
            parse_date_any(entry.get("published"), now)
            or parse_date_any(entry.get("updated"), now)
            or parse_date_any(entry.get("pubDate"), now)
        )
        if not published:
            continue
        author_detail = entry.get("author_detail") or {}
        entry_source = first_non_empty(
            author_detail.get("name") if isinstance(author_detail, dict) else "",
            entry.get("author"),
            source_name,
        )
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=maybe_fix_mojibake(entry_source),
                title=title,
                url=link,
                published_at=published,
                meta={"feed_url": feed_url},
            )
        )

    return out


def parse_aihot_api_items(payload: dict[str, Any], now: datetime | None = None) -> list[RawItem]:
    site_id = "aihot"
    site_name = "AI HOT"
    out: list[RawItem] = []
    seen_urls: set[str] = set()

    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        return out

    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        raw_score = entry.get("score")
        if isinstance(raw_score, bool):
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            continue
        if score < AIHOT_MIN_SCORE:
            continue

        title = maybe_fix_mojibake(str(first_non_empty(entry.get("title"), entry.get("title_en")) or "").strip())
        link = str(entry.get("url") or "").strip()
        if not title or not link:
            continue
        normalized_url = normalize_url(link)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)

        published = parse_iso(str(entry.get("publishedAt") or "")) or parse_date_any(entry.get("publishedAt"), now)
        source = maybe_fix_mojibake(str(first_non_empty(entry.get("source"), site_name)))
        score_value: int | float = int(score) if score.is_integer() else score
        out.append(
            RawItem(
                site_id=site_id,
                site_name=site_name,
                source=source,
                title=title,
                url=link,
                published_at=published,
                meta={
                    "api_url": AIHOT_ITEMS_API_URL,
                    "aihot_id": entry.get("id"),
                    "aihot_score": score_value,
                    "aihot_category": entry.get("category"),
                    "aihot_selected": bool(entry.get("selected")),
                    "summary": entry.get("summary"),
                },
            )
        )

    return out


def fetch_aihot(session: requests.Session, now: datetime) -> list[RawItem]:
    out: list[RawItem] = []
    cursor = ""
    for _ in range(AIHOT_API_MAX_PAGES):
        params: dict[str, Any] = {"mode": "selected", "take": AIHOT_API_TAKE}
        if cursor:
            params["cursor"] = cursor
        r = session.get(
            AIHOT_ITEMS_API_URL,
            timeout=30,
            params=params,
            headers={
                "User-Agent": AIHOT_API_UA,
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept": "application/json",
            },
        )
        r.raise_for_status()
        payload = r.json()
        out.extend(parse_aihot_api_items(payload, now))
        cursor = str(payload.get("nextCursor") or "")
        if not payload.get("hasNext") or not cursor:
            break
    return out




def extract_newsnow_source_ids(js: str) -> list[str]:
    marker = "{v2ex:vL"
    start = js.find(marker)
    if start == -1:
        return ["hackernews", "producthunt", "github", "sspai", "juejin", "36kr"]

    # Locate beginning "{" and parse until matching "}"
    block_start = start
    depth = 0
    end = None
    in_str = False
    esc = False

    for i, ch in enumerate(js[block_start:], block_start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue

        if ch == '"':
            in_str = True
            continue

        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end is None:
        return ["hackernews", "producthunt", "github", "sspai", "juejin", "36kr"]

    obj = js[block_start:end]
    all_keys = [m.group(2) for m in re.finditer(r'(["\']?)([a-zA-Z0-9_-]+)\1\s*:', obj)]

    ignore = {
        "name",
        "column",
        "home",
        "https",
        "color",
        "interval",
        "title",
        "type",
        "redirect",
        "desc",
    }

    source_ids: list[str] = []
    for key in all_keys:
        if key in ignore:
            continue
        if key not in source_ids:
            source_ids.append(key)

    # API currently returns around 57 source ids successfully.
    return source_ids


def fetch_newsnow(session: requests.Session, now: datetime) -> list[RawItem]:
    site_id = "newsnow"
    site_name = "NewsNow"

    home = session.get("https://newsnow.busiyi.world/", timeout=30)
    home.raise_for_status()
    soup = BeautifulSoup(home.text, "html.parser")

    bundle = None
    for script in soup.select("script[src]"):
        src = script.get("src", "")
        if "/assets/index-" in src and src.endswith(".js"):
            bundle = urljoin("https://newsnow.busiyi.world/", src)
            break

    source_ids = ["hackernews", "producthunt", "github", "sspai", "juejin", "36kr"]
    if bundle:
        js = session.get(bundle, timeout=30).text
        source_ids = extract_newsnow_source_ids(js)

    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "Origin": "https://newsnow.busiyi.world",
        "Referer": "https://newsnow.busiyi.world/",
    }

    response = session.post(
        "https://newsnow.busiyi.world/api/s/entire",
        json={"sources": source_ids},
        headers=headers,
        timeout=45,
    )

    if response.status_code != 200:
        # fallback to per-source API
        source_blocks = []
        for sid in source_ids:
            rr = session.get(f"https://newsnow.busiyi.world/api/s?id={sid}", headers=headers, timeout=20)
            if rr.status_code == 200:
                try:
                    source_blocks.append(rr.json())
                except Exception:
                    pass
    else:
        body = response.json()
        source_blocks = body.get("data") if isinstance(body, dict) else body
    if not isinstance(source_blocks, list):
        source_blocks = []

    out: list[RawItem] = []
    for block in source_blocks:
        sid = str(block.get("id") or "unknown")
        source_title = first_non_empty(block.get("title"), block.get("name"), block.get("desc"), sid)
        source_label = f"{source_title} ({sid})" if source_title != sid else sid
        updated = parse_unix_timestamp(block.get("updatedTime")) or now
        items = block.get("items") or []
        for it in items:
            title = str(it.get("title") or "").strip()
            url = str(it.get("url") or "").strip()
            if not title or not url:
                continue

            published = None
            published = published or parse_date_any(it.get("pubDate"), now)
            if not published:
                extra = it.get("extra") or {}
                if isinstance(extra, dict):
                    published = parse_date_any(extra.get("date"), now)
            if not published:
                published = updated

            out.append(
                RawItem(
                    site_id=site_id,
                    site_name=site_name,
                    source=source_label,
                    title=title,
                    url=url,
                    published_at=published,
                    meta={},
                )
            )

    return out


def collect_all(session: requests.Session, now: datetime) -> tuple[list[RawItem], list[dict[str, Any]]]:
    tasks = [
        ("official_ai", "Official AI Updates", fetch_official_ai_updates),
        ("curated_media", "Curated Media", fetch_curated_ai_media),
        ("aibreakfast", "AI Breakfast", fetch_ai_breakfast),
        ("followbuilders", "Follow Builders", fetch_follow_builders),
        ("techurls", "TechURLs", fetch_techurls),
        ("buzzing", "Buzzing", fetch_buzzing),
        ("iris", "Info Flow", fetch_iris),
        ("bestblogs", "BestBlogs", fetch_bestblogs),
        ("tophub", "TopHub", fetch_tophub),
        ("zeli", "Zeli", fetch_zeli),
        ("hackernews", "Hacker News", fetch_hacker_news_algolia),
        (SLOW_PROFESSOR_WECHAT_SITE_ID, "微信公众号：慢教授的科研江湖", fetch_slow_professor_wechat),
        (RABBIT_PROFESSOR_WECHAT_SITE_ID, "微信公众号：兔教授是我", fetch_rabbit_professor_wechat),
        (DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID, "微信公众号：数字生命卡兹克", fetch_digital_life_khazix_wechat),
        (AI_WATTS_WECHAT_SITE_ID, "微信公众号：AI沃茨", fetch_ai_watts_wechat),
        ("aihubtoday", "AI HubToday", fetch_ai_hubtoday),
        ("aibase", "AIbase", fetch_aibase),
        ("aihot", "AI HOT", fetch_aihot),
        ("newsnow", "NewsNow", fetch_newsnow),
    ]

    raw_items: list[RawItem] = []
    statuses: list[dict[str, Any]] = []

    def run_source(task):
        site_id, site_name, fn = task
        start = time.perf_counter()
        print(f"[source] {site_id}: start", flush=True)
        error = None
        items = []
        supplemental = {}
        try:
            # Each worker owns its session; requests.Session is not shared.
            with create_session() as worker_session:
                items = fn(worker_session, now)
                if site_id == "aihot" and not items:
                    raise ValueError("No scored entries")
        except Exception as exc:
            error = str(exc)
            if site_id == "aihot":
                # This RSS feed is curated but lacks numerical scores. Keep it out of scored rankings.
                try:
                    with create_session() as backup_session:
                        feed = backup_session.get(AIHOT_FEED_URL, timeout=12)
                    feed.raise_for_status()
                    rows = [x for x in parse_aihot_feed_items(feed.content, now)
                            if x.published_at and now - timedelta(hours=24) <= x.published_at <= now]
                    if rows:
                        supplemental = {"fallback": "rss_preview", "unscored": [
                            {"title": x.title[:165], "url": x.url, "published_at": iso(x.published_at)}
                            for x in rows[:3]
                        ]}
                except (requests.RequestException, ValueError, TypeError):
                    pass
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        print(f"[source] {site_id}: {'failed' if error else 'done'} "
              f"items={len(items)} elapsed_ms={elapsed_ms}", flush=True)
        return items, {
            "site_id": site_id, "site_name": site_name,
            "ok": error is None, "item_count": len(items),
            "duration_ms": elapsed_ms, "error": error, **supplemental,
        }

    with ThreadPoolExecutor(max_workers=6) as executor:
        # map preserves the original source ordering for deterministic ranking.
        for items, status in executor.map(run_source, tasks):
            raw_items.extend(items)
            statuses.append(status)

    return raw_items, statuses


def parse_opml_subscriptions(opml_path: Path) -> list[dict[str, str]]:
    if _PUBLIC_MODE:
        if __package__:
            from .public_feeds import approved_opml
        else:
            from public_feeds import approved_opml
        clean, _, _ = approved_opml(opml_path.read_bytes())
        root = ET.fromstring(clean)
    else:
        root = ET.parse(opml_path).getroot()
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    for outline in root.findall(".//outline"):
        xml_url = str(outline.attrib.get("xmlUrl") or "").strip()
        if not xml_url:
            continue
        if xml_url in seen:
            continue
        seen.add(xml_url)
        title = first_non_empty(
            outline.attrib.get("title"),
            outline.attrib.get("text"),
            host_of_url(xml_url),
            xml_url,
        )
        html_url = str(outline.attrib.get("htmlUrl") or "").strip()
        out.append(
            {
                "title": title,
                "xml_url": xml_url,
                "html_url": html_url,
            }
        )
    return out


def resolve_official_rss_url(feed_url: str) -> tuple[str | None, str | None]:
    src = (feed_url or "").strip()
    if not src:
        return None, "empty_url"
    if src in RSS_FEED_SKIP_EXACT:
        return None, "no_official_rss_or_unreachable"
    for prefix in RSS_FEED_SKIP_PREFIXES:
        if src.startswith(prefix):
            return None, "no_official_rss_for_source_type"
    replaced = RSS_FEED_REPLACEMENTS.get(src)
    if replaced:
        return replaced, "official_replacement"
    return src, None


def resolve_opml_bridge_source(feed_url: str, html_url: str = "") -> dict[str, str] | None:
    src = (feed_url or "").strip()
    parsed = urlparse(src)
    path = parsed.path.strip("/")
    parts = [p for p in path.split("/") if p]

    if parsed.netloc == "rsshub.app" and len(parts) >= 3 and parts[:2] == ["telegram", "channel"]:
        slug = parts[2]
        return {
            "bridge_type": "telegram",
            "bridge_slug": slug,
            "url": f"https://t.me/s/{slug}",
        }

    if parsed.netloc == "rsshub.app" and len(parts) >= 3 and parts[0] == "jike":
        kind = parts[1]
        ident = parts[2]
        if kind == "topic":
            return {
                "bridge_type": "jike",
                "bridge_kind": "topic",
                "bridge_slug": ident,
                "url": f"https://m.okjike.com/topics/{ident}",
            }
        if kind == "user":
            return {
                "bridge_type": "jike",
                "bridge_kind": "user",
                "bridge_slug": ident,
                "url": f"https://m.okjike.com/users/{ident}",
            }

    html = (html_url or "").strip()
    if html.startswith("https://t.me/s/"):
        slug = html.rstrip("/").split("/")[-1]
        return {"bridge_type": "telegram", "bridge_slug": slug, "url": html}
    if html.startswith("https://m.okjike.com/topics/"):
        ident = html.rstrip("/").split("/")[-1]
        return {"bridge_type": "jike", "bridge_kind": "topic", "bridge_slug": ident, "url": html}
    if html.startswith("https://m.okjike.com/users/"):
        ident = html.rstrip("/").split("/")[-1]
        return {"bridge_type": "jike", "bridge_kind": "user", "bridge_slug": ident, "url": html}

    return None


def compact_title(text: str, limit: int = 96) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def parse_telegram_public_items(
    html: str,
    *,
    now: datetime,
    source_name: str,
    slug: str,
) -> list[RawItem]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[RawItem] = []
    for msg in soup.select(".tgme_widget_message"):
        data_post = str(msg.get("data-post") or "").strip()
        if not data_post:
            continue
        text_node = msg.select_one(".tgme_widget_message_text")
        text = text_node.get_text(" ", strip=True) if text_node else ""
        if not text:
            preview_title = msg.select_one(".tgme_widget_message_link_preview_title")
            text = preview_title.get_text(" ", strip=True) if preview_title else ""
        if not text:
            continue
        time_node = msg.select_one("time[datetime]")
        published = parse_date_any(time_node.get("datetime") if time_node else None, now)
        if not published:
            continue
        url = f"https://t.me/{data_post}"
        out.append(
            RawItem(
                site_id="opmlrss",
                site_name="OPML RSS",
                source=source_name,
                title=compact_title(text),
                url=url,
                published_at=published,
                meta={"bridge_type": "telegram", "bridge_slug": slug, "feed_home": f"https://t.me/s/{slug}"},
            )
        )
    return out


def parse_jike_public_items(
    html: str,
    *,
    now: datetime,
    source_name: str,
    source_url: str,
) -> list[RawItem]:
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if script is None or not script.string:
        return []
    try:
        payload = json.loads(script.string)
    except Exception:
        return []
    page_props = payload.get("props", {}).get("pageProps", {})
    posts = page_props.get("posts") or []
    out: list[RawItem] = []
    for post in posts:
        if not isinstance(post, dict):
            continue
        post_id = str(post.get("id") or "").strip()
        text = str(post.get("content") or "").strip()
        if not post_id or not text:
            continue
        published = parse_date_any(post.get("createdAt") or post.get("actionTime"), now)
        if not published:
            continue
        out.append(
            RawItem(
                site_id="opmlrss",
                site_name="OPML RSS",
                source=source_name,
                title=compact_title(text),
                url=f"https://m.okjike.com/originalPosts/{post_id}",
                published_at=published,
                meta={"bridge_type": "jike", "feed_home": source_url},
            )
        )
    return out


def fetch_opml_rss(
    now: datetime,
    opml_path: Path,
    max_feeds: int = 0,
) -> tuple[list[RawItem], dict[str, Any], list[dict[str, Any]]]:
    feeds = parse_opml_subscriptions(opml_path)
    if max_feeds > 0:
        selected = feeds[:max_feeds]
        selected_urls = {feed.get("xml_url") for feed in selected}
        for feed in feeds[max_feeds:]:
            if is_slow_professor_feed_descriptor(feed) and feed.get("xml_url") not in selected_urls:
                selected.append(feed)
                selected_urls.add(feed.get("xml_url"))
        feeds = selected

    out: list[RawItem] = []
    feed_statuses: list[dict[str, Any]] = []
    resolved_feeds: list[dict[str, str]] = []

    for feed in feeds:
        original_url = feed["xml_url"]
        bridge = resolve_opml_bridge_source(original_url, feed.get("html_url") or "")
        if bridge:
            record = dict(feed)
            record["xml_url_original"] = original_url
            record["xml_url"] = bridge["url"]
            record["replaced"] = True
            record.update(bridge)
            resolved_feeds.append(record)
            continue

        resolved_url, skip_reason = resolve_official_rss_url(original_url)
        if not resolved_url:
            feed_id = hashlib.sha1(original_url.encode("utf-8")).hexdigest()[:10]
            feed_statuses.append(
                {
                    "site_id": f"opmlrss:{feed_id}",
                    "site_name": "OPML RSS",
                    "feed_title": feed["title"],
                    "feed_url": original_url,
                    "effective_feed_url": None,
                    "ok": True,
                    "item_count": 0,
                    "duration_ms": 0,
                    "error": None,
                    "skipped": True,
                    "skip_reason": skip_reason or "skipped",
                    "replaced": False,
                }
            )
            continue
        record = dict(feed)
        record["xml_url_original"] = original_url
        record["xml_url"] = resolved_url
        record["replaced"] = bool(resolved_url != original_url)
        resolved_feeds.append(record)

    def fetch_single_feed(feed: dict[str, str]) -> tuple[list[RawItem], dict[str, Any]]:
        feed_url = feed["xml_url"]
        original_feed_url = str(feed.get("xml_url_original") or feed_url)
        feed_title = feed["title"]
        feed_id = hashlib.sha1(feed_url.encode("utf-8")).hexdigest()[:10]
        is_slow_professor_feed = is_slow_professor_feed_descriptor(feed)
        start = time.perf_counter()
        error = None
        local_items: list[RawItem] = []

        try:
            headers = {"User-Agent": BROWSER_UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
            if _PUBLIC_MODE:
                with create_session() as session:
                    resp = session.get(feed_url, timeout=12, headers=headers)
            else:
                resp = requests.get(feed_url, timeout=12, headers=headers)
            resp.raise_for_status()

            bridge_type = str(feed.get("bridge_type") or "")
            if bridge_type == "telegram":
                local_items = parse_telegram_public_items(
                    resp.text,
                    now=now,
                    source_name=feed_title,
                    slug=str(feed.get("bridge_slug") or ""),
                )
            elif bridge_type == "jike":
                local_items = parse_jike_public_items(
                    resp.text,
                    now=now,
                    source_name=feed_title,
                    source_url=feed_url,
                )
            elif feedparser is not None:
                parsed = feedparser.parse(resp.content)
                source_name = first_non_empty(
                    feed_title,
                    getattr(parsed, "feed", {}).get("title"),
                    host_of_url(feed_url),
                )
                entries = parsed.entries
                for entry in entries:
                    title = str(entry.get("title", "")).strip()
                    link = str(entry.get("link", "")).strip()
                    if not title or not link:
                        continue
                    published = (
                        parse_date_any(entry.get("published"), now)
                        or parse_date_any(entry.get("updated"), now)
                        or parse_date_any(entry.get("pubDate"), now)
                    )
                    if not published:
                        continue
                    site_id = SLOW_PROFESSOR_WECHAT_SITE_ID if is_slow_professor_feed else "opmlrss"
                    site_name = "微信公众号" if is_slow_professor_feed else "OPML RSS"
                    item_source = SLOW_PROFESSOR_WECHAT_SOURCE if is_slow_professor_feed else source_name
                    source_mode = "opml_wechat_rss" if is_slow_professor_feed else "opml_rss"
                    local_items.append(
                        RawItem(
                            site_id=site_id,
                            site_name=site_name,
                            source=item_source,
                            title=title,
                            url=link,
                            published_at=published,
                            meta={
                                "summary": entry_summary_text(entry),
                                "feed_url": feed_url,
                                "feed_home": feed.get("html_url") or "",
                                "source_mode": source_mode,
                            },
                        )
                    )
            else:
                source_name = first_non_empty(feed_title, host_of_url(feed_url))
                entries = parse_feed_entries_via_xml(resp.content)
                for entry in entries:
                    published = parse_date_any(entry.get("published"), now)
                    if not published:
                        continue
                    site_id = SLOW_PROFESSOR_WECHAT_SITE_ID if is_slow_professor_feed else "opmlrss"
                    site_name = "微信公众号" if is_slow_professor_feed else "OPML RSS"
                    item_source = SLOW_PROFESSOR_WECHAT_SOURCE if is_slow_professor_feed else source_name
                    source_mode = "opml_wechat_rss" if is_slow_professor_feed else "opml_rss"
                    local_items.append(
                        RawItem(
                            site_id=site_id,
                            site_name=site_name,
                            source=item_source,
                            title=entry.get("title", ""),
                            url=entry.get("link", ""),
                            published_at=published,
                            meta={
                                "summary": entry.get("summary", ""),
                                "feed_url": feed_url,
                                "feed_home": feed.get("html_url") or "",
                                "source_mode": source_mode,
                            },
                        )
                    )
        except Exception as exc:
            error = str(exc)

        if is_slow_professor_feed and local_items:
            enrich_slow_professor_item_summaries(local_items, requests.get)

        duration_ms = int((time.perf_counter() - start) * 1000)
        public_feed_url = "configured" if is_slow_professor_feed else original_feed_url
        public_effective_feed_url = "configured" if is_slow_professor_feed else feed_url
        status = {
            "site_id": f"opmlrss:{feed_id}",
            "site_name": "OPML RSS",
            "feed_title": feed_title,
            "feed_url": public_feed_url,
            "effective_feed_url": public_effective_feed_url,
            "ok": error is None,
            "item_count": len(local_items),
            "duration_ms": duration_ms,
            "error": error,
            "skipped": False,
            "skip_reason": None,
            "replaced": bool(original_feed_url != feed_url),
            "bridge_type": feed.get("bridge_type"),
            "topic_site_id": SLOW_PROFESSOR_WECHAT_SITE_ID if is_slow_professor_feed else None,
        }
        return local_items, status

    if resolved_feeds:
        worker_count = min(20, max(4, len(resolved_feeds)))
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(fetch_single_feed, feed) for feed in resolved_feeds]
            for future in as_completed(futures):
                items, status = future.result()
                out.extend(items)
                feed_statuses.append(status)

    feed_statuses.sort(key=lambda x: str(x.get("feed_title") or x.get("feed_url") or ""))
    total_duration_ms = sum(int(s.get("duration_ms") or 0) for s in feed_statuses)
    ok_feeds = sum(1 for s in feed_statuses if s["ok"])
    failed_feeds = sum(1 for s in feed_statuses if not s["ok"])
    skipped_feeds = sum(1 for s in feed_statuses if s.get("skipped"))
    replaced_feeds = sum(1 for s in feed_statuses if s.get("replaced"))

    summary_status = {
        "site_id": "opmlrss",
        "site_name": "OPML RSS",
        "ok": ok_feeds > 0,
        "partial_failures": failed_feeds,
        "item_count": len(out),
        "duration_ms": total_duration_ms,
        "error": None if failed_feeds == 0 else f"{failed_feeds} feeds failed",
        "feed_count": len(feeds),
        "effective_feed_count": len(resolved_feeds),
        "ok_feed_count": ok_feeds,
        "failed_feed_count": failed_feeds,
        "skipped_feed_count": skipped_feeds,
        "replaced_feed_count": replaced_feeds,
    }
    return out, summary_status, feed_statuses


def load_archive(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

    items = payload.get("items", [])
    out: dict[str, dict[str, Any]] = {}
    if isinstance(items, list):
        for it in items:
            item_id = it.get("id")
            if item_id:
                out[item_id] = it
    elif isinstance(items, dict):
        for item_id, it in items.items():
            if isinstance(it, dict):
                it["id"] = item_id
                out[item_id] = it
    return out


def event_time(record: dict[str, Any]) -> datetime | None:
    # RSS sources must rely on the source's publish time only.
    # first_seen_at is fetch time and would falsely mark historical items as "24h".
    if str(record.get("site_id") or "") in {
        "opmlrss",
        SLOW_PROFESSOR_WECHAT_SITE_ID,
        RABBIT_PROFESSOR_WECHAT_SITE_ID,
        DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID,
        AI_WATTS_WECHAT_SITE_ID,
    }:
        return parse_iso(record.get("published_at"))
    return parse_iso(record.get("published_at")) or parse_iso(record.get("first_seen_at"))


def is_legacy_invalid_slow_professor_record(record: dict[str, Any]) -> bool:
    if str(record.get("site_id") or "") != SLOW_PROFESSOR_WECHAT_SITE_ID:
        return False
    hay = f"{record.get('title') or ''} {record.get('url') or ''}".lower()
    return "scut.edu.cn" in hay or "慢生产力" in hay or "固定入口" in hay


SOURCE_TIER_BY_SITE: dict[str, tuple[str, str, int]] = {
    "official_ai": ("official", "官方一手源", 0),
    "curated_media": ("ai_media", "精选AI媒体", 2),
    "aibreakfast": ("ai_vertical", "AI垂直源", 1),
    "aihubtoday": ("ai_vertical", "AI垂直源", 1),
    "aibase": ("ai_vertical", "AI垂直源", 1),
    "aihot": ("ai_vertical", "AI垂直源", 1),
    "bestblogs": ("ai_vertical", "AI垂直源", 1),
    "waytoagi": ("community", "社区更新", 2),
    "followbuilders": ("builders", "Builders/X源", 2),
    "opmlrss": ("user_opml", "RSS/OPML", 3),
    SLOW_PROFESSOR_WECHAT_SITE_ID: ("slow_professor", "慢教授公众号", 1),
    RABBIT_PROFESSOR_WECHAT_SITE_ID: ("self_media", "自媒体源", 4),
    DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID: ("self_media", "自媒体源", 4),
    AI_WATTS_WECHAT_SITE_ID: ("self_media", "自媒体源", 4),
    "tikhub_douyin": ("self_media", "自媒体源", 4),
    "tikhub_xiaohongshu": ("self_media", "自媒体源", 4),
    "xapi": ("advanced", "高级源", 4),
    "socialdata_x": ("advanced", "高级源", 4),
    "techurls": ("discussion", "热议参考", 5),
    "buzzing": ("discussion", "热议参考", 5),
    "iris": ("discussion", "热议参考", 5),
    "tophub": ("discussion", "热议参考", 5),
    "zeli": ("discussion", "热议参考", 5),
    "hackernews": ("discussion", "热议参考", 5),
    "newsnow": ("discussion", "热议参考", 5),
}

SOURCE_TIER_IMPORTANCE = {
    "official": 1.0,
    "ai_vertical": 0.78,
    "ai_media": 0.58,
    "community": 0.54,
    "builders": 0.62,
    "user_opml": 0.5,
    "self_media": 0.48,
    "advanced": 0.45,
    "discussion": 0.32,
    "other": 0.25,
}

TITLE_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "for",
    "from",
    "in",
    "into",
    "is",
    "new",
    "of",
    "on",
    "the",
    "to",
    "with",
    "发布",
    "推出",
    "上线",
    "更新",
}

VENDOR_ALIASES = {
    "openai": "openai",
    "anthropic": "anthropic",
    "claude": "anthropic",
    "google": "google",
    "deepmind": "google",
    "gemini": "google",
    "microsoft": "microsoft",
    "github": "github",
    "huggingface": "huggingface",
    "hugging face": "huggingface",
    "meta": "meta",
    "llama": "meta",
    "deepseek": "deepseek",
    "mistral": "mistral",
    "xai": "xai",
    "grok": "xai",
}

MODEL_RE = re.compile(
    r"(?i)\b("
    r"gpt[-\s]?\d+(?:\.\d+)?[a-z]*|"
    r"claude(?:[-\s]?(?:opus|sonnet|haiku))?[-\s]?\d+(?:\.\d+)?|"
    r"gemini[-\s]?\d+(?:\.\d+)?|"
    r"llama[-\s]?\d+(?:\.\d+)?|"
    r"deepseek[-\s]?[a-z0-9.]+|"
    r"grok[-\s]?\d+(?:\.\d+)?|"
    r"mistral[-\s]?[a-z0-9.]+"
    r")\b"
)


def source_tier_for_site(site_id: str) -> dict[str, Any]:
    sid = str(site_id or "").strip().lower()
    if sid.startswith("opmlrss"):
        sid = "opmlrss"
    tier, label, rank = SOURCE_TIER_BY_SITE.get(sid, ("other", "其他来源", 9))
    return {"source_tier": tier, "source_tier_label": label, "source_tier_rank": rank}


def add_source_tier_fields(record: dict[str, Any]) -> dict[str, Any]:
    out = dict(record)
    out.update(source_tier_for_site(str(out.get("site_id") or "")))
    return out


def source_tier_sort_key(record: dict[str, Any]) -> tuple[int, float, str]:
    tier = source_tier_for_site(str(record.get("site_id") or ""))
    ts = event_time(record)
    return (int(tier["source_tier_rank"]), -(ts.timestamp() if ts else 0), str(record.get("title") or ""))


AI_KEYWORDS = [
    "aigc",
    "llm",
    "gpt",
    "claude",
    "gemini",
    "deepseek",
    "openai",
    "anthropic",
    "copilot",
    "codex",
    "mcp",
    "hugging face",
    "huggingface",
    "transformer",
    "prompt",
    "diffusion",
    "agent",
    "多模态",
    "大模型",
    "模型",
    "人工智能",
    "机器学习",
    "深度学习",
    "智能体",
    "算力",
    "推理",
    "微调",
]

TECH_KEYWORDS = [
    "robot",
    "robotics",
    "embodied",
    "autonomous",
    "vision",
    "chip",
    "semiconductor",
    "cuda",
    "npu",
    "gpu",
    "cloud",
    "developer",
    "开源",
    "技术",
    "编程",
    "软件",
    "芯片",
    "机器人",
    "具身",
]

NOISE_KEYWORDS = [
    "娱乐",
    "明星",
    "八卦",
    "足球",
    "篮球",
    "彩票",
    "情感",
    "旅游",
    "美食",
]

COMMERCE_NOISE_KEYWORDS = [
    "淘宝",
    "天猫",
    "京东",
    "拼多多",
    "券后",
    "热销总榜",
    "促销",
    "优惠",
    "补贴",
    "下单",
    "首发价",
]

EN_SIGNAL_RE = re.compile(
    r"(?i)(?<![a-z0-9])(ai|aigc|llm|gpt|openai|anthropic|deepseek|gemini|claude|robot|robotics|embodied|autonomous|machine learning|artificial intelligence|transformer|diffusion|agent)(?![a-z0-9])"
)

TOPHUB_ALLOW_KEYWORDS = [
    "readhub · ai",
    "hacker news",
    "github",
    "product hunt",
    "v2ex",
    "少数派",
    "infoq",
    "36氪",
    "机器之心",
    "量子位",
    "科技",
    "人工智能",
    "机器人",
    "具身",
    "开源",
]

TOPHUB_BLOCK_KEYWORDS = [
    "热销总榜",
    "淘宝",
    "天猫",
    "京东",
    "拼多多",
    "抖音",
    "快手",
    "微博",
    "小红书",
]


MEANINGFUL_EN_SIGNAL_RE = re.compile(
    r"(?i)(?<![a-z0-9])(ai|aigc|llm|gpt|openai|anthropic|deepseek|gemini|claude|robot|robotics|embodied|autonomous|machine learning|artificial intelligence|transformer|diffusion)(?![a-z0-9])"
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_LIKE_RE = re.compile(r"\b(sk-(?!hynix\b)[A-Za-z0-9_-]{12,}|(?:api[_-]?key|secret|token)=([^\s&]{6,}))\b", re.I)
BROAD_AI_TERMS = {"agent", "模型", "推理"}


def contains_any_keyword(haystack: str, keywords: list[str]) -> bool:
    h = haystack.lower()
    return any(k in h for k in keywords)


def contains_meaningful_ai_signal(haystack: str) -> bool:
    h = haystack.lower()
    if MEANINGFUL_EN_SIGNAL_RE.search(h):
        return True
    return any(k in h for k in AI_KEYWORDS if k not in BROAD_AI_TERMS)


def redact_public_text(text: str) -> str:
    if not isinstance(text, str) or not text:
        return text
    text = EMAIL_RE.sub("[redacted-email]", text)
    return SECRET_LIKE_RE.sub("[redacted-secret]", text)


def sanitize_public_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_public_text(value)
    if isinstance(value, list):
        return [sanitize_public_value(item) for item in value]
    if isinstance(value, dict):
        return {key: sanitize_public_value(val) for key, val in value.items()}
    return value


def sanitize_public_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return sanitize_public_value(payload)


def compact_public_snippet(text: str, max_chars: int = 240) -> str:
    """Return a short redacted snippet suitable for public/static JSON."""
    snippet = re.sub(r"\s+", " ", str(text or "")).strip()
    snippet = redact_public_text(snippet)
    if len(snippet) <= max_chars:
        return snippet
    return snippet[: max_chars - 1].rstrip() + "…"


def sender_domain_from_address(raw_sender: str) -> str | None:
    """Extract only the sender domain; never expose the raw email address."""
    _, email_addr = parseaddr(str(raw_sender or ""))
    if "@" not in email_addr:
        return None
    domain = email_addr.rsplit("@", 1)[-1].strip().lower().strip(">")
    return domain or None


def parse_domain_filter(raw: str) -> list[str]:
    """Parse a comma-separated sender-domain allowlist for private newsletter demos."""
    domains: list[str] = []
    for part in re.split(r"[,\s]+", str(raw or "")):
        domain = part.strip().lower().lstrip("@")
        if domain and re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
            domains.append(domain)
    return sorted(set(domains))


def domain_matches_filter(sender_domain: str | None, allowed_domains: list[str]) -> bool:
    if not allowed_domains:
        return True
    domain = str(sender_domain or "").lower().strip()
    return any(domain == allowed or domain.endswith(f".{allowed}") for allowed in allowed_domains)


def filter_agentmail_messages_by_domain(
    messages: list[dict[str, Any]],
    allowed_domains: list[str],
) -> list[dict[str, Any]]:
    if not allowed_domains:
        return messages
    return [
        msg
        for msg in messages
        if domain_matches_filter(sender_domain_from_address(str(msg.get("from") or "")), allowed_domains)
    ]


def safe_agentmail_item(message: dict[str, Any]) -> dict[str, Any]:
    """Convert an AgentMail MessageItem into a metadata-only public digest item."""
    message_id = str(message.get("message_id") or "")
    stable_id = hashlib.sha1(message_id.encode("utf-8")).hexdigest()[:12] if message_id else "unknown"
    domain = sender_domain_from_address(str(message.get("from") or ""))
    attachments = message.get("attachments") or []
    return {
        "id": f"agentmail:{stable_id}",
        "source_type": "email_newsletter",
        "source": f"AgentMail · {domain}" if domain else "AgentMail",
        "sender_domain": domain,
        "subject": compact_public_snippet(str(message.get("subject") or ""), max_chars=180),
        "preview": compact_public_snippet(str(message.get("preview") or ""), max_chars=240),
        "received_at": message.get("timestamp") or message.get("created_at"),
        "has_attachments": bool(attachments),
        "attachment_count": len(attachments) if isinstance(attachments, list) else 0,
    }


def build_agentmail_digest_payload(
    messages: list[dict[str, Any]],
    generated_at: str,
    window_hours: int,
    allowed_sender_domains: list[str] | None = None,
) -> dict[str, Any]:
    """Build a privacy-preserving digest from AgentMail list-message results."""
    filtered_messages = filter_agentmail_messages_by_domain(messages, allowed_sender_domains or [])
    items = [safe_agentmail_item(msg) for msg in filtered_messages]
    return sanitize_public_payload(
        {
            "generated_at": generated_at,
            "source": "agentmail",
            "enabled": True,
            "window_hours": window_hours,
            "privacy": "metadata_only_no_body",
            "allowed_sender_domains": allowed_sender_domains or [],
            "total_messages": len(items),
            "items": items,
        }
    )


def fetch_agentmail_digest(
    session: requests.Session,
    api_key: str,
    inbox_id: str,
    generated_at: str,
    after: str,
    limit: int = AGENTMAIL_DEFAULT_LIMIT,
    base_url: str = AGENTMAIL_API_BASE_DEFAULT,
    window_hours: int = 24,
    allowed_sender_domains: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch AgentMail MessageItem metadata; deliberately does not request bodies or raw .eml."""
    base = (base_url or AGENTMAIL_API_BASE_DEFAULT).rstrip("/")
    url = f"{base}/v0/inboxes/{inbox_id}/messages"
    response = session.get(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        params={
            "limit": max(1, min(int(limit or AGENTMAIL_DEFAULT_LIMIT), 100)),
            "after": after,
            "ascending": "false",
            "include_spam": "false",
            "include_trash": "false",
            "include_blocked": "false",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    messages = payload.get("messages") if isinstance(payload, dict) else []
    if not isinstance(messages, list):
        messages = []
    return build_agentmail_digest_payload(
        messages,
        generated_at=generated_at,
        window_hours=window_hours,
        allowed_sender_domains=allowed_sender_domains,
    )


def env_flag(name: str) -> bool:
    return str(os.environ.get(name) or "").strip().lower() in {"1", "true", "yes", "on"}


def env_flag_default(name: str, default: bool) -> bool:
    """Three-state toggle: unset/blank -> default; explicit truthy/falsey wins.

    Used for the *_ENABLED switches so API-key presence is the primary driver
    (key in env -> source runs) while ENABLED stays available as an explicit
    kill switch: set it to 0/false/no/off to force a paid source off even when a
    key is present."""
    raw = str(os.environ.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    try:
        return int(str(os.environ.get(name) or default).strip() or default)
    except ValueError:
        return default


def env_float(name: str, default: float) -> float:
    try:
        return float(str(os.environ.get(name) or default).strip() or default)
    except ValueError:
        return default


def load_paid_source_state(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    sources = payload.get("sources")
    if not isinstance(sources, dict):
        sources = {}
    return {"schema_version": 1, "sources": sources}


def paid_source_interval_hours(prefix: str) -> int:
    default = PAID_SOURCE_DEFAULT_INTERVAL_HOURS_BY_PREFIX.get(prefix, PAID_SOURCE_DEFAULT_INTERVAL_HOURS)
    interval = env_int(f"{prefix}_RUN_INTERVAL_HOURS", default)
    return max(1, min(interval, PAID_SOURCE_MAX_INTERVAL_HOURS))


def paid_source_state_entry(state: dict[str, Any] | None, source_key: str) -> dict[str, Any]:
    if not isinstance(state, dict):
        return {}
    sources = state.get("sources")
    if not isinstance(sources, dict):
        return {}
    entry = sources.get(source_key)
    return entry if isinstance(entry, dict) else {}


def paid_source_run_gate(
    prefix: str,
    source_key: str,
    now: datetime,
    state: dict[str, Any] | None,
) -> tuple[bool, str | None]:
    if env_flag(f"{prefix}_FORCE_RUN"):
        return True, None

    current = now.astimezone(UTC)
    interval_hours = paid_source_interval_hours(prefix)
    entry = paid_source_state_entry(state, source_key)
    last_run = parse_iso(str(entry.get("last_run_at") or ""))
    if last_run:
        due_at = last_run.astimezone(UTC) + timedelta(hours=interval_hours)
        if current < due_at:
            return False, f"before_{source_key}_run_interval"
        return True, None

    run_hour = max(0, min(env_int(f"{prefix}_RUN_UTC_HOUR", 0), 23))
    minute_max = max(0, min(env_int(f"{prefix}_RUN_UTC_MINUTE_MAX", 10), 59))
    if current.hour == run_hour and current.minute <= minute_max:
        return True, None
    return False, f"outside_{source_key}_initial_window"


def update_paid_source_state(
    state: dict[str, Any],
    source_key: str,
    status: dict[str, Any],
    now: datetime,
) -> None:
    if not status.get("attempted"):
        return
    sources = state.setdefault("sources", {})
    if not isinstance(sources, dict):
        sources = {}
        state["sources"] = sources
    entry = sources.setdefault(source_key, {})
    if not isinstance(entry, dict):
        entry = {}
        sources[source_key] = entry
    entry["last_run_at"] = iso(now)
    entry["last_ok"] = bool(status.get("ok"))
    entry["last_item_count"] = int(status.get("item_count") or 0)
    if status.get("ok"):
        entry["last_success_at"] = iso(now)
        entry.pop("last_error", None)
    elif status.get("error"):
        entry["last_error"] = status.get("error")


def sync_paid_source_status_timestamps(
    status: dict[str, Any],
    state: dict[str, Any],
    source_key: str,
) -> None:
    """Keep the published status aligned with the state used by the run gate."""
    entry = paid_source_state_entry(state, source_key)
    status["last_run_at"] = entry.get("last_run_at")
    status["last_success_at"] = entry.get("last_success_at")


def maybe_fetch_agentmail_digest(
    session: requests.Session,
    generated_at: str,
    after: str,
    window_hours: int,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Fetch AgentMail only when explicitly enabled and fully configured."""
    status: dict[str, Any] = {
        "enabled": env_flag("EMAIL_DIGEST_ENABLED"),
        "ok": None,
        "item_count": 0,
        "privacy": "metadata_only_no_body",
        "published_by_default": False,
    }
    if not status["enabled"]:
        return None, status

    agentmail_api_key = str(os.environ.get("AGENTMAIL_API_KEY") or "").strip()
    agentmail_inbox_id = str(os.environ.get("AGENTMAIL_INBOX_ID") or "").strip()
    agentmail_base_url = str(os.environ.get("AGENTMAIL_API_BASE_URL") or AGENTMAIL_API_BASE_DEFAULT).strip()
    agentmail_limit = env_int("AGENTMAIL_LIMIT", AGENTMAIL_DEFAULT_LIMIT)
    allowed_sender_domains = parse_domain_filter(str(os.environ.get("AGENTMAIL_ALLOWED_SENDER_DOMAINS") or ""))
    status["allowed_sender_domains"] = allowed_sender_domains
    if not (agentmail_api_key and agentmail_inbox_id):
        status["ok"] = False
        status["error"] = "missing_agentmail_credentials"
        return None, status

    try:
        payload = fetch_agentmail_digest(
            session,
            api_key=agentmail_api_key,
            inbox_id=agentmail_inbox_id,
            generated_at=generated_at,
            after=after,
            limit=agentmail_limit,
            base_url=agentmail_base_url,
            window_hours=window_hours,
            allowed_sender_domains=allowed_sender_domains,
        )
        status["ok"] = True
        status["item_count"] = int(payload.get("total_messages") or 0)
        return payload, status
    except Exception as exc:
        status["ok"] = False
        status["error"] = type(exc).__name__
        return None, status


def x_api_should_run_now(now: datetime) -> bool:
    """Gate paid X API reads so a 30-minute cron does not spend every run."""
    if env_flag("X_API_FORCE_RUN"):
        return True
    run_hour = max(0, min(env_int("X_API_RUN_UTC_HOUR", 0), 23))
    minute_max = max(0, min(env_int("X_API_RUN_UTC_MINUTE_MAX", 10), 59))
    return now.astimezone(UTC).hour == run_hour and now.astimezone(UTC).minute <= minute_max


def x_api_status_base(now: datetime) -> dict[str, Any]:
    daily_post_limit = max(0, env_int("X_API_DAILY_POST_LIMIT", X_API_DEFAULT_MAX_RESULTS))
    max_results = max(10, min(env_int("X_API_MAX_RESULTS", X_API_DEFAULT_MAX_RESULTS), 100))
    effective_cap = min(max_results, daily_post_limit) if daily_post_limit else 0
    enable_toggle = env_flag_default("X_API_ENABLED", True)
    token_present = bool(
        str(os.environ.get("X_BEARER_TOKEN") or os.environ.get("X_API_BEARER_TOKEN") or "").strip()
    )
    return {
        "enabled": enable_toggle and token_present,
        "enable_toggle": enable_toggle,
        "api_key_present": token_present,
        "ok": None,
        "item_count": 0,
        "privacy": "public_posts_metadata_only",
        "published_by_default": False,
        "official_free_read_quota": False,
        "unit_cost_usd_per_post_read": X_API_POST_READ_COST_USD,
        "daily_post_limit": daily_post_limit,
        "max_results_per_run": max_results,
        "effective_result_cap": effective_cap,
        "estimated_max_cost_usd_per_run": round(effective_cap * X_API_POST_READ_COST_USD, 4),
        "run_utc_hour": max(0, min(env_int("X_API_RUN_UTC_HOUR", 0), 23)),
        "generated_date_utc": now.astimezone(UTC).date().isoformat(),
    }


def fetch_x_api_recent_search(
    session: requests.Session,
    bearer_token: str,
    query: str,
    now: datetime,
    max_results: int,
    base_url: str = X_API_BASE_DEFAULT,
) -> list[RawItem]:
    """Fetch public recent-search Posts from X API v2; no writes and no DMs."""
    query = re.sub(r"\s+", " ", (query or X_API_DEFAULT_QUERY).strip())
    if len(query) > X_API_MAX_QUERY_CHARS:
        raise ValueError("x_query_too_long")
    capped_max_results = max(10, min(int(max_results or X_API_DEFAULT_MAX_RESULTS), 100))
    url = f"{(base_url or X_API_BASE_DEFAULT).rstrip('/')}/2/tweets/search/recent"
    response = session.get(
        url,
        headers={"Authorization": f"Bearer {bearer_token}"},
        params={
            "query": query,
            "max_results": capped_max_results,
            "tweet.fields": "created_at,author_id,public_metrics,lang",
            "expansions": "author_id",
            "user.fields": "username,name,verified",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    users = {
        str(user.get("id")): user
        for user in (payload.get("includes", {}) or {}).get("users", [])
        if isinstance(user, dict) and user.get("id")
    }
    out: list[RawItem] = []
    for post in payload.get("data") or []:
        if not isinstance(post, dict):
            continue
        post_id = str(post.get("id") or "").strip()
        text = compact_public_snippet(str(post.get("text") or ""), max_chars=220)
        if not (post_id and text):
            continue
        user = users.get(str(post.get("author_id") or ""), {})
        username = str(user.get("username") or "i/web").strip() or "i/web"
        published = parse_iso(str(post.get("created_at") or "")) or now
        out.append(
            RawItem(
                site_id="xapi",
                site_name="X API",
                source=f"@{username}",
                title=text,
                url=f"https://x.com/{username}/status/{post_id}",
                published_at=published,
                meta={
                    "post_id": post_id,
                    "lang": post.get("lang"),
                    "public_metrics": post.get("public_metrics") or {},
                },
            )
        )
    return out


def maybe_fetch_x_api_updates(
    session: requests.Session,
    now: datetime,
) -> tuple[list[RawItem], dict[str, Any]]:
    """Fetch X when a bearer token is present and ENABLED is not turned off, then
    only if scheduled and capped. The token is the primary switch; ENABLED is an
    optional kill switch (set it to 0 to force off)."""
    status = x_api_status_base(now)
    if not status["enable_toggle"]:
        status["disabled_reason"] = "disabled_by_toggle"
        return [], status
    if not status["api_key_present"]:
        status["disabled_reason"] = "no_bearer_token"
        return [], status

    if status["effective_result_cap"] < 10:
        status["ok"] = False
        status["error"] = "x_daily_post_limit_below_api_minimum"
        return [], status

    if not x_api_should_run_now(now):
        status["skipped"] = True
        status["skip_reason"] = "outside_x_api_daily_window"
        return [], status

    bearer_token = str(os.environ.get("X_BEARER_TOKEN") or os.environ.get("X_API_BEARER_TOKEN") or "").strip()

    query = str(os.environ.get("X_API_QUERY") or X_API_DEFAULT_QUERY).strip()
    base_url = str(os.environ.get("X_API_BASE_URL") or X_API_BASE_DEFAULT).strip()
    try:
        items = fetch_x_api_recent_search(
            session,
            bearer_token=bearer_token,
            query=query,
            now=now,
            max_results=int(status["effective_result_cap"]),
            base_url=base_url,
        )
        status["ok"] = True
        status["item_count"] = len(items)
        status["estimated_cost_usd"] = round(len(items) * X_API_POST_READ_COST_USD, 4)
        return items, status
    except Exception as exc:
        status["ok"] = False
        status["error"] = type(exc).__name__
        return [], status


def socialdata_should_run_now(now: datetime, paid_source_state: dict[str, Any] | None = None) -> tuple[bool, str | None]:
    """Gate paid SocialData reads so a 30-minute cron does not spend every run."""
    return paid_source_run_gate("SOCIALDATA", "socialdata", now, paid_source_state)


def socialdata_status_base(now: datetime, paid_source_state: dict[str, Any] | None = None) -> dict[str, Any]:
    daily_tweet_limit = max(0, env_int("SOCIALDATA_DAILY_TWEET_LIMIT", SOCIALDATA_DEFAULT_MAX_RESULTS))
    max_results = max(1, min(env_int("SOCIALDATA_MAX_RESULTS", SOCIALDATA_DEFAULT_MAX_RESULTS), 100))
    effective_cap = min(max_results, daily_tweet_limit) if daily_tweet_limit else 0
    state_entry = paid_source_state_entry(paid_source_state, "socialdata")
    enable_toggle = env_flag_default("SOCIALDATA_ENABLED", True)
    api_key_present = bool(str(os.environ.get("SOCIALDATA_API_KEY") or "").strip())
    # The curated KOL list is a SECOND paid path on top of the keyword search,
    # so the per-run cost ceiling must include it (search cap + list cap).
    list_id = str(os.environ.get("SOCIALDATA_LIST_ID") or SOCIALDATA_LIST_ID_DEFAULT).strip()
    list_enabled = bool(list_id) and env_flag_default("SOCIALDATA_LIST_ENABLED", True)
    list_cap = max(0, min(env_int("SOCIALDATA_LIST_MAX_RESULTS", SOCIALDATA_LIST_DEFAULT_MAX_RESULTS), 200)) if list_enabled else 0
    combined_cap = effective_cap + list_cap
    return {
        "enabled": enable_toggle and api_key_present,
        "enable_toggle": enable_toggle,
        "api_key_present": api_key_present,
        "ok": None,
        "item_count": 0,
        "privacy": "public_posts_metadata_only",
        "published_by_default": False,
        "unit_cost_usd_per_tweet_read": SOCIALDATA_TWEET_READ_COST_USD,
        "daily_tweet_limit": daily_tweet_limit,
        "max_results_per_run": max_results,
        "effective_result_cap": effective_cap,
        "search_result_cap": effective_cap,
        "list_result_cap": list_cap,
        "combined_result_cap": combined_cap,
        "recency_days": SOCIALDATA_RECENCY_DAYS,
        "estimated_max_cost_usd_per_run": round(combined_cap * SOCIALDATA_TWEET_READ_COST_USD, 4),
        "run_interval_hours": paid_source_interval_hours("SOCIALDATA"),
        "run_utc_hour": max(0, min(env_int("SOCIALDATA_RUN_UTC_HOUR", 0), 23)),
        "run_utc_minute_max": max(0, min(env_int("SOCIALDATA_RUN_UTC_MINUTE_MAX", 10), 59)),
        "last_run_at": state_entry.get("last_run_at"),
        "last_success_at": state_entry.get("last_success_at"),
        "generated_date_utc": now.astimezone(UTC).date().isoformat(),
    }


def fetch_socialdata_search(
    session: requests.Session,
    api_key: str,
    query: str,
    now: datetime,
    max_results: int,
    search_type: str = "Latest",
    base_url: str = SOCIALDATA_API_BASE_DEFAULT,
) -> tuple[list[RawItem], dict[str, Any]]:
    """Fetch public X search results through SocialData; no writes and no private data."""
    query = re.sub(r"\s+", " ", (query or SOCIALDATA_DEFAULT_QUERY).strip())
    if len(query) > SOCIALDATA_MAX_QUERY_CHARS:
        raise ValueError("socialdata_query_too_long")
    capped_max_results = max(1, min(int(max_results or SOCIALDATA_DEFAULT_MAX_RESULTS), 100))
    effective_search_type = search_type if search_type in {"Latest", "Top"} else "Latest"
    out: list[RawItem] = []
    raw_tweet_count = 0
    response_top_level_keys: list[str] = []
    page_count = 0
    cursor = ""
    seen_cursors: set[str] = set()
    seen_tweet_ids: set[str] = set()
    pagination_error: str | None = None
    while len(out) < capped_max_results:
        params = {
            "query": query,
            "type": effective_search_type,
        }
        if cursor:
            params["cursor"] = cursor
        try:
            response = session.get(
                f"{(base_url or SOCIALDATA_API_BASE_DEFAULT).rstrip('/')}/twitter/search",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
                params=params,
                timeout=30,
            )
            response.raise_for_status()
        except Exception as exc:
            if page_count == 0:
                raise
            pagination_error = type(exc).__name__
            break

        payload = response.json()
        page_count += 1
        if isinstance(payload, dict) and not response_top_level_keys:
            response_top_level_keys = sorted(payload.keys())[:12]
        tweets = payload.get("tweets") if isinstance(payload, dict) else []
        raw_tweet_count += len(tweets) if isinstance(tweets, list) else 0
        for tweet in tweets or []:
            if len(out) >= capped_max_results:
                break
            if not isinstance(tweet, dict):
                continue
            tweet_id = str(tweet.get("id_str") or tweet.get("id") or "").strip()
            text = compact_public_snippet(str(tweet.get("full_text") or tweet.get("text") or ""), max_chars=220)
            if not (tweet_id and text) or tweet_id in seen_tweet_ids:
                continue
            seen_tweet_ids.add(tweet_id)
            user = tweet.get("user") if isinstance(tweet.get("user"), dict) else {}
            username = str(user.get("screen_name") or "i/web").strip().lstrip("@") or "i/web"
            published = parse_iso(str(tweet.get("tweet_created_at") or tweet.get("created_at") or "")) or now
            out.append(
                RawItem(
                    site_id="socialdata_x",
                    site_name="SocialData X",
                    source=f"@{username}",
                    title=text,
                    url=f"https://x.com/{username}/status/{tweet_id}",
                    published_at=published,
                    meta={
                        "post_id": tweet_id,
                        "lang": tweet.get("lang"),
                        "public_metrics": {
                            "reply_count": tweet.get("reply_count"),
                            "retweet_count": tweet.get("retweet_count"),
                            "quote_count": tweet.get("quote_count"),
                            "favorite_count": tweet.get("favorite_count"),
                            "bookmark_count": tweet.get("bookmark_count"),
                            "views_count": tweet.get("views_count"),
                        },
                    },
                )
            )

        next_cursor = str(payload.get("next_cursor") or "").strip() if isinstance(payload, dict) else ""
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    diagnostics = {
        "endpoint": "/twitter/search",
        "search_type": effective_search_type,
        "query_chars": len(query),
        "response_top_level_keys": response_top_level_keys,
        "raw_tweet_count": raw_tweet_count,
        "mapped_tweet_count": len(out),
        "page_count": page_count,
        "cursor_request_count": max(0, page_count - 1),
        "reached_result_cap": len(out) >= capped_max_results,
    }
    if pagination_error:
        diagnostics["pagination_error"] = pagination_error
    if raw_tweet_count == 0:
        diagnostics["empty_reason"] = "no_tweets_returned_by_socialdata"
    elif len(out) == 0:
        diagnostics["empty_reason"] = "tweets_returned_but_none_mapped"
    return out, diagnostics


def fetch_socialdata_list_tweets(
    session: requests.Session,
    api_key: str,
    list_id: str,
    now: datetime,
    max_results: int,
    exclude_handles: set[str] | None = None,
    base_url: str = SOCIALDATA_API_BASE_DEFAULT,
    max_pages: int = SOCIALDATA_LIST_MAX_PAGES,
) -> tuple[list[RawItem], dict[str, Any]]:
    """Pull a curated X list timeline through SocialData, keeping only members'
    own AI posts. Retweets, replies, the excluded owner, and egg-avatar accounts
    are dropped so the list stays a high-signal, bot-free source. Pagination is
    hard-capped at ``max_pages`` so a heavily-filtered list can't bill without
    bound."""
    list_id = str(list_id or "").strip()
    if not list_id:
        raise ValueError("socialdata_list_id_empty")
    capped_max_results = max(1, min(int(max_results or SOCIALDATA_LIST_DEFAULT_MAX_RESULTS), 200))
    exclude = {h.strip().lstrip("@").lower() for h in (exclude_handles or set()) if h.strip()}
    out: list[RawItem] = []
    raw_tweet_count = 0
    skipped = {"retweet_or_reply": 0, "excluded_author": 0, "bot_like": 0, "empty": 0, "duplicate": 0}
    page_count = 0
    cursor = ""
    seen_cursors: set[str] = set()
    seen_tweet_ids: set[str] = set()
    pagination_error: str | None = None
    page_cap = max(1, int(max_pages or 1))
    hit_page_cap = False
    while len(out) < capped_max_results and page_count < page_cap:
        params: dict[str, str] = {}
        if cursor:
            params["cursor"] = cursor
        try:
            response = session.get(
                f"{(base_url or SOCIALDATA_API_BASE_DEFAULT).rstrip('/')}/twitter/list/{list_id}/tweets",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
                params=params,
                timeout=30,
            )
            response.raise_for_status()
        except Exception as exc:
            if page_count == 0:
                raise
            pagination_error = type(exc).__name__
            break

        payload = response.json()
        page_count += 1
        tweets = payload.get("tweets") if isinstance(payload, dict) else []
        raw_tweet_count += len(tweets) if isinstance(tweets, list) else 0
        for tweet in tweets or []:
            if len(out) >= capped_max_results:
                break
            if not isinstance(tweet, dict):
                continue
            tweet_type = str(tweet.get("type") or "tweet").lower()
            if tweet_type not in SOCIALDATA_LIST_ALLOWED_TYPES:
                skipped["retweet_or_reply"] += 1
                continue
            user = tweet.get("user") if isinstance(tweet.get("user"), dict) else {}
            username = str(user.get("screen_name") or "").strip().lstrip("@")
            if username.lower() in exclude:
                skipped["excluded_author"] += 1
                continue
            if user.get("default_profile_image"):
                skipped["bot_like"] += 1
                continue
            tweet_id = str(tweet.get("id_str") or tweet.get("id") or "").strip()
            text = compact_public_snippet(str(tweet.get("full_text") or tweet.get("text") or ""), max_chars=220)
            if not (tweet_id and text and username):
                skipped["empty"] += 1
                continue
            if tweet_id in seen_tweet_ids:
                skipped["duplicate"] += 1
                continue
            seen_tweet_ids.add(tweet_id)
            published = parse_iso(str(tweet.get("tweet_created_at") or tweet.get("created_at") or "")) or now
            out.append(
                RawItem(
                    site_id="socialdata_x",
                    site_name="SocialData X",
                    source=f"@{username}",
                    title=text,
                    url=f"https://x.com/{username}/status/{tweet_id}",
                    published_at=published,
                    meta={
                        "post_id": tweet_id,
                        "via": "list",
                        "list_id": list_id,
                        "tweet_type": tweet_type,
                        "lang": tweet.get("lang"),
                        "public_metrics": {
                            "reply_count": tweet.get("reply_count"),
                            "retweet_count": tweet.get("retweet_count"),
                            "quote_count": tweet.get("quote_count"),
                            "favorite_count": tweet.get("favorite_count"),
                            "bookmark_count": tweet.get("bookmark_count"),
                            "views_count": tweet.get("views_count"),
                        },
                    },
                )
            )

        next_cursor = str(payload.get("next_cursor") or "").strip() if isinstance(payload, dict) else ""
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    hit_page_cap = page_count >= page_cap and len(out) < capped_max_results
    diagnostics = {
        "endpoint": f"/twitter/list/{list_id}/tweets",
        "list_id": list_id,
        "raw_tweet_count": raw_tweet_count,
        "mapped_tweet_count": len(out),
        "page_count": page_count,
        "max_pages": page_cap,
        "hit_page_cap": hit_page_cap,
        "skipped": skipped,
        "excluded_handles": sorted(exclude),
        "reached_result_cap": len(out) >= capped_max_results,
    }
    if pagination_error:
        diagnostics["pagination_error"] = pagination_error
    return out, diagnostics


def maybe_fetch_socialdata_updates(
    session: requests.Session,
    now: datetime,
    paid_source_state: dict[str, Any] | None = None,
) -> tuple[list[RawItem], dict[str, Any]]:
    """Fetch SocialData when an API key is present and ENABLED is not turned off,
    then only if scheduled and capped. The key is the primary switch; ENABLED is
    an optional kill switch (set it to 0 to force off)."""
    status = socialdata_status_base(now, paid_source_state)
    if not status["enable_toggle"]:
        status["disabled_reason"] = "disabled_by_toggle"
        return [], status
    if not status["api_key_present"]:
        status["disabled_reason"] = "no_api_key"
        return [], status

    if status["effective_result_cap"] < 1:
        status["ok"] = False
        status["error"] = "socialdata_daily_tweet_limit_below_minimum"
        return [], status

    should_run, skip_reason = socialdata_should_run_now(now, paid_source_state)
    if not should_run:
        status["skipped"] = True
        status["skip_reason"] = skip_reason or "outside_socialdata_run_window"
        return [], status

    api_key = str(os.environ.get("SOCIALDATA_API_KEY") or "").strip()

    query = str(os.environ.get("SOCIALDATA_QUERY") or SOCIALDATA_DEFAULT_QUERY).strip()
    base_url = str(os.environ.get("SOCIALDATA_API_BASE_URL") or SOCIALDATA_API_BASE_DEFAULT).strip()
    search_type = str(os.environ.get("SOCIALDATA_SEARCH_TYPE") or "Latest").strip() or "Latest"
    list_id = str(os.environ.get("SOCIALDATA_LIST_ID") or SOCIALDATA_LIST_ID_DEFAULT).strip()
    list_enabled = bool(list_id) and str(os.environ.get("SOCIALDATA_LIST_ENABLED", "1")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    list_max_results = max(0, min(env_int("SOCIALDATA_LIST_MAX_RESULTS", SOCIALDATA_LIST_DEFAULT_MAX_RESULTS), 200))
    list_exclude = {
        handle.strip().lstrip("@").lower()
        for handle in str(os.environ.get("SOCIALDATA_LIST_EXCLUDE") or SOCIALDATA_LIST_DEFAULT_EXCLUDE).split(",")
        if handle.strip()
    }
    status["attempted"] = True

    items: list[RawItem] = []
    seen_urls: set[str] = set()
    errors: list[str] = []
    recency_cutoff = now - timedelta(days=SOCIALDATA_RECENCY_DAYS) if SOCIALDATA_RECENCY_DAYS else None
    skipped_stale = 0

    # 1) Broad keyword search: discovers new voices across en/zh.
    try:
        search_items, diagnostics = fetch_socialdata_search(
            session,
            api_key=api_key,
            query=query,
            now=now,
            max_results=int(status["effective_result_cap"]),
            search_type=search_type,
            base_url=base_url,
        )
        status["diagnostics"] = diagnostics
        for item in search_items:
            if recency_cutoff and item.published_at and item.published_at < recency_cutoff:
                skipped_stale += 1
                continue
            if item.url in seen_urls:
                continue
            seen_urls.add(item.url)
            items.append(item)
    except Exception as exc:
        errors.append(f"search:{type(exc).__name__}")

    # 2) Curated list timeline: stably tracks known KOLs by identity, bot-filtered.
    list_item_count = 0
    if list_enabled and list_max_results >= 1:
        try:
            list_items, list_diagnostics = fetch_socialdata_list_tweets(
                session,
                api_key=api_key,
                list_id=list_id,
                now=now,
                max_results=list_max_results,
                exclude_handles=list_exclude,
                base_url=base_url,
            )
            status["list_diagnostics"] = list_diagnostics
            for item in list_items:
                if recency_cutoff and item.published_at and item.published_at < recency_cutoff:
                    skipped_stale += 1
                    continue
                if item.url in seen_urls:
                    continue
                seen_urls.add(item.url)
                items.append(item)
                list_item_count += 1
        except Exception as exc:
            errors.append(f"list:{type(exc).__name__}")

    # SocialData bills per tweet READ (raw), not per kept item; the list discards
    # retweets/replies/stale posts, so raw reads exceed mapped items. Cost and the
    # ceiling in socialdata_status_base both track raw reads across BOTH paths.
    search_raw = int((status.get("diagnostics") or {}).get("raw_tweet_count") or 0)
    list_raw = int((status.get("list_diagnostics") or {}).get("raw_tweet_count") or 0)
    status["list_enabled"] = list_enabled
    status["list_item_count"] = list_item_count
    status["search_item_count"] = len(items) - list_item_count
    status["item_count"] = len(items)
    status["recency_days"] = SOCIALDATA_RECENCY_DAYS
    status["skipped_stale_count"] = skipped_stale
    status["raw_reads"] = search_raw + list_raw
    status["estimated_cost_usd"] = round((search_raw + list_raw) * SOCIALDATA_TWEET_READ_COST_USD, 4)
    if errors and not items:
        status["ok"] = False
        status["error"] = ";".join(errors)
    else:
        status["ok"] = True
        if errors:
            status["partial_error"] = ";".join(errors)
    return items, status


def tikhub_should_run_now(now: datetime, paid_source_state: dict[str, Any] | None = None) -> tuple[bool, str | None]:
    """Gate paid TikHub reads so scheduled workflows do not spend every run."""
    return paid_source_run_gate("TIKHUB", "tikhub", now, paid_source_state)


def parse_tikhub_xiaohongshu_user_profiles(raw: str | None) -> list[dict[str, str]]:
    """Parse optional Xiaohongshu profile targets without storing tracking query strings."""
    profiles: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in re.split(r"[,\n]+", str(raw or "")):
        entry = part.strip()
        if not entry:
            continue

        name = ""
        value = entry
        for sep in ("=", "|"):
            if sep in entry:
                name, value = entry.split(sep, 1)
                break

        value = value.strip()
        if value.startswith("http://") or value.startswith("https://"):
            parsed = urlparse(value)
            segments = [segment for segment in parsed.path.split("/") if segment]
            if "profile" in segments:
                idx = segments.index("profile")
                value = segments[idx + 1] if idx + 1 < len(segments) else ""
            elif segments:
                value = segments[-1]

        user_id = re.sub(r"[^A-Za-z0-9_-]", "", value.strip().split("?", 1)[0].strip("/"))
        if not user_id or user_id in seen:
            continue
        seen.add(user_id)
        profiles.append(
            {
                "name": name.strip(),
                "user_id": user_id,
                "profile_url": f"{TIKHUB_XHS_PROFILE_URL_BASE}/{user_id}",
            }
        )
    return profiles


def tikhub_status_base(now: datetime, paid_source_state: dict[str, Any] | None = None) -> dict[str, Any]:
    daily_limit = max(0, env_int("TIKHUB_DAILY_ITEM_LIMIT", TIKHUB_DEFAULT_MAX_RESULTS))
    max_results = max(1, min(env_int("TIKHUB_MAX_RESULTS", TIKHUB_DEFAULT_MAX_RESULTS), 100))
    effective_cap = min(max_results, daily_limit) if daily_limit else 0
    enable_toggle = env_flag_default("TIKHUB_ENABLED", True)
    api_key_present = bool(str(os.environ.get("TIKHUB_API_KEY") or "").strip())
    platforms = [
        part.strip().lower()
        for part in str(os.environ.get("TIKHUB_PLATFORMS") or TIKHUB_DEFAULT_PLATFORMS).split(",")
        if part.strip()
    ]
    xhs_profiles = parse_tikhub_xiaohongshu_user_profiles(os.environ.get("TIKHUB_XIAOHONGSHU_USER_IDS"))
    state_entry = paid_source_state_entry(paid_source_state, "tikhub")
    return {
        "enabled": enable_toggle and api_key_present,
        "enable_toggle": enable_toggle,
        "api_key_present": api_key_present,
        "enabled_by": "disabled_by_toggle" if not enable_toggle else ("ready" if api_key_present else "no_api_key"),
        "ok": None,
        "item_count": 0,
        "privacy": "public_social_posts_metadata_only",
        "published_by_default": False,
        "billing": "tikhub_charged_request",
        "daily_item_limit": daily_limit,
        "max_results_per_run": max_results,
        "effective_result_cap": effective_cap,
        "platforms": platforms,
        "xiaohongshu_profile_tracking": {
            "configured": bool(xhs_profiles),
            "profile_count": len(xhs_profiles),
            "adapter_supported": False,
            "mode": "keyword_search_only",
        },
        "run_interval_hours": paid_source_interval_hours("TIKHUB"),
        "run_utc_hour": max(0, min(env_int("TIKHUB_RUN_UTC_HOUR", 0), 23)),
        "run_utc_minute_max": max(0, min(env_int("TIKHUB_RUN_UTC_MINUTE_MAX", 10), 59)),
        "last_run_at": state_entry.get("last_run_at"),
        "last_success_at": state_entry.get("last_success_at"),
        "generated_date_utc": now.astimezone(UTC).date().isoformat(),
    }


def iter_nested_dicts(value: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(value, dict):
        out.append(value)
        for child in value.values():
            out.extend(iter_nested_dicts(child))
    elif isinstance(value, list):
        for child in value:
            out.extend(iter_nested_dicts(child))
    return out


def tikhub_payload_shape(payload: Any) -> dict[str, Any]:
    """Return a sanitized structural summary for debugging API schema drift."""
    dicts = iter_nested_dicts(payload)
    data = payload.get("data") if isinstance(payload, dict) else None
    data_items = data.get("items") if isinstance(data, dict) else None
    data_business = data.get("business_data") if isinstance(data, dict) else None
    sample_nodes: list[dict[str, Any]] = []
    for node in dicts:
        if len(sample_nodes) >= 3:
            break
        keys = sorted(str(key) for key in node.keys())[:16]
        if {"aweme_info", "note_card", "display_title", "desc", "title", "id", "note_id"} & set(keys):
            sample_nodes.append({"keys": keys})
    return {
        "dict_count": len(dicts),
        "data_type": type(data).__name__ if data is not None else None,
        "data_keys": sorted(data.keys())[:16] if isinstance(data, dict) else [],
        "data_items_count": len(data_items) if isinstance(data_items, list) else None,
        "data_business_count": len(data_business) if isinstance(data_business, list) else None,
        "aweme_info_count": sum(1 for node in dicts if isinstance(node.get("aweme_info"), dict)),
        "note_card_count": sum(1 for node in dicts if isinstance(node.get("note_card"), dict)),
        "sample_nodes": sample_nodes,
    }


def parse_epoch_any(value: Any, now: datetime) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip()
        if not text:
            return None
        if re.fullmatch(r"\d+(\.\d+)?", text):
            number = float(text)
        else:
            return parse_date_any(text, now)
    if number > 10_000_000_000:
        number = number / 1000
    try:
        return datetime.fromtimestamp(number, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


def is_tikhub_generic_audio_title(title: str) -> bool:
    return bool(
        re.fullmatch(
            r"@?.{1,80}(?:创作的原声|的原声|original\s+sound)",
            (title or "").strip(),
            flags=re.IGNORECASE,
        )
    )


def first_tikhub_douyin_title(aweme: dict[str, Any]) -> str:
    share_info = aweme.get("share_info") if isinstance(aweme.get("share_info"), dict) else {}
    candidates = (
        aweme.get("desc"),
        aweme.get("title"),
        aweme.get("caption"),
        share_info.get("share_desc"),
        share_info.get("share_title"),
    )
    for candidate in candidates:
        title = compact_public_snippet(str(candidate or ""), max_chars=220)
        if title and not is_tikhub_generic_audio_title(title):
            return title
    return ""


def parse_tikhub_published_at(record: dict[str, Any], now: datetime, fields: tuple[str, ...]) -> datetime | None:
    for field in fields:
        value = record.get(field)
        published = parse_epoch_any(value, now) or parse_date_any(value, now)
        if published:
            return published
    return None


def parse_xiaohongshu_note_id_published_at(note_id: str, now: datetime) -> datetime | None:
    """Infer Xiaohongshu note creation time from the timestamp prefix in note id."""
    raw = str(note_id or "").strip()
    match = re.match(r"^([0-9a-fA-F]{8})", raw)
    if not match:
        return None
    published = parse_unix_timestamp(int(match.group(1), 16))
    if not published:
        return None
    earliest_supported = datetime(2013, 1, 1, tzinfo=UTC)
    latest_supported = now.astimezone(UTC)
    if published < earliest_supported or published > latest_supported:
        return None
    return published


def is_credible_xiaohongshu_published_at(published: datetime | None, now: datetime) -> bool:
    if not published:
        return False
    return datetime(2013, 1, 1, tzinfo=UTC) <= published <= now.astimezone(UTC)


def creator_metric_count(*values: Any) -> int:
    for value in values:
        if value is None or value == "":
            continue
        try:
            return max(0, int(float(str(value).replace(",", "").strip())))
        except (TypeError, ValueError):
            continue
    return 0


def normalize_creator_metrics(platform: str, *records: dict[str, Any]) -> dict[str, int]:
    merged: dict[str, Any] = {}
    for record in records:
        if isinstance(record, dict):
            merged.update(record)
    if platform == "douyin":
        return {
            "likes": creator_metric_count(merged.get("digg_count"), merged.get("like_count")),
            "comments": creator_metric_count(merged.get("comment_count"), merged.get("comments_count")),
            "collects": creator_metric_count(merged.get("collect_count"), merged.get("collected_count")),
            "shares": creator_metric_count(merged.get("share_count"), merged.get("shared_count")),
        }
    return {
        "likes": creator_metric_count(
            merged.get("liked_count"),
            merged.get("likes_count"),
            merged.get("like_count"),
            merged.get("digg_count"),
        ),
        "comments": creator_metric_count(merged.get("comments_count"), merged.get("comment_count")),
        "collects": creator_metric_count(merged.get("collected_count"), merged.get("collect_count")),
        "shares": creator_metric_count(merged.get("shared_count"), merged.get("share_count")),
    }


def parse_tikhub_douyin_items(payload: dict[str, Any], now: datetime, keyword: str, limit: int) -> list[RawItem]:
    out: list[RawItem] = []
    seen_ids: set[str] = set()
    for node in iter_nested_dicts(payload):
        # TikHub wraps real videos in ``aweme_info``. Walking arbitrary nested
        # dictionaries without this guard also reaches ``music`` objects, whose
        # generic titles look like "@…创作的原声" and are not video titles.
        wrapped_aweme = node.get("aweme_info") if isinstance(node.get("aweme_info"), dict) else None
        aweme = wrapped_aweme or node
        if not isinstance(aweme, dict):
            continue
        post_id = str(aweme.get("aweme_id") or aweme.get("awemeId") or "").strip()
        title = first_tikhub_douyin_title(aweme)
        if not (post_id and title) or post_id in seen_ids:
            continue
        seen_ids.add(post_id)
        author = aweme.get("author") if isinstance(aweme.get("author"), dict) else {}
        source = str(author.get("nickname") or author.get("unique_id") or "Douyin Search").strip() or "Douyin Search"
        share = first_non_empty(
            aweme.get("share_url"),
            aweme.get("share_info", {}).get("share_url") if isinstance(aweme.get("share_info"), dict) else "",
            f"https://www.douyin.com/video/{post_id}",
        )
        published = parse_tikhub_published_at(
            aweme,
            now,
            (
                "create_time",
                "create_time_stamp",
                "createTime",
                "createTimeStamp",
                "created_at",
                "publish_time",
                "publishTime",
                "publish_timestamp",
                "time",
            ),
        ) or now
        statistics = aweme.get("statistics") if isinstance(aweme.get("statistics"), dict) else {}
        out.append(
            RawItem(
                site_id="tikhub_douyin",
                site_name="TikHub Douyin",
                source=source,
                title=title,
                url=str(share),
                published_at=published,
                meta={
                    "platform": "douyin",
                    "keyword": keyword,
                    "post_id": post_id,
                    "public_metrics": statistics,
                    "creator_metrics": normalize_creator_metrics("douyin", statistics),
                },
            )
        )
        if len(out) >= limit:
            break
    return out


def parse_tikhub_xiaohongshu_items(payload: dict[str, Any], now: datetime, keyword: str, limit: int) -> list[RawItem]:
    out: list[RawItem] = []
    seen_ids: set[str] = set()
    for node in iter_nested_dicts(payload):
        note = next(
            (
                node.get(key)
                for key in ("note_card", "note_info", "note", "note_data", "noteCard")
                if isinstance(node.get(key), dict)
            ),
            node,
        )
        if not isinstance(note, dict):
            continue
        note_id = str(
            note.get("note_id")
            or note.get("noteId")
            or note.get("id")
            or node.get("noteId")
            or node.get("note_id")
            or node.get("id")
            or ""
        ).strip()
        title = compact_public_snippet(
            str(
                note.get("display_title")
                or note.get("displayTitle")
                or note.get("title")
                or note.get("desc")
                or note.get("description")
                or note.get("content")
                or node.get("display_title")
                or node.get("title")
                or node.get("desc")
                or ""
            ),
            max_chars=220,
        )
        if not (note_id and title) or note_id in seen_ids:
            continue
        seen_ids.add(note_id)
        user = next(
            (
                owner
                for owner in (note.get("user"), note.get("user_info"), node.get("user"), node.get("user_info"))
                if isinstance(owner, dict)
            ),
            {},
        )
        source = str(
            user.get("nickname")
            or user.get("nick_name")
            or user.get("nickName")
            or user.get("name")
            or "Xiaohongshu Search"
        ).strip() or "Xiaohongshu Search"
        xsec_token = str(note.get("xsec_token") or node.get("xsec_token") or "").strip()
        url = first_non_empty(
            note.get("url"),
            note.get("share_url"),
            note.get("shareUrl"),
            node.get("url"),
            node.get("share_url"),
            node.get("shareUrl"),
            f"https://www.xiaohongshu.com/explore/{note_id}{'?xsec_token=' + xsec_token if xsec_token else ''}",
        )
        published = parse_tikhub_published_at(
            note,
            now,
            (
                "time",
                "create_time",
                "created_at",
                "last_update_time",
                "createTime",
                "createdAt",
                "lastUpdateTime",
                "publish_time",
                "publishTime",
            ),
        )
        if not is_credible_xiaohongshu_published_at(published, now):
            published = parse_tikhub_published_at(
                node,
                now,
                (
                    "time",
                    "create_time",
                    "created_at",
                    "last_update_time",
                    "createTime",
                    "createdAt",
                    "lastUpdateTime",
                    "publish_time",
                    "publishTime",
                ),
            )
        if not is_credible_xiaohongshu_published_at(published, now):
            published = parse_xiaohongshu_note_id_published_at(note_id, now)
        interact_info = note.get("interact_info") if isinstance(note.get("interact_info"), dict) else {}
        creator_metrics = normalize_creator_metrics("xiaohongshu", node, note, interact_info)
        out.append(
            RawItem(
                site_id="tikhub_xiaohongshu",
                site_name="TikHub Xiaohongshu",
                source=source,
                title=title,
                url=str(url),
                published_at=published,
                meta={
                    "platform": "xiaohongshu",
                    "keyword": keyword,
                    "post_id": note_id,
                    "public_metrics": interact_info or creator_metrics,
                    "creator_metrics": creator_metrics,
                },
            )
        )
        if len(out) >= limit:
            break
    return out


def tikhub_raw_item_key(item: RawItem) -> str:
    post_id = str((item.meta or {}).get("post_id") or "").strip()
    if post_id:
        return f"{item.site_id}:{post_id}"
    return f"{item.site_id}:{normalize_url(item.url)}:{item.title.strip()}"


def fetch_tikhub_search(
    session: requests.Session,
    api_key: str,
    query: str,
    now: datetime,
    max_results: int,
    platforms: list[str],
    base_url: str = TIKHUB_API_BASE_DEFAULT,
) -> tuple[list[RawItem], dict[str, Any]]:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    root = (base_url or TIKHUB_API_BASE_DEFAULT).rstrip("/")
    keywords = [part.strip() for part in query.split(",") if part.strip()]
    if not keywords:
        raise ValueError("tikhub_query_empty")
    if any(len(keyword) > TIKHUB_MAX_QUERY_CHARS for keyword in keywords):
        raise ValueError("tikhub_query_too_long")

    capped_max_results = max(1, min(int(max_results or TIKHUB_DEFAULT_MAX_RESULTS), 100))
    platform_list = []
    for platform in platforms:
        if platform in {"douyin", "xiaohongshu"} and platform not in platform_list:
            platform_list.append(platform)
    out: list[RawItem] = []
    per_platform_cap = max(1, (capped_max_results + max(len(platform_list), 1) - 1) // max(len(platform_list), 1))
    per_keyword_cap = max(1, (per_platform_cap + max(len(keywords), 1) - 1) // max(len(keywords), 1))
    diagnostics: dict[str, Any] = {
        "keywords": keywords,
        "platforms": platform_list,
        "per_keyword_cap": per_keyword_cap,
        "requests": [],
        "successful_request_count": 0,
        "request_error_count": 0,
        "recency_days": TIKHUB_RECENCY_DAYS,
        "skipped_missing_published_at_count": 0,
        "skipped_stale_count": 0,
    }
    seen_item_keys: set[str] = set()
    recency_cutoff = now - timedelta(days=TIKHUB_RECENCY_DAYS) if TIKHUB_RECENCY_DAYS else None

    def append_mapped_items(mapped: list[RawItem], surface: str, remaining: int) -> int:
        appended = 0
        for item in mapped:
            if appended >= remaining:
                break
            # Enforce the exact recency window (the API only has coarse buckets).
            if not item.published_at:
                diagnostics["skipped_missing_published_at_count"] += 1
                continue
            if recency_cutoff and item.published_at and item.published_at < recency_cutoff:
                diagnostics["skipped_stale_count"] += 1
                continue
            key = tikhub_raw_item_key(item)
            if key in seen_item_keys:
                continue
            seen_item_keys.add(key)
            item.meta["search_surface"] = surface
            out.append(item)
            appended += 1
        return appended

    def request_error_info(exc: Exception) -> dict[str, Any]:
        response = getattr(exc, "response", None)
        return {
            "error": type(exc).__name__,
            "status_code": getattr(response, "status_code", None),
        }

    for platform in platform_list:
        platform_count = 0
        for keyword in keywords:
            remaining = min(capped_max_results - len(out), per_platform_cap - platform_count, per_keyword_cap)
            if remaining <= 0:
                break
            if platform == "douyin":
                endpoint = "/api/v1/douyin/search/fetch_general_search_v2"
                request_info = {
                    "platform": platform,
                    "surface": "douyin_general_v2",
                    "endpoint": endpoint,
                    "keyword": keyword,
                }
                try:
                    response = session.post(
                        f"{root}{endpoint}",
                        headers={**headers, "Content-Type": "application/json"},
                        json={
                            "keyword": keyword,
                            "cursor": 0,
                            "sort_type": TIKHUB_DOUYIN_SORT_TYPE,
                            "publish_time": TIKHUB_DOUYIN_PUBLISH_TIME,
                            "filter_duration": "0",
                            "content_type": "0",
                            "search_id": "",
                            "backtrace": "",
                        },
                        timeout=30,
                    )
                    response.raise_for_status()
                    payload = response.json()
                    mapped = parse_tikhub_douyin_items(
                        payload,
                        now=now,
                        keyword=keyword,
                        limit=max(remaining, TIKHUB_RESPONSE_SCAN_LIMIT),
                    )
                    appended = append_mapped_items(mapped, "douyin_general_v2", remaining)
                    platform_count += appended
                    request_info.update(
                        {
                            "mapped_item_count": len(mapped),
                            "appended_item_count": appended,
                            "response_top_level_keys": sorted(payload.keys())[:12] if isinstance(payload, dict) else [],
                            "payload_shape": tikhub_payload_shape(payload),
                        }
                    )
                    diagnostics["successful_request_count"] += 1
                except Exception as exc:
                    diagnostics["request_error_count"] += 1
                    request_info.update(request_error_info(exc))
                diagnostics["requests"].append(request_info)
            else:
                # TikHub documents App V2 as the preferred Xiaohongshu API and
                # Web V3 as the next public web path; scan both because results
                # can differ between mobile and web surfaces.
                xhs_surfaces = (
                    (
                        "xiaohongshu_app_v2",
                        "/api/v1/xiaohongshu/app_v2/search_notes",
                        {
                            "keyword": keyword,
                            "page": 1,
                            "sort_type": TIKHUB_XHS_SORT,
                            "note_type": TIKHUB_XHS_NOTE_TYPE,
                            "time_filter": TIKHUB_XHS_TIME_FILTER,
                            "search_id": "",
                            "search_session_id": "",
                            "source": "explore_feed",
                            "ai_mode": 0,
                        },
                    ),
                    (
                        "xiaohongshu_web_v3",
                        "/api/v1/xiaohongshu/web_v3/fetch_search_notes",
                        {"keyword": keyword, "page": 1, "sort": TIKHUB_XHS_SORT, "note_type": 0},
                    ),
                )
                keyword_count = 0
                for surface, endpoint, params in xhs_surfaces:
                    surface_remaining = min(
                        remaining - keyword_count,
                        capped_max_results - len(out),
                        per_platform_cap - platform_count,
                    )
                    if surface_remaining <= 0:
                        break
                    request_info = {
                        "platform": platform,
                        "surface": surface,
                        "endpoint": endpoint,
                        "keyword": keyword,
                    }
                    try:
                        response = session.get(f"{root}{endpoint}", headers=headers, params=params, timeout=30)
                        response.raise_for_status()
                        payload = response.json()
                        mapped = parse_tikhub_xiaohongshu_items(
                            payload,
                            now=now,
                            keyword=keyword,
                            limit=max(surface_remaining, TIKHUB_RESPONSE_SCAN_LIMIT),
                        )
                        appended = append_mapped_items(mapped, surface, surface_remaining)
                        platform_count += appended
                        keyword_count += appended
                        request_info.update(
                            {
                                "mapped_item_count": len(mapped),
                                "appended_item_count": appended,
                                "response_top_level_keys": sorted(payload.keys())[:12] if isinstance(payload, dict) else [],
                                "payload_shape": tikhub_payload_shape(payload),
                            }
                        )
                        if surface == "xiaohongshu_app_v2" and keyword_count < remaining:
                            request_info["fallback_reason"] = (
                                "no_items_mapped_try_web_v3"
                                if not mapped
                                else "insufficient_recent_items_try_web_v3"
                            )
                        diagnostics["successful_request_count"] += 1
                    except Exception as exc:
                        diagnostics["request_error_count"] += 1
                        request_info.update(request_error_info(exc))
                    diagnostics["requests"].append(request_info)
        if len(out) >= capped_max_results:
            break
    diagnostics["mapped_item_count"] = len(out)
    if diagnostics["request_error_count"] and not diagnostics["successful_request_count"]:
        raise ValueError("tikhub_all_requests_failed")
    return out, diagnostics


def maybe_fetch_tikhub_updates(
    session: requests.Session,
    now: datetime,
    paid_source_state: dict[str, Any] | None = None,
) -> tuple[list[RawItem], dict[str, Any]]:
    """Fetch TikHub when an API key is present and ENABLED is not turned off,
    then only if scheduled and capped. The key is the primary switch; ENABLED is
    an optional kill switch (set it to 0 to force off)."""
    status = tikhub_status_base(now, paid_source_state)
    if not status["enable_toggle"]:
        status["disabled_reason"] = "disabled_by_toggle"
        return [], status
    if not status["api_key_present"]:
        status["disabled_reason"] = "no_api_key"
        return [], status

    if status["effective_result_cap"] < 1:
        status["ok"] = False
        status["error"] = "tikhub_daily_item_limit_below_minimum"
        return [], status

    should_run, skip_reason = tikhub_should_run_now(now, paid_source_state)
    if not should_run:
        status["skipped"] = True
        status["skip_reason"] = skip_reason or "outside_tikhub_run_window"
        return [], status

    api_key = str(os.environ.get("TIKHUB_API_KEY") or "").strip()

    query = str(os.environ.get("TIKHUB_QUERY") or TIKHUB_DEFAULT_QUERY).strip()
    base_url = str(os.environ.get("TIKHUB_API_BASE_URL") or TIKHUB_API_BASE_DEFAULT).strip()
    status["attempted"] = True
    try:
        items, diagnostics = fetch_tikhub_search(
            session,
            api_key=api_key,
            query=query,
            now=now,
            max_results=int(status["effective_result_cap"]),
            platforms=status["platforms"],
            base_url=base_url,
        )
        status["ok"] = True
        status["item_count"] = len(items)
        status["diagnostics"] = diagnostics
        return items, status
    except Exception as exc:
        status["ok"] = False
        status["error"] = type(exc).__name__
        return [], status


def has_mojibake_noise(text: str) -> bool:
    if not text:
        return False
    return bool(re.search(r"(Ã|Â|â€|æ·|�)", text))


def normalize_source_for_display(site_id: str, source: str, url: str) -> str:
    src = (source or "").strip()
    if not src:
        host = host_of_url(url)
        if host.startswith("www."):
            host = host[4:]
        return host or "未分区"
    if site_id == "buzzing" and src.lower() == "buzzing":
        host = host_of_url(url)
        if host.startswith("www."):
            host = host[4:]
        return host or src
    return src


def is_ai_related_record(record: dict[str, Any]) -> bool:
    if has_mojibake_noise(str(record.get("source") or "")) or has_mojibake_noise(str(record.get("title") or "")):
        return False
    return bool(score_ai_relevance(record)["is_ai_related"])


def load_title_zh_cache(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items() if str(k).strip() and str(v).strip()}
    except Exception:
        pass
    return {}


def translate_to_zh_cn(session: requests.Session, text: str) -> str | None:
    s = (text or "").strip()
    if not s:
        return None
    try:
        r = session.get(
            "https://translate.googleapis.com/translate_a/single",
            params={
                "client": "gtx",
                "sl": "auto",
                "tl": "zh-CN",
                "dt": "t",
                "q": s,
            },
            allow_redirects=False,
            timeout=12,
        )
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or not payload:
            return None
        segs = payload[0]
        if not isinstance(segs, list):
            return None
        translated = "".join(str(seg[0]) for seg in segs if isinstance(seg, list) and seg and seg[0])
        translated = translated.strip()
        if translated and translated != s:
            return translated
    except Exception:
        return None
    return None


def add_bilingual_fields(
    items_ai: list[dict[str, Any]],
    items_all: list[dict[str, Any]],
    session: requests.Session,
    cache: dict[str, str],
    max_new_translations: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    zh_by_url: dict[str, str] = {}
    for it in items_all:
        title = str(it.get("title") or "").strip()
        url = normalize_url(str(it.get("url") or ""))
        if title and url and has_cjk(title):
            zh_by_url[url] = title

    translated_now = 0
    translation_deadline = time.monotonic() + 30

    def enrich(item: dict[str, Any], allow_translate: bool) -> dict[str, Any]:
        nonlocal translated_now
        out = dict(item)
        title = str(out.get("title") or "").strip()
        url = normalize_url(str(out.get("url") or ""))

        out["title_original"] = title
        out["title_en"] = None
        out["title_zh"] = None
        out["title_bilingual"] = title

        if has_cjk(title):
            out["title_zh"] = title
            return out

        if not is_mostly_english(title) and title not in cache:
            return out

        out["title_en"] = title

        # A general homepage URL can refer to multiple distinct headlines.
        zh_title = cache.get(title) or (None if _PUBLIC_MODE else zh_by_url.get(url))
        if (not zh_title and allow_translate and translated_now < max_new_translations
                and time.monotonic() < translation_deadline):
            # Failed translations also consume the attempt budget.
            translated_now += 1
            tr = translate_to_zh_cn(session, title)
            if tr and has_cjk(tr):
                zh_title = tr
                cache[title] = tr

        if zh_title:
            out["title_zh"] = zh_title
            out["title_bilingual"] = f"{zh_title} / {title}"
        return out

    ai_out = [enrich(it, allow_translate=True) for it in items_ai]
    all_out = [enrich(it, allow_translate=False) for it in items_all]
    return ai_out, all_out, cache


def dedupe_items_by_title_url(items: list[dict[str, Any]], random_pick: bool = True) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        site_id = str(item.get("site_id") or "").strip().lower()
        title = str(item.get("title_original") or item.get("title") or "").strip().lower()
        url = normalize_url(str(item.get("url") or ""))
        if site_id == "aihubtoday":
            key = f"url::{url}"
        else:
            key = f"{title}||{url}"
        groups.setdefault(key, []).append(item)

    out: list[dict[str, Any]] = []
    for values in groups.values():
        if random_pick:
            out.append(random.choice(values))
        else:
            chosen = min(values, key=source_tier_sort_key)
            out.append(chosen)

    out.sort(key=source_tier_sort_key)
    return out


def suppress_near_duplicate_items(
    items: list[dict[str, Any]],
    window_hours: float = 6.0,
    similarity_threshold: float = 0.9,
) -> list[dict[str, Any]]:
    """Collapse near-identical items from the same site (rewritten syndication,
    e.g. "推出法案" vs "推出立法") that exact title||url dedup cannot catch.
    Keeps the more authoritative copy (tier, then ai_score, then earliest)."""

    def quality(item: dict[str, Any]) -> tuple:
        tier_rank = item.get("source_tier_rank")
        try:
            tier_rank = int(tier_rank)
        except Exception:
            tier_rank = 99
        try:
            score = float(item.get("ai_score") or 0)
        except Exception:
            score = 0.0
        ts = event_time(item) or datetime.max.replace(tzinfo=UTC)
        return (-tier_rank, score, -ts.timestamp())

    by_site: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        by_site.setdefault(str(item.get("site_id") or ""), []).append(item)

    dropped_ids: set[str] = set()
    for site_items in by_site.values():
        ordered = sorted(site_items, key=lambda x: event_time(x) or datetime.min.replace(tzinfo=UTC))
        kept: list[tuple[dict[str, Any], str, set[str], datetime | None]] = []
        for item in ordered:
            title = normalized_story_title(item)
            tokens = title_tokens(title)
            ts = event_time(item)
            if not title_is_mergeable(title):
                kept.append((item, title, tokens, ts))
                continue
            duplicate_of = None
            for kept_entry in reversed(kept[-60:]):
                other, other_title, other_tokens, other_ts = kept_entry
                if ts and other_ts and abs((ts - other_ts).total_seconds()) / 3600 > window_hours:
                    continue
                if not tokens or not other_tokens:
                    continue
                jaccard = len(tokens & other_tokens) / len(tokens | other_tokens)
                if jaccard < 0.5:
                    continue
                if title_similarity(title, other_title) >= similarity_threshold and story_titles_can_merge(title, other_title):
                    duplicate_of = kept_entry
                    break
            if duplicate_of is None:
                kept.append((item, title, tokens, ts))
                continue
            other = duplicate_of[0]
            if quality(item) > quality(other):
                dropped_ids.add(str(other.get("id") or id(other)))
                kept[kept.index(duplicate_of)] = (item, title, tokens, ts)
            else:
                dropped_ids.add(str(item.get("id") or id(item)))

    return [item for item in items if str(item.get("id") or id(item)) not in dropped_ids]


def canonical_story_url(raw_url: str) -> str:
    normalized = normalize_url(raw_url)
    try:
        parsed = urlparse(normalized)
    except Exception:
        return normalized
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    if query_pairs:
        identity_keys = {"id", "item", "p"}
        kept = [(k, v) for k, v in query_pairs if k.lower() in identity_keys]
        parsed = parsed._replace(query=urlencode(kept, doseq=True))
    return urlunparse(parsed).rstrip("/")


def title_tokens(title: str) -> set[str]:
    compact = re.sub(r"https?://\S+", " ", str(title or "").lower())
    tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]{2,}", compact)
    return {tok for tok in tokens if tok not in TITLE_STOPWORDS and len(tok) >= 2}


def normalized_story_title(item: dict[str, Any]) -> str:
    title = str(item.get("title_original") or item.get("title") or "").strip().lower()
    if item.get("title_bilingual"):
        title = re.sub(r"\s*/\s*.+$", "", title)
    return re.sub(r"\s+", " ", title)


def title_is_mergeable(title: str) -> bool:
    tokens = title_tokens(title)
    return len(tokens) >= 4 and len(str(title or "").strip()) >= 18


def title_similarity(a: str, b: str) -> float:
    ta = title_tokens(a)
    tb = title_tokens(b)
    if not ta or not tb:
        return 0.0
    jaccard = len(ta & tb) / len(ta | tb)
    sequence = SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return round(max(sequence, (sequence * 0.6) + (jaccard * 0.4)), 4)


def title_entities(title: str) -> tuple[set[str], set[str]]:
    lower = str(title or "").lower()
    vendors = {canonical for alias, canonical in VENDOR_ALIASES.items() if alias in lower}
    models = {re.sub(r"\s+", "-", match.group(1).lower()) for match in MODEL_RE.finditer(lower)}
    return vendors, models


def story_titles_can_merge(a: str, b: str) -> bool:
    vendors_a, models_a = title_entities(a)
    vendors_b, models_b = title_entities(b)
    if vendors_a and vendors_b and vendors_a.isdisjoint(vendors_b):
        return False
    if models_a and models_b and models_a.isdisjoint(models_b):
        return False
    return True


def recency_score(record: dict[str, Any], now: datetime, window_hours: int) -> float:
    ts = event_time(record)
    if not ts:
        return 0.0
    age_hours = max(0.0, (now - ts).total_seconds() / 3600)
    return max(0.0, min(1.0, (float(window_hours) - age_hours) / max(1.0, float(window_hours))))


def headline_freshness_score(record: dict[str, Any], now: datetime, half_life_hours: float = 48.0) -> float:
    ts = event_time(record)
    if not ts:
        return 0.0
    age_hours = max(0.0, (now - ts).total_seconds() / 3600)
    return max(0.0, min(1.0, 0.5 ** (age_hours / max(1.0, half_life_hours))))


def ai_relevance_score(record: dict[str, Any]) -> float:
    value = record.get("ai_relevance_score")
    if value is None:
        value = record.get("ai_score")
    if value is None and isinstance(record.get("ai_relevance"), dict):
        value = record["ai_relevance"].get("score")
    try:
        return max(0.0, min(1.0, float(value)))
    except Exception:
        return 1.0 if record.get("ai_is_related") else 0.0


def add_creator_ranking_fields(record: dict[str, Any], now: datetime) -> dict[str, Any]:
    out = dict(record)
    metrics = record.get("creator_metrics") if isinstance(record.get("creator_metrics"), dict) else {}
    likes = creator_metric_count(metrics.get("likes"))
    comments = creator_metric_count(metrics.get("comments"))
    collects = creator_metric_count(metrics.get("collects"))
    shares = creator_metric_count(metrics.get("shares"))
    weighted_engagement = likes + (comments * 2.0) + (collects * 1.5) + (shares * 2.0)

    # Xiaohongshu engagement is smaller in absolute terms than Douyin, so use
    # separate fixed log scales instead of pretending raw counts are comparable.
    scale = 22.0 if str(record.get("site_id") or "") == "tikhub_xiaohongshu" else 20.0
    heat_score = min(100.0, scale * math.log10(1.0 + weighted_engagement))
    published = event_time(record)
    age_hours = (now - published).total_seconds() / 3600 if published else float("inf")
    freshness_bonus = CREATOR_FRESHNESS_BONUS_POINTS if 0 <= age_hours <= CREATOR_FRESHNESS_BONUS_HOURS else 0.0
    hot_score = min(100.0, (heat_score * 0.85) + freshness_bonus)

    out["creator_metrics"] = {
        "likes": likes,
        "comments": comments,
        "collects": collects,
        "shares": shares,
    }
    out["creator_engagement_total"] = round(weighted_engagement, 1)
    out["creator_heat_score"] = round(heat_score, 1)
    out["creator_freshness_bonus"] = round(freshness_bonus, 1)
    out["creator_hot_score"] = round(hot_score, 1)
    return out


def editorial_score(record: dict[str, Any]) -> float:
    """External or internal editorial strength used by the headline ranker."""
    value = record.get("aihot_score")
    try:
        if value is not None:
            score = float(value)
            return max(0.0, min(1.0, score / 100 if score > 1 else score))
    except Exception:
        pass
    site_id = str(record.get("site_id") or "")
    if site_id == "official_ai":
        return 0.9
    if site_id == "aihot":
        return 0.78
    if record.get("ai_is_related"):
        return max(0.45, ai_relevance_score(record) * 0.72)
    return ai_relevance_score(record) * 0.6


def story_id_for_item(item: dict[str, Any]) -> str:
    url = canonical_story_url(str(item.get("url") or ""))
    title = normalized_story_title(item)
    basis = url or title or str(item.get("id") or "")
    return "story_" + hashlib.sha1(basis.encode("utf-8")).hexdigest()[:12]


def calculate_item_importance(
    item: dict[str, Any],
    now: datetime,
    window_hours: int,
    duplicate_count: int = 1,
) -> dict[str, Any]:
    tier = str(item.get("source_tier") or source_tier_for_site(str(item.get("site_id") or "")).get("source_tier"))
    source_score = SOURCE_TIER_IMPORTANCE.get(tier, SOURCE_TIER_IMPORTANCE["other"])
    relevance = ai_relevance_score(item)
    recency = headline_freshness_score(item, now)
    editorial = editorial_score(item)
    heat = min(1.0, max(0, duplicate_count - 1) / 4)
    score = (editorial * 0.3) + (source_score * 0.22) + (relevance * 0.2) + (recency * 0.18) + (heat * 0.1)
    return {
        "score": round(max(0.0, min(1.0, score)), 4),
        "breakdown": {
            "editorial": round(editorial, 4),
            "source_tier": round(source_score, 4),
            "ai_relevance": round(relevance, 4),
            "recency": round(recency, 4),
            "story_heat": round(heat, 4),
        },
    }


def story_category(score: float, primary_item: dict[str, Any], duplicate_count: int) -> str:
    tier = str(primary_item.get("source_tier") or source_tier_for_site(str(primary_item.get("site_id") or "")).get("source_tier"))
    if tier == "official":
        return "official"
    if duplicate_count >= 3:
        return "multi_source"
    if score >= 0.72:
        return "industry"
    return "watch"


def importance_label(category: str) -> str:
    return {
        "official": "官方更新",
        "multi_source": "多源热议",
        "industry": "行业动态",
        "watch": "值得关注",
    }.get(category, "值得关注")


def choose_primary_story_item(
    items: list[dict[str, Any]],
    now: datetime,
    window_hours: int,
) -> dict[str, Any]:
    def key(item: dict[str, Any]) -> tuple[int, float, float, str]:
        tier_rank = int(source_tier_for_site(str(item.get("site_id") or "")).get("source_tier_rank", 9))
        importance = calculate_item_importance(item, now, window_hours, duplicate_count=len(items))["score"]
        ts = event_time(item)
        return (tier_rank, -importance, -(ts.timestamp() if ts else 0), str(item.get("title") or ""))

    return min(items, key=key)


def story_item_link(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "title": item.get("title_bilingual") or item.get("title"),
        "url": item.get("url"),
        "source": item.get("source"),
        "source_name": item.get("site_name"),
        "site_id": item.get("site_id"),
        "published_at": item.get("published_at"),
    }


def story_reasons(primary: dict[str, Any], score: float, duplicate_count: int) -> list[str]:
    reasons: list[str] = []
    tier = source_tier_for_site(str(primary.get("site_id") or ""))
    if tier["source_tier"] == "official":
        reasons.append("official_source")
    if duplicate_count >= 2:
        reasons.append("multi_source")
    if ai_relevance_score(primary) >= 0.8:
        reasons.append("high_ai_relevance")
    if score >= 0.75:
        reasons.append("high_importance")
    if not reasons:
        reasons.append("recent_ai_signal")
    return reasons


def build_story_record(
    story_id: str,
    items: list[dict[str, Any]],
    now: datetime,
    window_hours: int,
) -> dict[str, Any]:
    sorted_items = sorted(items, key=source_tier_sort_key)
    primary = choose_primary_story_item(sorted_items, now, window_hours)
    importance = calculate_item_importance(primary, now, window_hours, duplicate_count=len(items))
    score = importance["score"]
    category = story_category(score, primary, len(items))
    times = [ts for ts in (event_time(item) for item in sorted_items) if ts]
    source_refs = [story_item_link(item) for item in sorted_items]
    source_names = sorted({str(item.get("source") or item.get("site_name") or "") for item in sorted_items if item.get("source") or item.get("site_name")})
    title = primary.get("title_bilingual") or primary.get("title")
    url = primary.get("url")
    return {
        "story_id": story_id,
        "title": title,
        "url": url,
        "primary_url": url,
        "source": primary.get("source"),
        "source_name": primary.get("site_name"),
        "sources": source_refs,
        "source_count": len(source_refs),
        "source_names": source_names,
        "items": source_refs,
        "item_count": len(sorted_items),
        "duplicate_count": len(sorted_items),
        "score": score,
        "importance": score,
        "importance_score": score,
        "importance_label": importance_label(category),
        "importance_breakdown": importance["breakdown"],
        "category": category,
        "reasons": story_reasons(primary, score, len(sorted_items)),
        "earliest_at": iso(min(times)) if times else None,
        "latest_at": iso(max(times)) if times else None,
        "primary_item": {
            "id": primary.get("id"),
            "title": title,
            "url": url,
            "source": primary.get("source"),
            "source_name": primary.get("site_name"),
        },
    }


def merge_story_items(
    items: list[dict[str, Any]],
    now: datetime,
    window_hours: int,
    title_window_hours: int = 6,
    title_threshold: float = 0.86,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    group_titles: dict[str, str] = {}
    group_times: dict[str, datetime | None] = {}
    canonical_to_story: dict[str, str] = {}
    events: list[dict[str, Any]] = []

    ordered = sorted(items, key=lambda item: event_time(item) or datetime.min.replace(tzinfo=UTC))
    for item in ordered:
        item_id = str(item.get("id") or "")
        canonical_url = canonical_story_url(str(item.get("url") or ""))
        title = normalized_story_title(item)
        item_time = event_time(item)
        story_id: str | None = None
        reason = ""
        similarity = 0.0

        if canonical_url and canonical_url in canonical_to_story:
            story_id = canonical_to_story[canonical_url]
            reason = "canonical_url"
            similarity = 1.0
        elif title_is_mergeable(title):
            for candidate_id, candidate_title in group_titles.items():
                candidate_time = group_times.get(candidate_id)
                if item_time and candidate_time:
                    delta_hours = abs((item_time - candidate_time).total_seconds()) / 3600
                    if delta_hours > title_window_hours:
                        continue
                sim = title_similarity(title, candidate_title)
                if sim >= title_threshold and story_titles_can_merge(title, candidate_title):
                    story_id = candidate_id
                    reason = "title_similarity"
                    similarity = sim
                    break

        if story_id is None:
            story_id = story_id_for_item(item)
            groups[story_id] = []
            group_titles[story_id] = title
            group_times[story_id] = item_time
            if canonical_url:
                canonical_to_story[canonical_url] = story_id
        else:
            events.append(
                {
                    "story_id": story_id,
                    "item_id": item_id,
                    "merged_into": story_id,
                    "reason": reason,
                    "similarity": round(similarity, 4),
                }
            )
            if canonical_url:
                canonical_to_story[canonical_url] = story_id

        groups.setdefault(story_id, []).append(item)

    stories = [build_story_record(story_id, group_items, now, window_hours) for story_id, group_items in groups.items()]
    stories.sort(key=lambda story: (-float(story.get("score") or 0), str(story.get("latest_at") or ""), str(story.get("title") or "")))
    return stories, events


BRIEF_SCORE_GATE = 0.72


def story_passes_brief_gate(story: dict[str, Any]) -> bool:
    """宁缺毋滥: a story earns a brief slot via multi-source confirmation or a
    strong score. Quiet days produce a short (possibly empty) brief instead of
    a padded one."""
    try:
        sources = int(story.get("source_count") or 1)
    except Exception:
        sources = 1
    try:
        score = float(story.get("score") or 0)
    except Exception:
        score = 0.0
    return sources >= 2 or score >= BRIEF_SCORE_GATE


def select_diverse_stories(
    stories: list[dict[str, Any]],
    limit: int,
    same_source_penalty: float = 0.03,
) -> list[dict[str, Any]]:
    """Greedy top-N by score with a per-source decay so one prolific source
    cannot fill the brief, plus same-cluster suppression across the whole
    window: a story whose title near-duplicates an already picked one is
    skipped, so an event reposted hours apart (outside the merge window)
    still occupies only one slot."""
    candidates = sorted(stories, key=lambda story: (-float(story.get("score") or 0), str(story.get("title") or "")))
    picked: list[dict[str, Any]] = []
    picked_titles: list[tuple[str, set[str]]] = []
    picked_per_source: dict[str, int] = {}
    remaining = list(candidates)

    def near_duplicate_of_picked(story: dict[str, Any]) -> bool:
        title = normalized_story_title(story)
        if not title_is_mergeable(title):
            return False
        tokens = title_tokens(title)
        for other_title, other_tokens in picked_titles:
            if not tokens or not other_tokens:
                continue
            if len(tokens & other_tokens) / len(tokens | other_tokens) < 0.4:
                continue
            if title_similarity(title, other_title) >= 0.86 and story_titles_can_merge(title, other_title):
                return True
        return False

    while remaining and len(picked) < limit:
        best_idx = -1
        best_eff = float("-inf")
        for idx, story in enumerate(remaining):
            source = str(story.get("source") or story.get("source_name") or "")
            eff = float(story.get("score") or 0) - same_source_penalty * picked_per_source.get(source, 0)
            if eff > best_eff:
                best_eff = eff
                best_idx = idx
        if best_idx < 0:
            break
        chosen = remaining.pop(best_idx)
        if near_duplicate_of_picked(chosen):
            continue
        source = str(chosen.get("source") or chosen.get("source_name") or "")
        picked_per_source[source] = picked_per_source.get(source, 0) + 1
        picked.append(chosen)
        picked_titles.append((normalized_story_title(chosen), title_tokens(normalized_story_title(chosen))))
    return picked


def build_daily_brief_payload(
    stories: list[dict[str, Any]],
    generated_at: str,
    window_hours: int,
    max_items: int = 20,
) -> dict[str, Any]:
    gated = [story for story in stories if story_passes_brief_gate(story)]
    items = select_diverse_stories(gated, max_items)
    return {
        "generated_at": generated_at,
        "window_hours": window_hours,
        "total_items": len(items),
        "items": items,
    }


def build_stories_payload(
    stories: list[dict[str, Any]],
    generated_at: str,
    window_hours: int,
) -> dict[str, Any]:
    return {
        "generated_at": generated_at,
        "window_hours": window_hours,
        "total_stories": len(stories),
        "stories": stories,
    }


def build_merge_log_payload(events: list[dict[str, Any]], generated_at: str) -> dict[str, Any]:
    return {
        "generated_at": generated_at,
        "merge_strategy": "url_or_title_similarity_v0_6",
        "total_events": len(events),
        "events": events,
    }


def build_creator_hot_items(
    archive: dict[str, dict[str, Any]],
    now: datetime,
    *,
    ai_only: bool,
) -> list[dict[str, Any]]:
    window_start = now - timedelta(days=CREATOR_HOT_WINDOW_DAYS)
    items: list[dict[str, Any]] = []
    for record in archive.values():
        if str(record.get("site_id") or "") not in CREATOR_SITE_IDS:
            continue
        if not isinstance(record.get("creator_metrics"), dict):
            continue
        published = event_time(record)
        if not published or published < window_start or published > now:
            continue
        normalized = dict(record)
        normalized["title"] = maybe_fix_mojibake(str(normalized.get("title") or ""))
        normalized["source"] = maybe_fix_mojibake(normalize_source_for_display(
            str(normalized.get("site_id") or ""),
            str(normalized.get("source") or ""),
            str(normalized.get("url") or ""),
        ))
        normalized = add_ai_relevance_fields(normalized)
        if ai_only and not normalized.get("ai_is_related", is_ai_related_record(normalized)):
            continue
        normalized = add_source_tier_fields(normalized)
        items.append(add_creator_ranking_fields(normalized, now))

    deduped = suppress_near_duplicate_items(dedupe_items_by_title_url(items, random_pick=False))
    deduped.sort(
        key=lambda item: (
            float(item.get("creator_hot_score") or 0),
            event_time(item) or datetime.min.replace(tzinfo=UTC),
        ),
        reverse=True,
    )
    return deduped


def build_latest_payloads(latest_payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split initial AI payload from bulky all-mode lists for lazy browser loading."""
    slim_payload = dict(latest_payload)
    all_payload = {
        "generated_at": latest_payload.get("generated_at"),
        "window_hours": latest_payload.get("window_hours"),
        "topic_filter": latest_payload.get("topic_filter"),
        "ai_relevance_threshold": latest_payload.get("ai_relevance_threshold"),
        "total_items_raw": latest_payload.get("total_items_raw"),
        "total_items_all_mode": latest_payload.get("total_items_all_mode"),
        "items_all": latest_payload.get("items_all", []),
        "items_all_raw": latest_payload.get("items_all_raw", []),
    }
    slim_payload.pop("items_all", None)
    slim_payload.pop("items_all_raw", None)
    slim_payload["all_mode_data_url"] = "data/latest-24h-all.json"
    slim_payload["stories_data_url"] = "data/stories-merged.json"
    return slim_payload, all_payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate AI news updates from multiple sources")
    parser.add_argument("--output-dir", default="data", help="Directory for output JSON files")
    parser.add_argument("--window-hours", type=int, default=24, help="24h window size")
    parser.add_argument("--archive-days", type=int, default=21, help="Keep archive for N days")
    parser.add_argument("--translate-max-new", type=int, default=80, help="Max new EN->ZH title translations per run")
    parser.add_argument("--rss-opml", default="", help="Optional OPML file path to include RSS sources")
    parser.add_argument("--rss-max-feeds", type=int, default=0, help="Optional max OPML RSS feeds to fetch (0 means all)")
    parser.add_argument("--public-site", action="store_true", help="Free public sources only; reviewed subscriptions")
    args = parser.parse_args()
    global _PUBLIC_MODE
    _PUBLIC_MODE = bool(args.public_site)
    if args.public_site:
        # Enforce the public profile even when a runner has unrelated local settings.
        for name in tuple(os.environ):
            if name.startswith(("X_API_", "AGENTMAIL_", "SOCIALDATA_", "TIKHUB_", "EMAIL_DIGEST_")) or name in (
                "X_BEARER_TOKEN", "SLOW_PROFESSOR_WECHAT_FEED_URL", "FOLLOW_OPML_B64",
                "RADAR_INBOX_ORIGIN", "RADAR_INBOX_READER",
            ):
                os.environ.pop(name, None)
        for name in ("X_API_ENABLED", "SOCIALDATA_ENABLED", "TIKHUB_ENABLED", "EMAIL_DIGEST_ENABLED"):
            os.environ[name] = "0"

    now = utc_now()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    archive_path = output_dir / "archive.json"
    latest_path = output_dir / "latest-24h.json"
    latest_all_path = output_dir / "latest-24h-all.json"
    status_path = output_dir / "source-status.json"
    daily_brief_path = output_dir / "daily-brief.json"
    stories_merged_path = output_dir / "stories-merged.json"
    merge_log_path = output_dir / "merge-log.json"
    waytoagi_path = output_dir / "waytoagi-7d.json"
    grant_policy_path = output_dir / "latest-grants-24h.json"
    slow_professor_path = output_dir / SLOW_PROFESSOR_WECHAT_DATA_FILE
    slow_professor_legacy_path = output_dir / SLOW_PROFESSOR_WECHAT_LEGACY_DATA_FILE
    github_projects_path = output_dir / "github-projects.json"
    title_cache_path = output_dir / "title-zh-cache.json"
    email_digest_path = output_dir / AGENTMAIL_DIGEST_FILE
    paid_source_state_path = output_dir / PAID_SOURCE_STATE_FILE

    archive = load_archive(archive_path)
    if args.public_site:
        if __package__:
            from .public_snapshot import public_status, allowed_public_item, public_article_url
        else:
            from public_snapshot import public_status, allowed_public_item, public_article_url
        archive = {k: row for k, row in archive.items() if allowed_public_item(
            row.get("site_id"), row.get("url"), row.get("title"), row.get("source")
        )}
    archive = {
        item_id: record
        for item_id, record in archive.items()
        if not is_legacy_invalid_slow_professor_record(record)
    }
    paid_source_state = load_paid_source_state(paid_source_state_path)

    session = create_session()
    print("[stage] core sources", flush=True)
    raw_items, statuses = collect_all(session, now)
    # The periodical has its own publication cycle. Do not rank an old issue as today's AI news.
    weekly_issues = [it for it in raw_items if it.site_id == "bestblogs"]
    raw_items = [it for it in raw_items if it.site_id != "bestblogs"]
    print("[stage] grant sources", flush=True)
    grant_policy_items, grant_policy_statuses = collect_grant_policy_sources(session, now)
    statuses.extend(grant_policy_statuses)
    print("[stage] GitHub sources", flush=True)
    github_project_candidates, github_project_statuses = collect_github_project_sources(session, now)
    statuses.extend(github_project_statuses)
    rss_feed_statuses: list[dict[str, Any]] = []
    email_digest_payload, agentmail_status = maybe_fetch_agentmail_digest(
        session,
        generated_at=iso(now),
        after=iso(now - timedelta(hours=args.window_hours)),
        window_hours=args.window_hours,
    )
    x_api_items, x_api_status = maybe_fetch_x_api_updates(session, now)
    if x_api_status.get("enabled"):
        raw_items.extend(x_api_items)
        statuses.append(
            {
                "site_id": "xapi",
                "site_name": "X API",
                "ok": bool(x_api_status.get("ok")) if x_api_status.get("ok") is not None else True,
                "item_count": int(x_api_status.get("item_count") or 0),
                "duration_ms": 0,
                "error": x_api_status.get("error"),
                "skipped": bool(x_api_status.get("skipped")),
                "skip_reason": x_api_status.get("skip_reason"),
            }
        )
    socialdata_items, socialdata_status = maybe_fetch_socialdata_updates(session, now, paid_source_state)
    update_paid_source_state(paid_source_state, "socialdata", socialdata_status, now)
    sync_paid_source_status_timestamps(socialdata_status, paid_source_state, "socialdata")
    if socialdata_status.get("enabled"):
        raw_items.extend(socialdata_items)
        statuses.append(
            {
                "site_id": "socialdata_x",
                "site_name": "SocialData X",
                "ok": bool(socialdata_status.get("ok")) if socialdata_status.get("ok") is not None else True,
                "item_count": int(socialdata_status.get("item_count") or 0),
                "duration_ms": 0,
                "error": socialdata_status.get("error"),
                "skipped": bool(socialdata_status.get("skipped")),
                "skip_reason": socialdata_status.get("skip_reason"),
            }
        )
    tikhub_items, tikhub_status = maybe_fetch_tikhub_updates(session, now, paid_source_state)
    update_paid_source_state(paid_source_state, "tikhub", tikhub_status, now)
    sync_paid_source_status_timestamps(tikhub_status, paid_source_state, "tikhub")
    if tikhub_status.get("enabled"):
        raw_items.extend(tikhub_items)
        tikhub_counts: dict[str, int] = {}
        for item in tikhub_items:
            tikhub_counts[item.site_id] = tikhub_counts.get(item.site_id, 0) + 1
        for site_id, site_name in (
            ("tikhub_douyin", "TikHub Douyin"),
            ("tikhub_xiaohongshu", "TikHub Xiaohongshu"),
        ):
            if site_id.split("_", 1)[1] not in set(tikhub_status.get("platforms") or []):
                continue
            statuses.append(
                {
                    "site_id": site_id,
                    "site_name": site_name,
                    "ok": bool(tikhub_status.get("ok")) if tikhub_status.get("ok") is not None else True,
                    "item_count": tikhub_counts.get(site_id, 0),
                    "duration_ms": 0,
                    "error": tikhub_status.get("error"),
                    "skipped": bool(tikhub_status.get("skipped")),
                    "skip_reason": tikhub_status.get("skip_reason"),
                }
            )

    print("[stage] WaytoAGI", flush=True)
    waytoagi_started = time.perf_counter()
    try:
        waytoagi_payload = fetch_waytoagi_recent_7d(session, now, WAYTOAGI_DEFAULT)
        waytoagi_items = waytoagi_updates_to_raw_items(waytoagi_payload, now)
        raw_items.extend(waytoagi_items)
        statuses.append(
            {
                "site_id": "waytoagi",
                "site_name": "WaytoAGI",
                "ok": True,
                "item_count": len(waytoagi_items),
                "duration_ms": int((time.perf_counter() - waytoagi_started) * 1000),
                "error": None,
            }
        )
    except Exception as exc:
        waytoagi_payload = {
            "generated_at": iso(now),
            "timezone": "Asia/Shanghai",
            "root_url": WAYTOAGI_DEFAULT,
            "history_url": None,
            "window_days": 7,
            "count_7d": 0,
            "updates_7d": [],
            "warning": "WaytoAGI 近7日更新抓取失败",
            "has_error": True,
            "error": str(exc),
        }
        statuses.append(
            {
                "site_id": "waytoagi",
                "site_name": "WaytoAGI",
                "ok": False,
                "item_count": 0,
                "duration_ms": int((time.perf_counter() - waytoagi_started) * 1000),
                "error": str(exc),
            }
        )

    print("[stage] OPML", flush=True)
    if args.rss_opml:
        opml_path = Path(args.rss_opml).expanduser()
        if opml_path.exists():
            rss_items, rss_summary_status, rss_feed_statuses = fetch_opml_rss(
                now,
                opml_path,
                max_feeds=max(0, int(args.rss_max_feeds)),
            )
            raw_items.extend(rss_items)
            statuses.append(rss_summary_status)
            slow_opml_statuses = [
                s for s in rss_feed_statuses
                if s.get("topic_site_id") == SLOW_PROFESSOR_WECHAT_SITE_ID
            ]
            if slow_opml_statuses:
                slow_ok = any(bool(s.get("ok")) for s in slow_opml_statuses)
                slow_count = sum(int(s.get("item_count") or 0) for s in slow_opml_statuses)
                slow_error = "; ".join(
                    str(s.get("error") or "")
                    for s in slow_opml_statuses
                    if s.get("error")
                ) or None
                slow_feed_configured = any(
                    s.get("effective_feed_url") or s.get("feed_url")
                    for s in slow_opml_statuses
                )
                for status in statuses:
                    if status.get("site_id") == SLOW_PROFESSOR_WECHAT_SITE_ID:
                        status["ok"] = slow_ok
                        status["item_count"] = slow_count
                        status["error"] = slow_error
                        status["source_mode"] = "opml_wechat_rss"
                        if slow_feed_configured:
                            status["feed_url"] = "configured"
                        break
        else:
            statuses.append(
                {
                    "site_id": "opmlrss",
                    "site_name": "OPML RSS",
                    "ok": False,
                    "item_count": 0,
                    "duration_ms": 0,
                    "error": f"OPML not found: {opml_path}",
                    "feed_count": 0,
                    "ok_feed_count": 0,
                    "failed_feed_count": 0,
                }
            )

    omitted = 0
    if args.public_site:
        for candidate in raw_items:
            candidate.url = public_article_url(candidate.url)
        safe_rows = [
            x for x in raw_items
            if x.site_id != SLOW_PROFESSOR_WECHAT_SITE_ID
            and allowed_public_item(x.site_id, x.url, x.title, x.source)
        ]
        omitted = len(raw_items) - len(safe_rows)
        raw_items = safe_rows
        print(f"[privacy] omitted {omitted} entries before deduplication", flush=True)

    seen_this_run: set[str] = set()

    for raw in raw_items:
        title = raw.title.strip()
        url = normalize_url(raw.url)
        if not title or not url:
            continue
        if not url.startswith("http") or (args.public_site and not allowed_public_item(raw.site_id, url, title, raw.source)):
            continue

        item_id = make_item_id(raw.site_id, raw.source, title, url)
        seen_this_run.add(item_id)

        existing = archive.get(item_id)
        if existing is None:
            archive[item_id] = {
                "id": item_id,
                "site_id": raw.site_id,
                "site_name": raw.site_name,
                "source": raw.source,
                "title": title,
                "url": url,
                "published_at": iso(raw.published_at),
                "first_seen_at": iso(now),
                "last_seen_at": iso(now),
            }
            apply_public_raw_meta(archive[item_id], raw)
        else:
            existing["site_id"] = raw.site_id
            existing["site_name"] = raw.site_name
            existing["source"] = raw.source
            existing["title"] = title
            existing["url"] = url
            if raw.published_at:
                # OPML RSS may fix previously wrong publish times; allow overwrite.
                if (
                    raw.site_id == "opmlrss"
                    or raw.site_id == SLOW_PROFESSOR_WECHAT_SITE_ID
                    or raw.site_id == RABBIT_PROFESSOR_WECHAT_SITE_ID
                    or raw.site_id == DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID
                    or raw.site_id == AI_WATTS_WECHAT_SITE_ID
                    or not existing.get("published_at")
                ):
                    existing["published_at"] = iso(raw.published_at)
            existing["last_seen_at"] = iso(now)
            apply_public_raw_meta(existing, raw)

    # Prune old archive
    keep_after = now - timedelta(days=args.archive_days)
    pruned: dict[str, dict[str, Any]] = {}
    for item_id, record in archive.items():
        ts = (
            parse_iso(record.get("last_seen_at"))
            or parse_iso(record.get("published_at"))
            or parse_iso(record.get("first_seen_at"))
            or now
        )
        if ts >= keep_after:
            pruned[item_id] = record
    archive = pruned

    # 24h view
    window_start = now - timedelta(hours=args.window_hours)
    latest_items_all: list[dict[str, Any]] = []
    for record in archive.values():
        if record.get("site_id") == "bestblogs":
            continue  # legacy unstructured covers remain in the archive until normal expiry
        ts = event_time(record)
        if not ts:
            continue
        if ts >= window_start:
            # A future-dated headline appears once for review, never on every subsequent day.
            if ts > now + timedelta(minutes=5) and (parse_iso(record.get("first_seen_at")) or now) < window_start:
                continue
            normalized = dict(record)
            normalized["title"] = maybe_fix_mojibake(str(normalized.get("title") or ""))
            normalized["source"] = maybe_fix_mojibake(normalize_source_for_display(
                str(normalized.get("site_id") or ""),
                str(normalized.get("source") or ""),
                str(normalized.get("url") or ""),
            ))
            if str(normalized.get("site_id") or "") == "aihubtoday" and is_hubtoday_placeholder_title(
                str(normalized.get("title") or "")
            ):
                continue
            normalized = add_ai_relevance_fields(normalized)
            normalized = add_source_tier_fields(normalized)
            latest_items_all.append(normalized)

    latest_items_all = normalize_aihubtoday_records(latest_items_all)

    latest_items_all.sort(key=lambda x: event_time(x) or datetime.min.replace(tzinfo=UTC), reverse=True)
    latest_items = [record for record in latest_items_all if record.get("ai_is_related", is_ai_related_record(record))]
    title_cache = load_title_zh_cache(title_cache_path)
    if args.public_site:
        for prev in load_json_payload(latest_path).get("items", []):
            if prev.get("title_en") and prev.get("title_zh") and has_cjk(prev["title_zh"]):
                title_cache[prev["title_en"]] = prev["title_zh"]
        # Never translate protected material or full feeds. Batch the news the reader will see.
        if __package__:
            from .news_titles import translate_public_titles
        else:
            from news_titles import translate_public_titles
        review = translate_public_titles(
            latest_items, title_cache,
            lambda text: translate_to_zh_cn(session, text),
            budget=max(0, args.translate_max_new),
        )
        print("[zh] requests={attempts} added={added} pending={remaining}".format(**review), flush=True)
    latest_items, latest_items_all, title_cache = add_bilingual_fields(
        latest_items,
        latest_items_all,
        session,
        title_cache,
        max_new_translations=0 if args.public_site else max(0, args.translate_max_new),
    )
    creator_items_ai = build_creator_hot_items(archive, now, ai_only=True)
    creator_items_all = build_creator_hot_items(archive, now, ai_only=False)
    creator_items_ai, creator_items_all, title_cache = add_bilingual_fields(
        creator_items_ai,
        creator_items_all,
        session,
        title_cache,
        max_new_translations=0,
    )
    latest_items_ai_dedup = suppress_near_duplicate_items(dedupe_items_by_title_url(latest_items, random_pick=False))
    latest_items_all_dedup = dedupe_items_by_title_url(latest_items_all, random_pick=True)
    stories, merge_events = merge_story_items(latest_items_ai_dedup, now=now, window_hours=args.window_hours)
    generated_at = iso(now)
    daily_brief_payload = build_daily_brief_payload(stories, generated_at=generated_at, window_hours=args.window_hours)
    stories_merged_payload = build_stories_payload(stories, generated_at=generated_at, window_hours=args.window_hours)
    merge_log_payload = build_merge_log_payload(merge_events, generated_at=generated_at)
    slow_professor_source_items = [
        raw for raw in raw_items if raw.site_id == SLOW_PROFESSOR_WECHAT_SITE_ID
    ]
    slow_professor_payload = build_slow_professor_payload(
        slow_professor_source_items,
        statuses,
        generated_at=generated_at,
        now=now,
        existing_payload=load_json_payload(slow_professor_path),
        approved_path=Path(os.environ["RADAR_APPROVED_PATH"]) if args.public_site and os.environ.get("RADAR_APPROVED_PATH") else None,
    )
    grant_policy_payload = build_grant_policy_payload(
        grant_policy_items,
        grant_policy_statuses,
        generated_at=generated_at,
        window_hours=args.window_hours,
        now=now,
        session=session,
        title_cache=title_cache,
        max_new_translations=max(0, args.translate_max_new),
    )
    prior_grants = load_json_payload(grant_policy_path)
    retain_meeting_history(grant_policy_payload, prior_grants, generated_at)
    if args.public_site:
        try:
            grant_policy_payload["calls"] = funding_calls.build_index(
                grant_policy_payload, prior_grants, create_session, now)
        except Exception:
            # A failed project subfeed must not stop the other columns or change its last-success date.
            print("::warning::Project notice check failed. Retaining the prior project register.")
            if prior_grants.get("calls"):
                grant_policy_payload["calls"] = prior_grants["calls"]
            grant_policy_payload["calls_held"] = True
    github_projects_payload = build_github_projects_payload(
        github_project_candidates,
        github_project_statuses,
        generated_at=generated_at,
        now=now,
        session=session,
    )

    # site stats
    site_stat: dict[str, dict[str, Any]] = {}
    raw_count_by_site: dict[str, int] = {}
    for record in latest_items_all:
        sid = record["site_id"]
        raw_count_by_site[sid] = raw_count_by_site.get(sid, 0) + 1

    site_name_by_id: dict[str, str] = {}
    for record in latest_items_all:
        site_name_by_id[record["site_id"]] = record["site_name"]
    for s in statuses:
        sid = s["site_id"]
        if sid == "bestblogs":
            continue  # Keep service health in source-status, separate from daily AI rankings.
        if sid not in site_name_by_id:
            site_name_by_id[sid] = s.get("site_name") or sid

    for record in latest_items_ai_dedup:
        sid = record["site_id"]
        if sid not in site_stat:
            site_stat[sid] = {
                "site_id": sid,
                "site_name": record["site_name"],
                "count": 0,
                "raw_count": raw_count_by_site.get(sid, 0),
            }
        site_stat[sid]["count"] += 1

    for sid, site_name in site_name_by_id.items():
        if sid in site_stat:
            continue
        site_stat[sid] = {
            "site_id": sid,
            "site_name": site_name,
            "count": 0,
            "raw_count": raw_count_by_site.get(sid, 0),
        }

    latest_payload = {
        "generated_at": generated_at,
        "window_hours": args.window_hours,
        "total_items": len(latest_items_ai_dedup),
        "total_items_ai_raw": len(latest_items),
        "total_items_raw": len(latest_items_all),
        "total_items_all_mode": len(latest_items_all_dedup),
        "topic_filter": "ai_relevance_scoring_v0_4",
        "ai_relevance_threshold": 0.65,
        "archive_total": len(archive),
        "site_count": len(site_stat),
        "source_count": len({f"{i['site_id']}::{i['source']}" for i in latest_items_ai_dedup}),
        "site_stats": sorted(site_stat.values(), key=lambda x: x["count"], reverse=True),
        "creator_window_days": CREATOR_HOT_WINDOW_DAYS,
        "creator_ranking": "engagement_85_fresh_24h_bonus_15_v1",
        "creator_items_ai": creator_items_ai,
        "creator_items_all": creator_items_all,
        "items": latest_items_ai_dedup,
        "items_ai": latest_items_ai_dedup,
        "items_all_raw": latest_items_all,
        "items_all": latest_items_all_dedup,
    }

    archive_payload = {
        "generated_at": generated_at,
        "total_items": len(archive),
        "items": sorted(
            archive.values(),
            key=lambda x: parse_iso(x.get("last_seen_at")) or datetime.min.replace(tzinfo=UTC),
            reverse=True,
        ),
    }

    empty_advanced_sources = [
        {
            "site_id": s["site_id"],
            "site_name": s.get("site_name") or s["site_id"],
            "reason": "connected_no_matching_results",
        }
        for s in statuses
        if s.get("ok")
        and int(s.get("item_count") or 0) == 0
        and str(s.get("site_id") or "") in {"xapi", "socialdata_x", "tikhub_douyin", "tikhub_xiaohongshu"}
        and not s.get("skipped")
    ]
    empty_advanced_site_ids = {item["site_id"] for item in empty_advanced_sources}

    status_payload = {
        "generated_at": generated_at,
        "sites": statuses,
        "successful_sites": sum(1 for s in statuses if s["ok"]),
        "failed_sites": [s["site_id"] for s in statuses if not s["ok"]],
        "zero_item_sites": [
            s["site_id"]
            for s in statuses
            if s.get("ok")
            and int(s.get("item_count") or 0) == 0
            and not s.get("skipped")
            and str(s.get("site_id") or "") not in empty_advanced_site_ids
        ],
        "empty_advanced_sources": empty_advanced_sources,
        "fetched_raw_items": len(raw_items),
        "items_before_topic_filter": len(latest_items_all),
        "items_in_24h": len(latest_items_ai_dedup),
        "grant_policy": {
            "enabled": True,
            "item_count": len(grant_policy_payload.get("items") or []),
            "source_total": len(grant_policy_statuses),
            "ok_sources": sum(1 for s in grant_policy_statuses if s.get("ok")),
            "failed_sources": [s.get("site_id") for s in grant_policy_statuses if not s.get("ok")],
            "candidate_sources": [
                s.get("site_id")
                for s in grant_policy_statuses
                if s.get("candidate")
            ],
            "data_url": "data/latest-grants-24h.json",
            "reference_source_count": len(GRANT_POLICY_REFERENCE_SOURCES),
            "mode": "public_topic_lane",
        },
        "slow_professor": {
            "enabled": True,
            "item_count": len(slow_professor_payload.get("items") or []),
            "recent_7d_count": int(slow_professor_payload.get("recent_7d_count") or 0),
            "historical_count": int(slow_professor_payload.get("historical_count") or 0),
            "confirmed_entry_count": len(slow_professor_payload.get("confirmed_entries") or []),
            "source_total": len(slow_professor_payload.get("sources") or []),
            "ok_sources": sum(1 for s in slow_professor_payload.get("sources") or [] if s.get("ok")),
            "candidate_sources": [
                s.get("site_id")
                for s in slow_professor_payload.get("sources") or []
                if s.get("candidate")
            ],
            "data_url": f"data/{SLOW_PROFESSOR_WECHAT_DATA_FILE}",
            "window_hours": SLOW_PROFESSOR_WECHAT_WINDOW_HOURS,
            "source_mode": slow_professor_payload.get("source_mode"),
            "retention_mode": slow_professor_payload.get("retention_mode"),
            "mode": "public_topic_lane",
        },
        "github_projects": {
            "enabled": True,
            "item_count": len(github_projects_payload.get("items") or []),
            "source_total": len(github_project_statuses),
            "ok_sources": sum(1 for s in github_project_statuses if s.get("ok")),
            "failed_sources": [s.get("site_id") for s in github_project_statuses if not s.get("ok")],
            "candidate_sources": [
                s.get("site_id")
                for s in github_project_statuses
                if s.get("candidate")
            ],
            "data_url": "data/github-projects.json",
            "ranking": github_projects_payload.get("ranking"),
            "mode": "public_topic_lane",
        },
        "rss_opml": {
            "enabled": bool(args.rss_opml),
            "path": "configured" if args.rss_opml else None,
            "feed_total": len(rss_feed_statuses),
            "effective_feed_total": sum(1 for s in rss_feed_statuses if not s.get("skipped")),
            "ok_feeds": sum(1 for s in rss_feed_statuses if s["ok"] and not s.get("skipped")),
            "failed_feeds": [s.get("effective_feed_url") or s["feed_url"] for s in rss_feed_statuses if not s["ok"]],
            "zero_item_feeds": [
                s.get("effective_feed_url") or s["feed_url"]
                for s in rss_feed_statuses
                if s["ok"] and not s.get("skipped") and int(s.get("item_count") or 0) == 0
            ],
            "skipped_feeds": [
                {"feed_url": s["feed_url"], "reason": s.get("skip_reason")}
                for s in rss_feed_statuses
                if s.get("skipped")
            ],
            "replaced_feeds": [
                {"from": s["feed_url"], "to": s.get("effective_feed_url")}
                for s in rss_feed_statuses
                if s.get("replaced") and s.get("effective_feed_url")
            ],
            "feeds": rss_feed_statuses,
        },
        "agentmail": agentmail_status,
        "x_api": x_api_status,
        "socialdata": socialdata_status,
        "tikhub": tikhub_status,
    }

    if args.public_site:
        status_payload["omitted_items"] = omitted
        status_payload = public_status(status_payload, load_json_payload(status_path))
    print("[stage] write snapshots", flush=True)
    write_bestblogs_weekly(output_dir / BESTBLOGS_FILE, weekly_issues, now)
    latest_payload, latest_all_payload = build_latest_payloads(latest_payload)

    latest_path.write_text(json.dumps(sanitize_public_payload(latest_payload), ensure_ascii=False, indent=2), encoding="utf-8")
    latest_all_path.write_text(json.dumps(sanitize_public_payload(latest_all_payload), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    daily_brief_path.write_text(
        json.dumps(sanitize_public_payload(daily_brief_payload), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    stories_merged_path.write_text(
        json.dumps(sanitize_public_payload(stories_merged_payload), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    merge_log_path.write_text(
        json.dumps(sanitize_public_payload(merge_log_payload), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    archive_path.write_text(
        json.dumps(sanitize_public_payload(archive_payload), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    status_path.write_text(json.dumps(sanitize_public_payload(status_payload), ensure_ascii=False, indent=2), encoding="utf-8")
    grant_policy_path.write_text(
        json.dumps(sanitize_public_payload(grant_policy_payload), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    slow_professor_path.write_text(
        json.dumps(sanitize_public_payload(slow_professor_payload), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if slow_professor_legacy_path != slow_professor_path:
        slow_professor_legacy_path.write_text(
            json.dumps(sanitize_public_payload(slow_professor_payload), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    github_projects_path.write_text(
        json.dumps(sanitize_public_payload(github_projects_payload), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    paid_source_state_path.write_text(
        json.dumps(sanitize_public_payload(paid_source_state), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if email_digest_payload is not None:
        email_digest_path.write_text(
            json.dumps(sanitize_public_payload(email_digest_payload), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    waytoagi_path.write_text(json.dumps(sanitize_public_payload(waytoagi_payload), ensure_ascii=False, indent=2), encoding="utf-8")
    title_cache_path.write_text(json.dumps(sanitize_public_payload(title_cache), ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote: {latest_path} ({len(latest_items)} items)")
    print(f"Wrote: {latest_all_path} ({len(latest_items_all_dedup)} all-mode items)")
    print(f"Wrote: {daily_brief_path} ({daily_brief_payload.get('total_items', 0)} brief items)")
    print(f"Wrote: {stories_merged_path} ({stories_merged_payload.get('total_stories', 0)} stories)")
    print(f"Wrote: {merge_log_path} ({len(merge_events)} merge events)")
    print(f"Wrote: {archive_path} ({len(archive)} items)")
    print(f"Wrote: {status_path}")
    print(f"Wrote: {grant_policy_path} ({grant_policy_payload.get('total_items', 0)} grant policy items)")
    print(f"Wrote: {slow_professor_path} ({slow_professor_payload.get('total_items', 0)} slow professor items)")
    if slow_professor_legacy_path != slow_professor_path:
        print(f"Wrote: {slow_professor_legacy_path} (compatibility copy)")
    print(f"Wrote: {github_projects_path} ({github_projects_payload.get('total_items', 0)} GitHub project items)")
    print(f"Wrote: {paid_source_state_path}")
    if email_digest_payload is not None:
        print(f"Wrote: {email_digest_path} ({email_digest_payload.get('total_messages', 0)} email items)")
    print(f"Wrote: {waytoagi_path} ({waytoagi_payload.get('count_7d', 0)} items)")
    print(f"Wrote: {title_cache_path} ({len(title_cache)} entries)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
