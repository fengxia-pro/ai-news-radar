import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.update_news import (
    add_creator_ranking_fields,
    add_source_tier_fields,
    AI_WATTS_WECHAT_SITE_ID,
    build_agentmail_digest_payload,
    build_creator_hot_items,
    build_github_projects_payload,
    build_grant_policy_payload,
    build_latest_payloads,
    build_slow_professor_payload,
    dedupe_items_by_title_url,
    dedupe_slow_professor_records_by_url,
    DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID,
    enrich_grant_policy_journal_items,
    extract_wechat_article_meta_from_html,
    fetch_agentmail_digest,
    fetch_ai_watts_wechat,
    fetch_aihot,
    fetch_ai_hubtoday,
    fetch_digital_life_khazix_wechat,
    fetch_hacker_news_algolia,
    fetch_opml_rss,
    fetch_socialdata_list_tweets,
    fetch_tikhub_search,
    hn_algolia_keyword_score,
    is_ai_related_record,
    is_hubtoday_generic_anchor_title,
    is_hubtoday_placeholder_title,
    maybe_fetch_agentmail_digest,
    maybe_fetch_socialdata_updates,
    socialdata_status_base,
    maybe_fetch_tikhub_updates,
    maybe_fetch_x_api_updates,
    maybe_fix_mojibake,
    normalize_source_for_display,
    parse_ai_breakfast_items,
    parse_aihot_api_items,
    parse_aihot_feed_items,
    parse_curated_ai_media_feed_items,
    parse_date_any,
    parse_feed_entries_via_xml,
    parse_hn_algolia_hits,
    parse_slow_professor_wechat_feed,
    parse_tikhub_douyin_items,
    parse_tikhub_xiaohongshu_items,
    parse_tikhub_xiaohongshu_user_profiles,
    parse_anthropic_news_items,
    parse_follow_builders_items,
    parse_github_project_markdown,
    parse_grant_policy_feed_items,
    parse_grant_policy_html_items,
    parse_qstheory_policy_items,
    parse_sciencedirect_issue_items,
    parse_sciengine_current_issue_items,
    parse_xssc_dynamic_items,
    parse_xssc_notice_items,
    parse_openai_codex_changelog_items,
    redact_public_text,
    GRANT_POLICY_SOURCES,
    RABBIT_PROFESSOR_WECHAT_SITE_ID,
    SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES,
    SLOW_PROFESSOR_WECHAT_SEED_ARTICLES,
    SLOW_PROFESSOR_WECHAT_SITE_ID,
    source_tier_for_site,
    source_tier_sort_key,
    sync_paid_source_status_timestamps,
    tikhub_status_base,
    update_paid_source_state,
)


class TopicFilterTests(unittest.TestCase):
    def test_parse_github_project_markdown_extracts_redirected_repo_links(self):
        now = datetime(2026, 7, 1, 0, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "github_hellogithub",
            "site_name": "HelloGitHub",
            "source_weight": 36,
            "source_note": "中文、有趣、入门级开源项目月刊",
        }
        markdown = """
        1、[ds4](https://hellogithub.com/periodical/statistics/click?target=https://github.com/antirez/ds4)：Redis 作者写的 DeepSeek 专用推理引擎。
        2、[项目主页](https://example.com/not-github)：不是 GitHub 项目。
        """

        items = parse_github_project_markdown(
            markdown,
            source=source,
            source_url="https://github.com/521xueweihan/HelloGitHub/blob/master/content/HelloGitHub122.md",
            source_title="HelloGitHub · HelloGitHub122",
            now=now,
        )

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["repo_full_name"], "antirez/ds4")
        self.assertEqual(items[0]["repo_url"], "https://github.com/antirez/ds4")
        self.assertIn("DeepSeek", items[0]["summary"])
        self.assertGreater(items[0]["base_score"], 36)

    def test_build_github_projects_payload_ranks_with_public_repo_metadata(self):
        now = datetime(2026, 7, 1, 0, 0, tzinfo=timezone.utc)
        candidates = [
            {
                "repo_full_name": "antirez/ds4",
                "repo_url": "https://github.com/antirez/ds4",
                "mention_title": "ds4",
                "summary": "Redis 作者写的 DeepSeek 专用推理引擎。",
                "site_id": "github_hellogithub",
                "site_name": "HelloGitHub",
                "source": "HelloGitHub · HelloGitHub122",
                "source_url": "https://github.com/521xueweihan/HelloGitHub/blob/master/content/HelloGitHub122.md",
                "source_note": "中文、有趣、入门级开源项目月刊",
                "source_weight": 36,
                "first_seen_at": "2026-07-01T00:00:00Z",
                "base_score": 60,
            }
        ]

        test_case = self

        class FakeSession:
            def get(self, url, **kwargs):
                class FakeResponse:
                    status_code = 200

                    def raise_for_status(self):
                        return None

                    def json(self):
                        return {
                            "full_name": "antirez/ds4",
                            "description": "DeepSeek inference engine for local experiments",
                            "stargazers_count": 4200,
                            "forks_count": 180,
                            "subscribers_count": 80,
                            "language": "C",
                            "topics": ["deepseek", "inference"],
                            "homepage": "",
                            "updated_at": "2026-06-28T00:00:00Z",
                            "pushed_at": "2026-06-28T00:00:00Z",
                            "archived": False,
                            "disabled": False,
                        }

                test_case.assertIn("api.github.com/repos/antirez/ds4", url)
                return FakeResponse()

        payload = build_github_projects_payload(
            candidates,
            [{"site_id": "github_hellogithub", "site_name": "HelloGitHub", "ok": True, "item_count": 1}],
            generated_at="2026-07-01T00:00:00Z",
            now=now,
            session=FakeSession(),
        )

        self.assertEqual(payload["topic"], "GitHub好玩项目")
        self.assertEqual(payload["items"][0]["repo_full_name"], "antirez/ds4")
        self.assertEqual(payload["items"][0]["stars"], 4200)
        self.assertEqual(payload["items"][0]["language"], "C")
        self.assertGreater(payload["items"][0]["github_project_score"], 70)
        self.assertIn("HelloGitHub", payload["items"][0]["recommend_sources"])

    def test_grant_policy_html_parser_keeps_relevant_public_links(self):
        now = datetime(2026, 6, 30, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_nsfc",
            "site_name": "国家自然科学基金委员会",
            "source": "国自然基金官网",
            "url": "https://www.nsfc.gov.cn/",
            "source_type": "official",
            "max_items": 5,
        }
        html = """
        <html><body>
          <a href="/notice/2026-01.html">2026年度国家自然科学基金项目指南发布</a>
          <a href="/about/">机构概况</a>
        </body></html>
        """

        items = parse_grant_policy_html_items(html, source, now)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "grant_nsfc")
        self.assertIn("国家自然科学基金", items[0].title)
        self.assertEqual(items[0].meta["grant_topic"], "项目申报")

    def test_grant_policy_html_parser_reads_nsfc_slider_date(self):
        now = datetime(2026, 7, 4, 0, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_nsfc",
            "site_name": "国家自然科学基金委员会",
            "source": "国自然基金官网",
            "url": "https://www.nsfc.gov.cn/",
            "source_type": "official",
            "max_items": 5,
        }
        html = """
        <div class="lunbo">
          <div class="info-slider">
            <div class="info-container pointer">
              <a href="/p1/3381/2821/138247.html"
                 title="内蒙古自治区人民政府加入国家自然科学基金区域创新发展联合基金（第二期）协议签约仪式在呼和浩特举行"></a>
            </div>
          </div>
          <span>07-03</span>
        </div>
        """

        items = parse_grant_policy_html_items(html, source, now)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].published_at.date().isoformat(), "2026-07-02")
        self.assertIn("内蒙古自治区", items[0].title)

    def test_grant_policy_html_parser_reads_nsfc_guide_list_date(self):
        now = datetime(2026, 7, 4, 0, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_nsfc_guides",
            "site_name": "国家自然科学基金委员会",
            "source": "国自然项目指南",
            "url": "https://www.nsfc.gov.cn/p1/3381/2824/zntg.html",
            "source_type": "official",
            "max_items": 5,
        }
        html = """
        <ul class="wzy-ul">
          <li class="wzy-item">
            <div class="wzy-item-time">
              <div><a class="wzy-box-c" href="/p1/3381/2824/138178.html">国家自然科学基金湖北人形机器人联合基金重大专项2026年项目指南</a></div>
              <span>2026-07-03</span>
            </div>
          </li>
        </ul>
        """

        items = parse_grant_policy_html_items(html, source, now)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "grant_nsfc_guides")
        self.assertEqual(items[0].published_at.date().isoformat(), "2026-07-02")
        self.assertEqual(items[0].meta["grant_topic"], "项目申报")

    def test_qstheory_policy_parser_keeps_policy_articles_not_navigation(self):
        now = datetime(2026, 7, 4, 0, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_qstheory",
            "site_name": "求是网",
            "source": "求是",
            "url": "https://www.qstheory.cn/",
            "source_type": "policy",
            "max_items": 10,
        }
        html = """
        <a href="/qssp/index.htm">求是视频</a>
        <a href="https://www.qstheory.cn/20260701/9297a12c7ac44fb695522d065413abf7/c.html">向着科技强国的目标加速迈进</a>
        <a href="https://www.qstheory.cn/20260623/875940a06e44439ca0fdc61610d75d6a/c.html">把握全球技术演进态势 抢占具身智能发展先机</a>
        <a href="https://www.qstheory.cn/20260630/513feeb0897e40b2a02ec9396c0464dc/c.html">父亲对我们的影响历久弥新</a>
        """

        items = parse_qstheory_policy_items(html, source, now)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].published_at.date().isoformat(), "2026-06-30")
        self.assertIn("科技强国", items[0].title)
        self.assertEqual(items[1].meta["grant_topic"], "人工智能政策")
        self.assertNotIn("求是视频", {item.title for item in items})

    def test_xssc_parsers_extract_notices_and_meeting_dynamics(self):
        now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_xssc",
            "site_name": "香山科学会议",
            "source": "香山科学会议",
            "url": "https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/homeNew",
            "source_type": "conference",
            "max_items": 16,
            "section_max_items": 8,
        }
        notice_ts = int(datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
        dynamic_ts = int(datetime(2026, 6, 28, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

        notices = parse_xssc_notice_items(
            [
                {
                    "id": "doc-1",
                    "docName": "香山科学会议“人工智能驱动绿色低碳水处理中的关键核心问题”学术讨论会将于07月16日在北京召开",
                    "docText": "人工智能驱动绿色低碳水处理中的关键核心问题",
                    "docDate": notice_ts,
                }
            ],
            source,
            now,
        )
        dynamics = parse_xssc_dynamic_items(
            [
                {
                    "prepareSetupId": "prep-1",
                    "meetingName": "国家航空应急救援体系现代化建设的思考",
                    "meetingCode": "797",
                    "dateStart": dynamic_ts,
                    "resume": "<p>围绕航空应急救援体系、低空经济和社会治理现代化展开讨论。</p>",
                }
            ],
            source,
            now,
        )

        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0].meta["grant_topic"], "会议公告")
        self.assertIn("#/xsscNew/detailsNew/doc-1", notices[0].url)
        self.assertIn("会议公告", notices[0].meta["summary"])
        self.assertEqual(notices[0].published_at, datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc))

        self.assertEqual(len(dynamics), 1)
        self.assertEqual(dynamics[0].meta["grant_topic"], "会议动态")
        self.assertIn("第797次", dynamics[0].title)
        self.assertIn("#/xsscNew/meetingdetailsNew/prep-1/jkxq", dynamics[0].url)
        self.assertIn("会议动态", dynamics[0].meta["summary"])
        self.assertEqual(dynamics[0].published_at, datetime(2026, 6, 28, 0, 0, tzinfo=timezone.utc))

        payload = build_grant_policy_payload(
            notices + dynamics,
            [{"site_id": source["site_id"], "site_name": source["site_name"], "ok": True, "item_count": 2}],
            generated_at="2026-07-01T08:00:00Z",
            window_hours=24,
            now=now,
        )
        urls = {item["url"] for item in payload["items"]}
        self.assertIn("https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/detailsNew/doc-1", urls)
        self.assertIn("https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/meetingdetailsNew/prep-1/jkxq", urls)

    def test_grant_policy_feed_parser_supports_fundamental_research_rss(self):
        now = datetime(2026, 6, 30, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_fundamental_research",
            "site_name": "Fundamental Research",
            "source": "ScienceDirect RSS",
            "url": "https://rss.sciencedirect.com/publication/science/26673258",
            "homepage_url": "https://www.sciencedirect.com/journal/fundamental-research",
            "source_type": "journal",
            "max_items": 5,
        }
        rss = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Fundamental Research article on basic science funding</title>
            <link>https://www.sciencedirect.com/science/article/pii/S2667325826000012</link>
            <pubDate>Mon, 29 Jun 2026 00:00:00 GMT</pubDate>
            <description><![CDATA[This paper explains why basic science funding signals need clearer evidence trails.]]></description>
          </item>
        </channel></rss>
        """

        items = parse_grant_policy_feed_items(rss, source, now)
        payload = build_grant_policy_payload(
            items,
            [{"site_id": source["site_id"], "site_name": source["site_name"], "ok": True, "item_count": 1}],
            generated_at="2026-06-30T08:00:00Z",
            window_hours=24,
            now=now,
        )

        self.assertEqual(len(items), 1)
        self.assertEqual(payload["topic"], "国自然/科研政策")
        self.assertEqual(payload["items"][0]["source_tier"], "grant_policy")
        self.assertIn("basic science funding signals", payload["items"][0]["summary"])

    def test_grant_policy_journal_items_get_chinese_title_and_display_name(self):
        now = datetime(2026, 6, 30, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_fundamental_research",
            "site_name": "Fundamental Research",
            "source": "ScienceDirect RSS",
            "url": "https://rss.sciencedirect.com/publication/science/26673258",
            "homepage_url": "https://www.sciencedirect.com/journal/fundamental-research",
            "source_type": "journal",
            "max_items": 5,
        }
        rss = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Lattice Matching Theory in Advanced Batteries</title>
            <link>https://www.sciencedirect.com/science/article/pii/S2667325826004723</link>
            <pubDate>Mon, 29 Jun 2026 00:00:00 GMT</pubDate>
          </item>
        </channel></rss>
        """

        items = parse_grant_policy_feed_items(rss, source, now)
        with patch("scripts.update_news.translate_to_zh_cn", return_value="先进电池中的晶格匹配理论"):
            payload = build_grant_policy_payload(
                items,
                [{"site_id": source["site_id"], "site_name": source["site_name"], "ok": True, "item_count": 1}],
                generated_at="2026-06-30T08:00:00Z",
                window_hours=24,
                now=now,
                session=object(),
                title_cache={},
                max_new_translations=1,
            )

        self.assertEqual(payload["sources"][0]["site_display_name"], "Fundamental Research（基础研究，基金委主管/主办的期刊）")
        self.assertEqual(payload["items"][0]["title_en"], "Lattice Matching Theory in Advanced Batteries")
        self.assertEqual(payload["items"][0]["title_zh"], "先进电池中的晶格匹配理论")

    def test_grant_policy_journal_items_get_chinese_summary(self):
        now = datetime(2026, 6, 30, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_fundamental_research",
            "site_name": "Fundamental Research",
            "source": "Fundamental Research 最近一期",
            "url": "https://www.sciencedirect.com/journal/fundamental-research/issues",
            "source_type": "journal",
            "max_items": 5,
        }
        issue_markdown = """
Title: Fundamental Research | Vol 6, Issue 3, Pages 1249-2014 (May 2026)

1.   select article Artificial intelligence in echocardiography: Applications and future directions

Review article Open access
Pages 1251-1262[View PDF](https://www.sciencedirect.com/science/article/pii/S2667325825001025/pdfft?md5=x&pid=1-s2.0-S2667325825001025-main.pdf)##### Abstract

Traditional ultrasound methods depend predominantly on evidence-based decision trees.
        """
        items = parse_sciencedirect_issue_items(issue_markdown, source, now)

        with patch("scripts.update_news.translate_to_zh_cn") as tr:
            tr.side_effect = ["超声心动图中的人工智能：应用与未来方向", "传统超声方法主要依赖基于证据的决策树。"]
            payload = build_grant_policy_payload(
                items,
                [{"site_id": source["site_id"], "site_name": source["site_name"], "ok": True, "item_count": 1}],
                generated_at="2026-06-30T08:00:00Z",
                window_hours=24,
                now=now,
                session=object(),
                title_cache={},
                max_new_translations=2,
            )

        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["title_zh"], "超声心动图中的人工智能：应用与未来方向")
        self.assertEqual(payload["items"][0]["summary_zh"], "传统超声方法主要依赖基于证据的决策树。")

    def test_sciengine_current_issue_parser_extracts_bnsfc_articles(self):
        now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_bnsfc",
            "site_name": "中国科学基金",
            "source": "中国科学基金",
            "url": "https://www.sciengine.com/BNSFC/home",
            "source_type": "journal",
            "max_items": 50,
        }
        payload = [
            {
                "title": "Focusing on the Targetome of Chronic Diseases to Foster New Paradigms in Innovative Drug Discovery",
                "doi": "10.3724/BNSFC-2026.04.11.0001",
                "pubYear": "2026",
                "pubMonth": "4",
                "intro": "This article discusses targetome-driven drug discovery.",
            },
            {
                "title": "Emerging Paradigms for Innovative Drug Discovery",
                "doi": "10.3724/BNSFC-2026-0002",
                "pubYear": "2026",
                "pubMonth": "4",
                "intro": "This article discusses a second paper in the current issue.",
            },
        ]

        items = parse_sciengine_current_issue_items(payload, source, now)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].site_id, "grant_bnsfc")
        self.assertIn("/doi/10.3724/BNSFC-2026.04.11.0001", items[0].url)
        self.assertIn("targetome-driven", items[0].meta["summary"])

    def test_grant_csb_source_uses_sciengine_current_issue_api(self):
        source = next(item for item in GRANT_POLICY_SOURCES if item["site_id"] == "grant_csb")

        self.assertEqual(source["kind"], "sciengine_current_issue")
        self.assertIn("/sci-open/api/v1/open/journalHome/journalDetailCurrentIssue", source["api_url"])
        self.assertIn("journalBaseId=tJmzTo54emWeubAbY", source["api_url"])
        self.assertGreaterEqual(source["max_items"], 20)

    def test_sciengine_current_issue_parser_extracts_csb_articles(self):
        now = datetime(2026, 7, 4, 0, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_csb",
            "site_name": "科学通报",
            "source": "科学通报 最近一期",
            "url": "https://www.sciengine.com/CSB/home",
            "source_type": "journal",
            "max_items": 20,
        }
        payload = [
            {
                "titleStr": "Research progress and prospect of heterosis utilization in <italic>indica</italic>-<italic>japonica</italic> rice",
                "doi": "10.1360/CSB-2026-0326",
                "pubDate": 1780329600000,
                "introStr": "This review tracks crop breeding and biological innovation.",
                "articleTypeStr": "Review",
            }
        ]

        items = parse_sciengine_current_issue_items(payload, source, now)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "grant_csb")
        self.assertEqual(
            items[0].title,
            "Research progress and prospect of heterosis utilization in indica-japonica rice",
        )
        self.assertEqual(items[0].published_at.date().isoformat(), "2026-06-01")
        self.assertIn("/doi/10.1360/CSB-2026-0326", items[0].url)
        self.assertEqual(items[0].meta["article_type"], "Review")

    def test_grant_policy_payload_keeps_unknown_publication_date_unknown(self):
        now = datetime(2026, 7, 1, 1, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_fundamental_research",
            "site_name": "Fundamental Research",
            "source": "ScienceDirect RSS",
            "url": "https://rss.sciencedirect.com/publication/science/26673258",
            "homepage_url": "https://www.sciencedirect.com/journal/fundamental-research",
            "source_type": "journal",
            "max_items": 5,
        }
        rss = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Fundamental Research article without feed date</title>
            <link>https://www.sciencedirect.com/science/article/pii/S2667325826000012</link>
          </item>
        </channel></rss>
        """

        items = parse_grant_policy_feed_items(rss, source, now)
        payload = build_grant_policy_payload(
            items,
            [{"site_id": source["site_id"], "site_name": source["site_name"], "ok": True, "item_count": 1}],
            generated_at="2026-07-01T01:00:00Z",
            window_hours=24,
            now=now,
        )

        self.assertIsNone(items[0].published_at)
        self.assertIsNone(payload["items"][0]["published_at"])
        self.assertEqual(payload["items"][0]["grant_date_status"], "unknown")
        self.assertEqual(payload["items"][0]["grant_date_label"], "日期待核")
        self.assertEqual(payload["items"][0]["first_seen_at"], "2026-07-01T01:00:00Z")

    def test_slow_professor_topic_keeps_only_recent_feed_items(self):
        now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
        atom = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>近一周文章：如何提炼国自然科学问题</title>
            <link href="https://mp.weixin.qq.com/s/recent123"/>
            <updated>2026-06-30T10:00:00+08:00</updated>
            <summary>把文献中的问题拆出来，再变成申请书里的科学问题。</summary>
          </entry>
          <entry>
            <title>一周内旧文：超过三天但仍要显示</title>
            <link href="https://mp.weixin.qq.com/s/week123"/>
            <updated>2026-06-26T10:00:00+08:00</updated>
            <summary>近一周窗口应该收录这类文章。</summary>
          </entry>
          <entry>
            <title>旧文章：不要混进近一周</title>
            <link href="https://mp.weixin.qq.com/s/old123"/>
            <updated>2026-06-20T10:00:00+08:00</updated>
            <summary>旧内容。</summary>
          </entry>
        </feed>
        """.encode("utf-8")

        items = parse_slow_professor_wechat_feed(atom, feed_url="https://example.com/wechat.atom", now=now)
        payload = build_slow_professor_payload(
            items,
            [{"site_id": SLOW_PROFESSOR_WECHAT_SITE_ID, "site_name": "微信公众号：慢教授的科研江湖", "ok": True, "item_count": len(items)}],
            generated_at="2026-07-01T08:00:00Z",
            now=now,
        )

        self.assertEqual(payload["topic"], "慢教授的科研江湖文章")
        self.assertGreaterEqual(payload["total_items"], 2)
        self.assertTrue(any("近一周文章" in item["title"] for item in payload["items"]))
        self.assertTrue(any("超过三天但仍要显示" in item["title"] for item in payload["items"]))
        self.assertTrue(any("专利事务所真正值钱的地方" in item["title"] for item in payload["items"]))
        self.assertFalse(any("不要混进近一周" in item["title"] for item in payload["items"]))
        self.assertEqual(payload["items"][0]["source_tier"], "slow_professor")
        self.assertGreaterEqual(payload["confirmed_entry_count"], 1)

    @patch("scripts.update_news.requests.get")
    def test_slow_professor_opml_feed_keeps_non_ai_non_grant_articles(self, mock_get):
        now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)

        class FakeResponse:
            content = """<?xml version="1.0" encoding="UTF-8"?>
            <feed xmlns="http://www.w3.org/2005/Atom">
              <entry>
                <title>慢教授近一周文章：聊聊科研人的时间管理</title>
                <link href="https://mp.weixin.qq.com/s/timebox123"/>
                <updated>2026-07-01T08:30:00+08:00</updated>
                <summary>这是一篇不含 AI、基金、国自然关键词的公众号文章。</summary>
              </entry>
            </feed>
            """.encode("utf-8")
            text = content.decode("utf-8")

            def raise_for_status(self):
                return None

        mock_get.return_value = FakeResponse()

        with TemporaryDirectory() as tmpdir:
            opml_path = Path(tmpdir) / "follow.opml"
            opml_path.write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
                <opml version="2.0"><body>
                  <outline text="Other" title="Other" type="atom"
                    xmlUrl="https://example.com/other.atom"
                    htmlUrl="https://example.com" />
                  <outline text="慢教授的科研江湖" title="慢教授的科研江湖" type="atom"
                    xmlUrl="http://localhost:4000/feeds/MP_WXS_3933506434.atom"
                    htmlUrl="https://mp.weixin.qq.com/s/HuCpOPa38n6bfciXS8JBpQ" />
                </body></opml>
                """,
                encoding="utf-8",
            )

            items, _, feed_statuses = fetch_opml_rss(now, opml_path, max_feeds=1)

        slow_items = [item for item in items if item.site_id == SLOW_PROFESSOR_WECHAT_SITE_ID]
        self.assertEqual(len(slow_items), 1)
        self.assertIn("时间管理", slow_items[0].title)
        self.assertTrue(any(s.get("topic_site_id") == SLOW_PROFESSOR_WECHAT_SITE_ID for s in feed_statuses))

        payload = build_slow_professor_payload(
            slow_items,
            [{
                "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "微信公众号：慢教授的科研江湖",
                "ok": True,
                "item_count": len(slow_items),
            }],
            generated_at="2026-07-01T08:00:00Z",
            now=now,
        )

        self.assertGreaterEqual(payload["total_items"], 2)
        self.assertTrue(any("时间管理" in item["title"] for item in payload["items"]))
        self.assertTrue(any("专利事务所真正值钱的地方" in item["title"] for item in payload["items"]))

    def test_slow_professor_confirmed_entries_do_not_use_scut_mirrors(self):
        serialized = "\n".join(
            f"{item.get('title', '')} {item.get('url', '')} {item.get('mirror_url', '')}"
            for item in SLOW_PROFESSOR_WECHAT_SEED_ARTICLES
        )

        self.assertNotIn("scut.edu.cn", serialized)
        self.assertNotIn("563203", serialized)
        self.assertNotIn("慢生产力", serialized)
        self.assertNotIn("固定入口", serialized)

    def test_slow_professor_user_confirmed_recent_wechat_links_are_listed(self):
        now = datetime(2026, 7, 15, 0, 0, tzinfo=timezone.utc)
        expected_urls = {
            "https://mp.weixin.qq.com/s/XgadaOQ2fVVc1wExZQnLfg",
            "https://mp.weixin.qq.com/s/WZO8sfTCxR8A7lgIGL-OrQ",
            "https://mp.weixin.qq.com/s/8LWjXFwJYGnO6_9OKZgW9A",
            "https://mp.weixin.qq.com/s/3I8eZ-dz_gQOLSiIyqfbiw",
            "https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ",
            "https://mp.weixin.qq.com/s/iWltAp671aETBDfJ6_ZL5g",
        }
        manual_urls = {item["url"] for item in SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES}

        payload = build_slow_professor_payload(
            [],
            [{
                "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "微信公众号：慢教授的科研江湖",
                "ok": True,
                "item_count": 0,
            }],
            generated_at="2026-07-15T00:00:00Z",
            now=now,
        )
        payload_items = {item["url"]: item for item in payload["items"]}

        self.assertTrue(expected_urls.issubset(manual_urls))
        self.assertTrue(expected_urls.issubset(payload_items))
        for url in expected_urls:
            self.assertEqual(payload_items[url]["source_mode"], "manual_wechat_link")
            self.assertEqual(payload_items[url]["date_status"], "user_confirmed_recent")
            self.assertTrue(payload_items[url].get("title"))
        self.assertEqual(payload_items["https://mp.weixin.qq.com/s/XgadaOQ2fVVc1wExZQnLfg"]["title"], "从选题到结题全程陪你：我把教改手册重做成了技能")
        self.assertIn("教改申报", payload_items["https://mp.weixin.qq.com/s/XgadaOQ2fVVc1wExZQnLfg"]["article_theme"])
        self.assertEqual(payload_items["https://mp.weixin.qq.com/s/WZO8sfTCxR8A7lgIGL-OrQ"]["title"], "Codex 把 5 小时限制拆了，趁现在")
        self.assertIn("额度变化", payload_items["https://mp.weixin.qq.com/s/WZO8sfTCxR8A7lgIGL-OrQ"]["article_theme"])
        self.assertEqual(payload_items["https://mp.weixin.qq.com/s/8LWjXFwJYGnO6_9OKZgW9A"]["title"], "让 Codex 记住你：科研人必须掌握的三套记忆系统")
        self.assertIn("三套记忆系统", payload_items["https://mp.weixin.qq.com/s/8LWjXFwJYGnO6_9OKZgW9A"]["article_theme"])
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/3I8eZ-dz_gQOLSiIyqfbiw"]["title"],
            "读者问，第六版顶刊SCI究竟做了哪些升级呢？",
        )
        self.assertIn("顶刊 SCI 写作手册第六版", payload_items["https://mp.weixin.qq.com/s/3I8eZ-dz_gQOLSiIyqfbiw"]["article_theme"])
        self.assertIn("Claude Code、Codex", payload_items["https://mp.weixin.qq.com/s/3I8eZ-dz_gQOLSiIyqfbiw"]["summary"])
        self.assertEqual(payload_items["https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ"]["title"], "《写作是门手艺》核心逻辑梳理")
        self.assertIn("写作是门手艺", payload_items["https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ"]["article_theme"])
        self.assertIn("Codex/Claude Code", payload_items["https://mp.weixin.qq.com/s/iWltAp671aETBDfJ6_ZL5g"]["title"])
        self.assertIn("工作流镜子", payload_items["https://mp.weixin.qq.com/s/iWltAp671aETBDfJ6_ZL5g"]["article_theme"])

        stale_payload = {
            "items": [{
                **payload_items["https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ"],
                "title": "慢教授科研江湖新文章（用户确认，标题待核验 2026-07-09-1）",
                "title_zh": "慢教授科研江湖新文章（用户确认，标题待核验 2026-07-09-1）",
                "article_theme": "",
            }]
        }
        refreshed = build_slow_professor_payload(
            [],
            [{
                "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "微信公众号：慢教授的科研江湖",
                "ok": True,
                "item_count": 0,
            }],
            generated_at="2026-07-09T08:30:00Z",
            now=now,
            existing_payload=stale_payload,
        )
        matching = [
            item
            for item in refreshed["items"]
            if item["url"] == "https://mp.weixin.qq.com/s/KvhRQ2tXFcbOjv_xGQUpyQ"
        ]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["title"], "《写作是门手艺》核心逻辑梳理")

    def test_slow_professor_july_20_to_25_articles_are_deduplicated_and_current(self):
        now = datetime(2026, 7, 25, 8, 0, tzinfo=timezone.utc)
        expected_urls = {
            "https://mp.weixin.qq.com/s/d5JUCR6p5lll6Zc6Vxklvg",
            "https://mp.weixin.qq.com/s/0H8yEYDuZepfDGSECWDsag",
            "https://mp.weixin.qq.com/s/kh3HWqAcLY7F_jGzgXCtqA",
            "https://mp.weixin.qq.com/s/pLfanzP5Zw9GLZmCbv0VJw",
            "https://mp.weixin.qq.com/s/f2MNdWHvfO6k1bE1tJ81Hw",
            "https://mp.weixin.qq.com/s/bZMlvXdAZNC5UcMXmyhtiQ",
        }
        manual_urls = [item["url"] for item in SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES]

        payload = build_slow_professor_payload(
            [],
            [],
            generated_at="2026-07-25T08:00:00Z",
            now=now,
        )
        payload_items = {item["url"]: item for item in payload["items"]}

        self.assertTrue(expected_urls.issubset(payload_items))
        self.assertEqual(manual_urls.count("https://mp.weixin.qq.com/s/pLfanzP5Zw9GLZmCbv0VJw"), 1)
        self.assertEqual(payload_items["https://mp.weixin.qq.com/s/d5JUCR6p5lll6Zc6Vxklvg"]["title"], "硕士博士大论文修改技能V1.1，请查收哈")
        self.assertIn("付费文章的公开预览", payload_items["https://mp.weixin.qq.com/s/d5JUCR6p5lll6Zc6Vxklvg"]["summary"])
        self.assertIn("find-skills", payload_items["https://mp.weixin.qq.com/s/0H8yEYDuZepfDGSECWDsag"]["article_theme"])
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/kh3HWqAcLY7F_jGzgXCtqA"]["title"],
            '一个社科老师讲"故事化"，理工科人要不要听？——慢老师读《写作是门手艺》小感',
        )
        self.assertIn("七类交付物", payload_items["https://mp.weixin.qq.com/s/pLfanzP5Zw9GLZmCbv0VJw"]["summary"])
        self.assertIn("C→P→S→W", payload_items["https://mp.weixin.qq.com/s/bZMlvXdAZNC5UcMXmyhtiQ"]["article_theme"])
        for url in expected_urls:
            self.assertTrue(payload_items[url]["is_recent_7d"])
            self.assertEqual(payload_items[url]["source_mode"], "manual_wechat_link")
            self.assertEqual(payload_items[url]["date_status"], "user_confirmed_recent")

    def test_slow_professor_august_5_to_28_articles_are_listed_with_verified_metadata(self):
        now = datetime(2026, 8, 28, 8, 0, tzinfo=timezone.utc)
        expected = {
            "https://mp.weixin.qq.com/s/0uQVAg-NdX85-9uAIBYSdA": "国自然放榜后，我想说几句实话",
            "https://mp.weixin.qq.com/s/uKhmZOUyO6wPWBs38ptUXg": "开学季，关于国自然和文献的几句碎碎念",
            "https://mp.weixin.qq.com/s/y5rXCcMuJsw2ZP-i7yw7vQ": "国自然最核心的ABC",
            "https://mp.weixin.qq.com/s/ULEYFlMEaH3K1vbJ88vKUA": "国自然结果前夕，我们聊点别的",
            "https://mp.weixin.qq.com/s/Q2YT4fqDLJ0Y_1rgvb-dSA": "她今年没再搜国自然的邪修",
            "https://mp.weixin.qq.com/s/15vcMF0yAlE_KglWdX2L8Q": "关键词学习法技能深度解读《国家自然科学基金项目申请攻略（第2版）》",
            "https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ": "SCI大综述更新V4-20260816",
            "https://mp.weixin.qq.com/s/CFY_am3Fl0GaJizfDr60wg": "智能体助力科研课程的卡片版本",
            "https://mp.weixin.qq.com/s/aXCLWhYMMDdrrbhhc13oZg": "六个字，把我准备这门课的心情说完了",
            "https://mp.weixin.qq.com/s/NxMwFPWGczG2Paj-6xafMg": "18.5小时112节，完整《暑期智能体助力科研》课程表放出来了",
            "https://mp.weixin.qq.com/s/0eUdK5RsvDAUrcc2q11-YQ": "《暑期智能体助力科研》课程如何学习呢？",
            "https://mp.weixin.qq.com/s/Ef-6FVsDsNJMxY76yQ8ClQ": "这门在脑子里盘旋了三个月的智能体助力科研的课，终于录完了",
            "https://mp.weixin.qq.com/s/vPy_ROOrBtHM0YrEN9MHnQ": "写在看完《AI领导力》的这一天",
            "https://mp.weixin.qq.com/s/9oMn0A9o1PppOnkcNVI9Jg": "看书发现一个好方法，怎样把它做成自己的 Skill呢？",
            "https://mp.weixin.qq.com/s/19KZ6tMxERoUbzoyN33kQg": "同一个顶刊 SCI 项目开了很多对话，怎样让 Codex 不重头来？",
            "https://mp.weixin.qq.com/s/P8w2K70s2qCeD27b2_01hA": "和智能体沟通时，如何调用思维模型？《AI领导力》读书笔记",
            "https://mp.weixin.qq.com/s/E5NTz_XqV64EcucZlll1pQ": "好科学问题，往往长在我们扎根的地方",
        }
        manual_urls = [item["url"] for item in SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES]

        payload = build_slow_professor_payload(
            [],
            [],
            generated_at="2026-08-28T08:00:00Z",
            now=now,
        )
        payload_items = {item["url"]: item for item in payload["items"]}

        self.assertTrue(set(expected).issubset(payload_items))
        self.assertEqual(len(manual_urls), len(set(manual_urls)))
        for url, title in expected.items():
            self.assertEqual(payload_items[url]["title"], title)
            self.assertEqual(payload_items[url]["source_mode"], "manual_wechat_link")
            self.assertEqual(payload_items[url]["date_status"], "user_confirmed_article")
            self.assertTrue(payload_items[url]["summary"])
            self.assertTrue(payload_items[url]["article_theme"])
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/0uQVAg-NdX85-9uAIBYSdA"]["published_at"],
            "2026-08-27T23:16:26Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/uKhmZOUyO6wPWBs38ptUXg"]["published_at"],
            "2026-08-25T23:09:55Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/y5rXCcMuJsw2ZP-i7yw7vQ"]["published_at"],
            "2026-08-23T21:30:00Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/ULEYFlMEaH3K1vbJ88vKUA"]["published_at"],
            "2026-08-21T21:30:00Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/Q2YT4fqDLJ0Y_1rgvb-dSA"]["published_at"],
            "2026-08-20T00:08:13Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/15vcMF0yAlE_KglWdX2L8Q"]["published_at"],
            "2026-08-18T04:04:06Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ"]["published_at"],
            "2026-08-16T21:30:00Z",
        )
        self.assertEqual(
            payload_items["https://mp.weixin.qq.com/s/CFY_am3Fl0GaJizfDr60wg"]["published_at"],
            "2026-08-15T21:30:00Z",
        )
        self.assertIn(
            "上限更取决于选题",
            payload_items["https://mp.weixin.qq.com/s/0uQVAg-NdX85-9uAIBYSdA"]["summary"],
        )
        self.assertIn(
            "从“点”读成“线”",
            payload_items["https://mp.weixin.qq.com/s/uKhmZOUyO6wPWBs38ptUXg"]["article_theme"],
        )
        self.assertIn(
            "A 是自己扎根的特色",
            payload_items["https://mp.weixin.qq.com/s/y5rXCcMuJsw2ZP-i7yw7vQ"]["summary"],
        )
        self.assertIn(
            "值得再押五年",
            payload_items["https://mp.weixin.qq.com/s/ULEYFlMEaH3K1vbJ88vKUA"]["summary"],
        )
        self.assertIn(
            "特色方向",
            payload_items["https://mp.weixin.qq.com/s/ULEYFlMEaH3K1vbJ88vKUA"]["article_theme"],
        )
        self.assertIn(
            "把根往下扎一年",
            payload_items["https://mp.weixin.qq.com/s/Q2YT4fqDLJ0Y_1rgvb-dSA"]["summary"],
        )
        self.assertIn(
            "长期积累",
            payload_items["https://mp.weixin.qq.com/s/Q2YT4fqDLJ0Y_1rgvb-dSA"]["article_theme"],
        )
        self.assertIn(
            "关键词学习法",
            payload_items["https://mp.weixin.qq.com/s/15vcMF0yAlE_KglWdX2L8Q"]["summary"],
        )
        self.assertIn(
            "Claude Code",
            payload_items["https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ"]["summary"],
        )
        self.assertIn(
            "AGENTS.md",
            payload_items["https://mp.weixin.qq.com/s/19KZ6tMxERoUbzoyN33kQg"]["summary"],
        )
        self.assertEqual(sum(1 for url in expected if payload_items[url]["is_recent_7d"]), 4)

    def test_slow_professor_history_is_cumulative_and_cached_items_are_retained(self):
        now = datetime(2026, 8, 28, 8, 0, tzinfo=timezone.utc)
        cached_only_url = "https://mp.weixin.qq.com/s/cached-history-only"
        existing_payload = {
            "items": [{
                "id": "cached-history-only",
                "site_id": SLOW_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "慢教授的科研江湖",
                "source": "公众号：慢教授的科研江湖",
                "title": "仅存在于既有网站数据中的历史文章",
                "title_zh": "仅存在于既有网站数据中的历史文章",
                "url": cached_only_url,
                "published_at": "2026-06-01T00:00:00Z",
                "first_seen_at": "2026-06-02T00:00:00Z",
                "last_seen_at": "2026-06-02T00:00:00Z",
                "summary": "用于验证历史文章不会被时间窗口清理。",
                "source_mode": "manual_wechat_link",
                "is_recent_7d": True,
                "is_recent_3d": True,
            }]
        }

        payload = build_slow_professor_payload(
            [],
            [],
            generated_at="2026-08-28T08:00:00Z",
            now=now,
            existing_payload=existing_payload,
        )
        payload_items = {item["url"]: item for item in payload["items"]}
        manual_urls = {
            item["url"]
            for item in SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES
        }

        self.assertEqual(len(manual_urls), len(SLOW_PROFESSOR_WECHAT_MANUAL_RECENT_ARTICLES))
        self.assertTrue(manual_urls.issubset(payload_items))
        self.assertIn(cached_only_url, payload_items)
        self.assertFalse(payload_items[cached_only_url]["is_recent_7d"])
        self.assertFalse(payload_items[cached_only_url]["is_recent_3d"])
        self.assertTrue(payload_items[cached_only_url]["is_historical"])
        self.assertEqual(payload["retention_mode"], "cumulative_history")
        self.assertEqual(payload["total_items"], len(manual_urls) + 1)
        self.assertEqual(payload["recent_7d_count"], 4)
        self.assertEqual(payload["historical_count"], len(manual_urls) - 3)

    def test_slow_professor_verified_title_replaces_newer_pending_link(self):
        pending = {
            "url": "https://mp.weixin.qq.com/s/pending-article",
            "title": "慢教授的科研江湖｜标题待核实（补录 01）",
            "first_seen_at": "2026-09-20T00:00:00Z",
        }
        verified = {
            **pending,
            "title": "已核实的文章标题",
            "first_seen_at": "2026-09-01T00:00:00Z",
        }
        for records in ([pending, verified], [verified, pending]):
            self.assertEqual(dedupe_slow_professor_records_by_url(records), [verified])

    def test_slow_professor_frontend_renders_article_theme(self):
        app_js = Path("assets/app.js").read_text(encoding="utf-8")

        self.assertIn("function slowProfessorArticleThemeText", app_js)
        self.assertIn("article-theme", app_js)
        self.assertIn("文章主题", app_js)
        self.assertIn('{ id: "slow_professor", label: "慢老师文章"', app_js)
        self.assertIn('wechat_slow_professor: { label: "慢教授的科研江湖文章"', app_js)
        self.assertIn('tags.push("慢教授的科研江湖文章")', app_js)
        self.assertIn("慢教授的科研江湖文章", app_js)
        self.assertIn("const slowProfessorItemCount = state.slowProfessorItems.length || slowProfessor.item_count || 0;", app_js)
        self.assertIn("function slowProfessorRecent7dCount()", app_js)
        self.assertIn("累计收录", app_js)
        archive = json.loads(Path("data/latest-slow-professor-7d.json").read_text(encoding="utf-8"))
        self.assertEqual(archive["retention_mode"], "cumulative_history")
        self.assertEqual(archive["total_items"], len(archive["items"]))
        self.assertGreater(archive["historical_count"], 0)
        self.assertNotIn("慢教授专题", app_js)
        self.assertIn("wechat_ai_watts", app_js)
        self.assertIn("AI沃茨", app_js)

    def test_model_scores_include_work_automation_computer_use_and_terminal_use_cards(self):
        model_scores = json.loads(Path("data/model-scores.json").read_text(encoding="utf-8"))
        metrics = {metric["id"]: metric for metric in model_scores["research_metrics"]}
        app_js = Path("assets/app.js").read_text(encoding="utf-8")

        self.assertEqual(len(model_scores["research_metrics"]), 6)
        self.assertIn("work-automations", metrics)
        self.assertIn("computer-use", metrics)
        self.assertIn("terminal-use", metrics)
        # Rankings refresh daily; validate the published contract, not a frozen winner.
        for metric in metrics.values():
            rows = [item for item in model_scores["items"] if item["id"].startswith("vellum-" + metric["id"] + "-")]
            self.assertGreater(len(rows), 0)
            self.assertLessEqual(len(rows), 5)
            self.assertEqual([(item["model_name"], item["score"]) for item in rows],
                             [(item["model"], item["score"]) for item in metric["items"]])
            scores = [item["score"] for item in metric["items"]]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertTrue(all(0 <= score <= 100 for score in scores))
            self.assertEqual(len({item["model"] for item in metric["items"]}), len(rows))
        self.assertIn("科研与工作流程中的六类模型能力", app_js)
        self.assertEqual(metrics["terminal-use"]["intro_label"], "Terminal Use")
        self.assertIn("终端", metrics["terminal-use"]["title"])
        self.assertIn("metric.intro_label", app_js)
        self.assertNotIn("五类模型能力", app_js)
        self.assertNotIn("科研最相关的三类模型能力", app_js)

    def test_slow_professor_article_meta_extracts_description(self):
        html = """
        <html><head>
          <meta property="og:title" content="专利事务所真正值钱的地方，就两个字" />
          <meta property="og:description" content="老师问我，AI 智能体这么厉害了，专利是不是可以自己申请不用找事务所了？事务所真正值钱的地方只有两个字。" />
        </head><body></body></html>
        """

        meta = extract_wechat_article_meta_from_html(html)

        self.assertEqual(meta["title"], "专利事务所真正值钱的地方，就两个字")
        self.assertIn("事务所真正值钱", meta["summary"])
        self.assertNotIn("大白话", meta["summary"])

    def test_slow_professor_frontend_does_not_backfill_confirmed_entries_as_recent_items(self):
        app_js = Path("assets/app.js").read_text(encoding="utf-8")
        start = app_js.index("function slowProfessorDisplayItems()")
        end = app_js.index("function modeItems()", start)
        body = app_js[start:end]

        self.assertIn("state.slowProfessorItems", body)
        self.assertNotIn("state.slowProfessorConfirmedEntries", body)

    def test_ai_watts_wechat_article_enters_creator_pool(self):
        now = datetime(2026, 7, 10, 0, 0, tzinfo=timezone.utc)

        class FakeResponse:
            text = """
            <html><head>
              <meta property="og:title" content="可算找到一个能统一管理所有Agent还不用额外订阅的开源项目了！" />
              <meta property="og:description" content="谁说没有原生态的Agent OS的" />
            </head><body></body></html>
            """

            def raise_for_status(self):
                return None

        class FakeSession:
            def get(self, *_args, **_kwargs):
                return FakeResponse()

        raw_items = fetch_ai_watts_wechat(FakeSession(), now)
        raw = raw_items[0]
        record = add_source_tier_fields({
            "id": "ai_watts_manual_article",
            "site_id": raw.site_id,
            "site_name": raw.site_name,
            "source": raw.source,
            "title": raw.title,
            "url": raw.url,
            "published_at": "2026-07-09T04:03:23Z",
            "first_seen_at": "2026-07-10T00:00:00Z",
            "last_seen_at": "2026-07-10T00:00:00Z",
            "summary": raw.meta["summary"],
            "creator_metrics": raw.meta["creator_metrics"],
            "ai_label": raw.meta["ai_label"],
            "ai_score": raw.meta["ai_score"],
            "ai_relevance_score": raw.meta["ai_relevance_score"],
            "ai_is_related": raw.meta["ai_is_related"],
            "source_mode": raw.meta["source_mode"],
            "date_status": raw.meta["date_status"],
            "date_label": raw.meta["date_label"],
        })
        archive = {record["id"]: record}
        creator_items = build_creator_hot_items(archive, now, ai_only=True)

        self.assertEqual(raw.site_id, AI_WATTS_WECHAT_SITE_ID)
        self.assertEqual(raw.site_name, "AI沃茨")
        self.assertEqual(raw.title, "可算找到一个能统一管理所有Agent还不用额外订阅的开源项目了！")
        self.assertIn("Agent OS", raw.meta["summary"])
        self.assertEqual(source_tier_for_site(AI_WATTS_WECHAT_SITE_ID)["source_tier"], "self_media")
        self.assertEqual(len(creator_items), 1)
        self.assertEqual(creator_items[0]["site_id"], AI_WATTS_WECHAT_SITE_ID)
        self.assertTrue(creator_items[0]["ai_is_related"])

    def test_digital_life_khazix_latest_article_enters_creator_pool(self):
        now = datetime(2026, 7, 10, 8, 0, tzinfo=timezone.utc)

        class FakeResponse:
            text = """
            <html><head>
              <meta property="og:title" content="GPT-5.6深夜上线，ChatGPT和Codex正式合并，一个时代结束了。" />
              <meta property="og:description" content="屠龙少年回来了" />
            </head><body></body></html>
            """

            def raise_for_status(self):
                return None

        class FakeSession:
            def get(self, *_args, **_kwargs):
                return FakeResponse()

        raw_items = fetch_digital_life_khazix_wechat(FakeSession(), now)
        raw = raw_items[0]
        record = add_source_tier_fields({
            "id": "digital_life_khazix_latest_article",
            "site_id": raw.site_id,
            "site_name": raw.site_name,
            "source": raw.source,
            "title": raw.title,
            "url": raw.url,
            "published_at": "2026-07-09T22:11:13Z",
            "first_seen_at": "2026-07-10T00:00:00Z",
            "last_seen_at": "2026-07-10T00:00:00Z",
            "summary": raw.meta["summary"],
            "creator_metrics": raw.meta["creator_metrics"],
            "ai_label": raw.meta["ai_label"],
            "ai_score": raw.meta["ai_score"],
            "ai_relevance_score": raw.meta["ai_relevance_score"],
            "ai_is_related": raw.meta["ai_is_related"],
            "source_mode": raw.meta["source_mode"],
            "date_status": raw.meta["date_status"],
            "date_label": raw.meta["date_label"],
        })
        archive = {record["id"]: record}
        creator_items = build_creator_hot_items(archive, now, ai_only=True)

        self.assertEqual(raw.site_id, DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID)
        self.assertEqual(raw.site_name, "数字生命卡兹克")
        self.assertEqual(raw.title, "GPT-5.6深夜上线，ChatGPT和Codex正式合并，一个时代结束了。")
        self.assertIn("屠龙少年", raw.meta["summary"])
        self.assertEqual(source_tier_for_site(DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID)["source_tier"], "self_media")
        self.assertEqual(len(creator_items), 1)
        self.assertEqual(creator_items[0]["site_id"], DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID)
        self.assertTrue(creator_items[0]["ai_is_related"])

    def test_grant_policy_journal_enrichment_reads_openalex_abstract(self):
        now = datetime(2026, 6, 30, 8, 0, tzinfo=timezone.utc)
        source = {
            "site_id": "grant_fundamental_research",
            "site_name": "Fundamental Research",
            "source": "ScienceDirect RSS",
            "url": "https://rss.sciencedirect.com/publication/science/26673258",
            "homepage_url": "https://www.sciencedirect.com/journal/fundamental-research",
            "source_type": "journal",
            "max_items": 5,
        }
        rss = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Deep learning-powered quantitative test-strip platform enables robust detection of analytes</title>
            <link>https://www.sciencedirect.com/science/article/pii/S2667325826004735</link>
            <description>Publication date: Available online 16 June 2026 Source: Fundamental Research Author(s): A, B</description>
          </item>
        </channel></rss>
        """

        class FakeResponse:
            status_code = 200
            text = ""
            apparent_encoding = "utf-8"

            def __init__(self, payload):
                self.payload = payload

            def json(self):
                return self.payload

        class FakeSession:
            def get(self, url, **kwargs):
                if "api.elsevier.com/content/article/pii/" in url:
                    return FakeResponse({
                        "full-text-retrieval-response": {
                            "coredata": {
                                "prism:doi": "10.1016/j.fmre.2026.06.009",
                                "prism:coverDate": "2026-06-16",
                            }
                        }
                    })
                if "api.openalex.org/works/" in url:
                    return FakeResponse({
                        "publication_date": "2026-06-16",
                        "abstract_inverted_index": {
                            "Point-of-care": [0],
                            "testing": [1],
                            "faces": [2],
                            "robust": [3],
                            "detection": [4],
                            "challenges.": [5],
                        }
                    })
                raise AssertionError(url)

        items = parse_grant_policy_feed_items(rss, source, now)
        self.assertEqual(items[0].meta.get("summary"), "")
        self.assertIsNone(items[0].published_at)

        enrich_grant_policy_journal_items(FakeSession(), items)

        self.assertEqual(items[0].meta["doi"], "10.1016/j.fmre.2026.06.009")
        self.assertEqual(items[0].published_at.date().isoformat(), "2026-06-16")
        self.assertIn("Point-of-care testing", items[0].meta["summary"])
        self.assertEqual(items[0].meta["summary_source"], "article_abstract")

    def test_parse_tikhub_xiaohongshu_user_profiles_strips_query_params(self):
        raw = (
            "有木子不写代码=https://www.xiaohongshu.com/user/profile/62972c5f00000000210299fd?xsec_token=secret,"
            "清华姜学长=5c7d4fd80000000010029a61,"
            "duplicate=https://www.xiaohongshu.com/user/profile/62972c5f00000000210299fd?xsec_source=pc_search"
        )

        profiles = parse_tikhub_xiaohongshu_user_profiles(raw)

        self.assertEqual(
            profiles,
            [
                {
                    "name": "有木子不写代码",
                    "user_id": "62972c5f00000000210299fd",
                    "profile_url": "https://www.xiaohongshu.com/user/profile/62972c5f00000000210299fd",
                },
                {
                    "name": "清华姜学长",
                    "user_id": "5c7d4fd80000000010029a61",
                    "profile_url": "https://www.xiaohongshu.com/user/profile/5c7d4fd80000000010029a61",
                },
            ],
        )

    def test_tikhub_status_reports_xiaohongshu_profile_pool_without_public_ids(self):
        now = __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")

        with patch.dict(
            "os.environ",
            {
                "TIKHUB_ENABLED": "1",
                "TIKHUB_XIAOHONGSHU_USER_IDS": "有木子不写代码=62972c5f00000000210299fd,清华姜学长=5c7d4fd80000000010029a61",
            },
            clear=False,
        ):
            status = tikhub_status_base(now)

        self.assertEqual(
            status["xiaohongshu_profile_tracking"],
            {
                "configured": True,
                "profile_count": 2,
                "adapter_supported": False,
                "mode": "keyword_search_only",
            },
        )

    def test_paid_source_status_uses_the_persisted_run_timestamps(self):
        now = __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")
        state = {"sources": {}}
        status = {"attempted": True, "ok": True, "item_count": 7}

        update_paid_source_state(state, "socialdata", status, now)
        sync_paid_source_status_timestamps(status, state, "socialdata")

        self.assertEqual(status["last_run_at"], "2026-05-03T01:00:00Z")
        self.assertEqual(status["last_success_at"], "2026-05-03T01:00:00Z")

    def test_paid_source_default_intervals_are_per_source(self):
        now = __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")
        with patch.dict("os.environ", {}, clear=True):
            socialdata_status = socialdata_status_base(now, None)
            tikhub_status = tikhub_status_base(now, None)

        self.assertEqual(socialdata_status["run_interval_hours"], 12)
        self.assertEqual(tikhub_status["run_interval_hours"], 24)

    def test_accepts_ai_keyword(self):
        rec = {
            "site_id": "techurls",
            "site_name": "TechURLs",
            "source": "Hacker News",
            "title": "OpenAI releases new GPT model",
            "url": "https://example.com/ai",
        }
        self.assertTrue(is_ai_related_record(rec))

    def test_accepts_copilot_keyword(self):
        rec = {
            "site_id": "official_ai",
            "site_name": "Official AI Updates",
            "source": "GitHub Changelog",
            "title": "GitHub Copilot adds a new coding agent",
            "url": "https://example.com/copilot",
        }
        self.assertTrue(is_ai_related_record(rec))

    def test_accepts_robotics_keyword(self):
        rec = {
            "site_id": "newsnow",
            "site_name": "NewsNow",
            "source": "technology",
            "title": "Embodied robotics gets new funding",
            "url": "https://example.com/robotics",
        }
        self.assertTrue(is_ai_related_record(rec))

    def test_accepts_follow_builders_curated_feed(self):
        rec = {
            "site_id": "followbuilders",
            "site_name": "Follow Builders",
            "source": "Follow Builders · X · Andrej Karpathy",
            "title": "A terse but useful Codex builder note",
            "url": "https://x.com/karpathy/status/1",
        }
        self.assertTrue(is_ai_related_record(rec))

    def test_rejects_noise_topic(self):
        rec = {
            "site_id": "tophub",
            "site_name": "TopHub",
            "source": "微博热搜",
            "title": "明星八卦今日热搜",
            "url": "https://example.com/noise",
        }
        self.assertFalse(is_ai_related_record(rec))

    def test_rejects_commerce_noise(self):
        rec = {
            "site_id": "tophub",
            "site_name": "TopHub",
            "source": "淘宝 ‧ 天猫 · 热销总榜",
            "title": "白象拌面任选加码 券后¥29.96",
            "url": "https://example.com/shop",
        }
        self.assertFalse(is_ai_related_record(rec))

    def test_zeli_only_24h_hot(self):
        keep = {
            "site_id": "zeli",
            "site_name": "Zeli",
            "source": "Hacker News · 24h最热",
            "title": "AI Agent for code search",
            "url": "https://example.com/a",
        }
        drop = {
            "site_id": "zeli",
            "site_name": "Zeli",
            "source": "HN New",
            "title": "AI Agent for code search",
            "url": "https://example.com/b",
        }
        self.assertTrue(is_ai_related_record(keep))
        self.assertFalse(is_ai_related_record(drop))

    def test_hn_algolia_keyword_score_requires_multiple_signals(self):
        self.assertGreaterEqual(hn_algolia_keyword_score("OpenAI releases Codex agent tools"), 0.38)
        self.assertLess(hn_algolia_keyword_score("OpenAI announces a policy update"), 0.38)

    def test_parse_hn_algolia_hits_filters_and_dedupes_discussion_items(self):
        now = datetime(2026, 6, 23, 12, 0, tzinfo=timezone.utc)
        payloads = [
            (
                "OpenAI",
                {
                    "hits": [
                        {
                            "objectID": "1",
                            "title": "OpenAI releases Codex agent tools",
                            "url": "https://example.com/codex",
                            "created_at": "2026-06-23T10:00:00Z",
                            "num_comments": 5,
                            "points": 11,
                        },
                        {
                            "objectID": "2",
                            "title": "OpenAI announces a policy update",
                            "url": "https://example.com/policy",
                            "created_at": "2026-06-23T09:00:00Z",
                            "num_comments": 20,
                            "points": 50,
                        },
                        {
                            "objectID": "3",
                            "title": "MCP server benchmark for coding agents",
                            "created_at_i": 1782210600,
                            "num_comments": 1,
                            "points": 8,
                        },
                    ]
                },
            ),
            (
                "Codex",
                {
                    "hits": [
                        {
                            "objectID": "1",
                            "title": "OpenAI releases Codex agent tools",
                            "url": "https://duplicate.example.com/codex",
                            "created_at": "2026-06-23T10:00:00Z",
                            "num_comments": 99,
                            "points": 99,
                        },
                        {
                            "objectID": "4",
                            "title": "MCP server benchmark for coding agents",
                            "created_at_i": 1782210600,
                            "num_comments": 2,
                            "points": 10,
                        },
                    ]
                },
            ),
        ]

        items = parse_hn_algolia_hits(payloads, now)

        self.assertEqual([item.meta["hn_id"] for item in items], ["1", "4"])
        self.assertEqual(items[0].site_id, "hackernews")
        self.assertEqual(items[0].site_name, "Hacker News")
        self.assertEqual(items[0].source, "HN Algolia · AI 24h")
        self.assertEqual(items[0].meta["hn_url"], "https://news.ycombinator.com/item?id=1")
        self.assertEqual(items[1].url, "https://news.ycombinator.com/item?id=4")

    def test_fetch_hn_algolia_uses_public_search_by_date_api(self):
        now = datetime(2026, 6, 23, 12, 0, tzinfo=timezone.utc)

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "hits": [
                        {
                            "objectID": "1",
                            "title": "OpenAI releases Codex agent tools",
                            "url": "https://example.com/codex",
                            "created_at": "2026-06-23T10:00:00Z",
                            "num_comments": 5,
                            "points": 11,
                        }
                    ]
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        with patch("scripts.update_news.HN_ALGOLIA_QUERIES", ("OpenAI",)), patch("scripts.update_news.time.sleep"):
            items = fetch_hacker_news_algolia(session, now)

        self.assertEqual(len(items), 1)
        self.assertEqual(session.calls[0][0], "https://hn.algolia.com/api/v1/search_by_date")
        self.assertEqual(session.calls[0][1]["params"]["query"], "OpenAI")
        self.assertEqual(session.calls[0][1]["params"]["tags"], "story")
        self.assertEqual(session.calls[0][1]["params"]["numericFilters"], "created_at_i>1782129600")

    def test_buzzing_source_fallback_to_host(self):
        source = normalize_source_for_display("buzzing", "Buzzing", "https://news.ycombinator.com/item?id=1")
        self.assertEqual(source, "news.ycombinator.com")

    def test_fix_mojibake(self):
        raw = "è°å¨ç¼åä»£ç "
        self.assertEqual(maybe_fix_mojibake(raw), "谁在编写代码")

    def test_parse_feed_entries_via_xml(self):
        xml = b"""<?xml version='1.0' encoding='UTF-8'?>
<rss><channel>
<item><title>A</title><link>https://x/a</link><pubDate>2026-02-20</pubDate></item>
</channel></rss>"""
        items = parse_feed_entries_via_xml(xml)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "A")

    def test_parse_feed_entries_via_xml_extracts_summary(self):
        xml = b"""<?xml version='1.0' encoding='UTF-8'?>
<rss><channel>
<item><title>A</title><link>https://x/a</link><description><![CDATA[<p>Short <b>summary</b></p>]]></description></item>
</channel></rss>"""
        items = parse_feed_entries_via_xml(xml)
        self.assertEqual(items[0]["summary"], "Short summary")

    def test_parse_feed_entries_via_xml_ignores_metadata_only_summary(self):
        xml = b"""<?xml version='1.0' encoding='UTF-8'?>
<rss><channel>
<item><title>A</title><link>https://x/a</link><description>Publication date: Available online 16 June 2026 Source: Fundamental Research Author(s): A, B</description></item>
</channel></rss>"""
        items = parse_feed_entries_via_xml(xml)
        self.assertNotIn("summary", items[0])

    def test_parse_atom_feed_entries_via_xml(self):
        xml = b"""<?xml version='1.0' encoding='UTF-8'?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>A</title><link href="https://x/a" /><updated>2026-02-20</updated></entry>
</feed>"""
        items = parse_feed_entries_via_xml(xml)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "A")
        self.assertEqual(items[0]["link"], "https://x/a")

    def test_parse_anthropic_news_items(self):
        html = """
        <a href="/news/claude-opus-4-7">
          <time>Apr 16, 2026</time>
          <h2>Introducing Claude Opus 4.7</h2>
        </a>
        <a href="/news">News</a>
        """
        items = parse_anthropic_news_items(html, now=None)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].source, "Anthropic News")
        self.assertEqual(items[0].title, "Introducing Claude Opus 4.7")
        self.assertEqual(items[0].url, "https://www.anthropic.com/news/claude-opus-4-7")

    def test_parse_openai_codex_changelog_items(self):
        html = """
        <div id="codex-changelog-content">
          <li id="codex-2026-05-01">
            <time>2026-05-01</time>
            <h3><span>Codex app adds workspace companions</span></h3>
          </li>
        </div>
        """
        items = parse_openai_codex_changelog_items(html, now=None)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].source, "OpenAI Codex Changelog")
        self.assertEqual(items[0].title, "Codex app adds workspace companions")
        self.assertEqual(items[0].url, "https://developers.openai.com/codex/changelog#codex-2026-05-01")

    def test_parse_ai_breakfast_items(self):
        markdown = """
        [May 1, 2026 • 4 min read ### **Anthropic update lands** AI Breakfast](https://aibreakfast.beehiiv.com/p/anthropic-update-lands)
        [Apr 29, 2026 • 5 min read ### **OpenAI ships a model update** AI Breakfast](https://aibreakfast.beehiiv.com/p/openai-ships-model-update)
        """
        items = parse_ai_breakfast_items(markdown, now=None)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].source, "AI Breakfast")
        self.assertEqual(items[0].title, "Anthropic update lands")
        self.assertEqual(items[0].url, "https://aibreakfast.beehiiv.com/p/anthropic-update-lands")

    def test_parse_aihot_feed_items(self):
        xml = """<?xml version='1.0' encoding='UTF-8'?>
<rss><channel><title>AI HOT — 精选</title>
<item>
<title>OpenAI ships a new Codex feature</title>
<link>https://example.com/codex</link>
<pubDate>Mon, 11 May 2026 02:05:04 GMT</pubDate>
<author>noreply@aihot.virxact.com (X：Builder)</author>
</item>
</channel></rss>""".encode("utf-8")
        items = parse_aihot_feed_items(xml, now=None)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "aihot")
        self.assertEqual(items[0].site_name, "AI HOT")
        self.assertEqual(items[0].title, "OpenAI ships a new Codex feature")
        self.assertEqual(items[0].url, "https://example.com/codex")

    def test_parse_aihot_api_items_keeps_only_score_60_plus(self):
        payload = {
            "items": [
                {
                    "id": "high",
                    "title": "High score item",
                    "url": "https://example.com/high",
                    "source": "OpenAI Blog",
                    "publishedAt": "2026-06-16T19:35:22.252Z",
                    "summary": "Worth reading",
                    "category": "ai-models",
                    "score": 60,
                    "selected": True,
                },
                {
                    "id": "low",
                    "title": "Low score item",
                    "url": "https://example.com/low",
                    "source": "Blog",
                    "publishedAt": "2026-06-16T18:00:00.000Z",
                    "score": 59,
                    "selected": True,
                },
                {
                    "id": "missing",
                    "title": "Missing score item",
                    "url": "https://example.com/missing",
                    "source": "Blog",
                    "publishedAt": "2026-06-16T18:00:00.000Z",
                    "score": None,
                    "selected": True,
                },
            ]
        }

        items = parse_aihot_api_items(payload, now=datetime(2026, 6, 16, tzinfo=timezone.utc))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "High score item")
        self.assertEqual(items[0].source, "OpenAI Blog")
        self.assertEqual(items[0].meta["aihot_score"], 60)
        self.assertEqual(items[0].meta["aihot_category"], "ai-models")

    def test_fetch_aihot_uses_public_items_api_with_score_filter(self):
        page_1 = {
            "items": [
                {
                    "id": "page1",
                    "title": "Page one strong item",
                    "url": "https://example.com/page-1",
                    "source": "AI HOT Source",
                    "publishedAt": "2026-06-16T19:35:22.252Z",
                    "score": 88,
                    "selected": True,
                },
                {
                    "id": "page1-low",
                    "title": "Page one low item",
                    "url": "https://example.com/page-1-low",
                    "source": "AI HOT Source",
                    "publishedAt": "2026-06-16T19:35:22.252Z",
                    "score": 40,
                    "selected": True,
                },
            ],
            "hasNext": True,
            "nextCursor": "cursor-2",
        }
        page_2 = {
            "items": [
                {
                    "id": "page2",
                    "title": "Page two boundary item",
                    "url": "https://example.com/page-2",
                    "source": "AI HOT Source",
                    "publishedAt": "2026-06-16T19:36:22.252Z",
                    "score": 60,
                    "selected": True,
                }
            ],
            "hasNext": False,
            "nextCursor": None,
        }

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse(page_1 if len(self.calls) == 1 else page_2)

        session = FakeSession()
        items = fetch_aihot(session, now=datetime(2026, 6, 16, tzinfo=timezone.utc))
        self.assertEqual([item.title for item in items], ["Page one strong item", "Page two boundary item"])
        self.assertEqual(session.calls[0][0], "https://aihot.virxact.com/api/public/items")
        self.assertEqual(session.calls[0][1]["params"], {"mode": "selected", "take": 100})
        self.assertEqual(session.calls[1][1]["params"], {"mode": "selected", "take": 100, "cursor": "cursor-2"})
        self.assertIn("aihot-skill/0.2.0", session.calls[0][1]["headers"]["User-Agent"])

    def test_parse_curated_media_feed_applies_strict_title_filter_and_cap(self):
        xml = """<?xml version='1.0' encoding='UTF-8'?>
<rss><channel><title>The Verge</title>
<item>
<title>OpenAI launches a new ChatGPT product</title>
<link>https://www.theverge.com/ai-product</link>
<pubDate>Mon, 15 Jun 2026 02:05:04 GMT</pubDate>
</item>
<item>
<title>A phone accessory launches this week</title>
<link>https://www.theverge.com/phone</link>
<pubDate>Mon, 15 Jun 2026 03:05:04 GMT</pubDate>
</item>
</channel></rss>""".encode("utf-8")
        feed = {
            "title": "The Verge",
            "xml_url": "https://www.theverge.com/rss/index.xml",
            "include_keywords": "openai,chatgpt,artificial intelligence",
            "strict_title_filter": True,
            "max_entries": 1,
        }
        items = parse_curated_ai_media_feed_items(xml, feed, now=parse_date_any("2026-06-16T00:00:00Z", None))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "curated_media")
        self.assertEqual(items[0].source, "The Verge")
        self.assertIn("OpenAI", items[0].title)

    def test_parse_follow_builders_items(self):
        feeds = {
            "x": {
                "x": [
                    {
                        "name": "Andrej Karpathy",
                        "handle": "karpathy",
                        "tweets": [
                            {
                                "text": "LLM notes from the field",
                                "createdAt": "2026-05-02T06:21:22.000Z",
                                "url": "https://x.com/karpathy/status/1",
                            }
                        ],
                    }
                ]
            },
            "blogs": {
                "generatedAt": "2026-05-02T07:41:11.599Z",
                "blogs": [
                    {
                        "name": "Anthropic Engineering",
                        "title": "A Claude Code postmortem",
                        "url": "https://www.anthropic.com/engineering/postmortem",
                        "publishedAt": None,
                    }
                ],
            },
            "podcasts": {
                "podcasts": [
                    {
                        "name": "No Priors",
                        "title": "Inference cloud interview",
                        "url": "https://www.youtube.com/watch?v=abc",
                        "publishedAt": "2026-05-01T19:34:00.000Z",
                    }
                ]
            },
        }
        items = parse_follow_builders_items(feeds, now=None)
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].site_id, "followbuilders")
        self.assertEqual(items[0].source, "Follow Builders · X · Andrej Karpathy")
        self.assertEqual(items[1].source, "Follow Builders · Blog · Anthropic Engineering")
        self.assertEqual(items[2].source, "Follow Builders · Podcast · No Priors")

    def test_hubtoday_placeholder_title(self):
        self.assertTrue(is_hubtoday_placeholder_title("详情见官方介绍(AI资讯)"))
        self.assertTrue(is_hubtoday_placeholder_title("查看详情"))
        self.assertFalse(is_hubtoday_placeholder_title("OpenAI 发布 GPT-5o"))
        self.assertTrue(is_hubtoday_generic_anchor_title("论文已公开(AI资讯)"))
        self.assertFalse(is_hubtoday_generic_anchor_title("Anthropic禁止第三方调用订阅。"))

    def test_dedupe_items_by_title_url_latest(self):
        items = [
            {
                "id": "1",
                "title": "Same",
                "title_original": "Same",
                "url": "https://example.com/a",
                "published_at": "2026-02-20T00:00:00Z",
            },
            {
                "id": "2",
                "title": "Same",
                "title_original": "Same",
                "url": "https://example.com/a",
                "published_at": "2026-02-20T01:00:00Z",
            },
        ]
        out = dedupe_items_by_title_url(items, random_pick=False)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["id"], "2")

    def test_rejects_broad_agent_noise_without_ai_context(self):
        rec = {
            "site_id": "buzzing",
            "site_name": "Buzzing",
            "source": "github.com",
            "title": "New travel agent marketplace launches in Europe",
            "url": "https://example.com/travel-agent",
        }
        self.assertFalse(is_ai_related_record(rec))

    def test_accepts_chinese_model_news_after_noise_tightening(self):
        rec = {
            "site_id": "tophub",
            "site_name": "TopHub",
            "source": "机器之心",
            "title": "新一代推理模型刷新多模态数学基准",
            "url": "https://example.com/reasoning-model",
        }
        self.assertTrue(is_ai_related_record(rec))

    def test_redacts_email_like_public_text(self):
        self.assertEqual(redact_public_text("Contact editor@example.com for access"), "Contact [redacted-email] for access")

    def test_build_latest_payloads_keeps_initial_payload_slim(self):
        latest_payload = {
            "generated_at": "2026-05-03T00:00:00Z",
            "window_hours": 24,
            "total_items": 1,
            "total_items_raw": 3,
            "total_items_all_mode": 2,
            "items_ai": [{"title": "AI post", "url": "https://example.com/a"}],
            "creator_items_ai": [{"title": "Hot creator post", "url": "https://example.com/hot"}],
            "items_all": [{"title": "All post", "url": "https://example.com/b"}],
            "items_all_raw": [{"title": "Raw post", "url": "https://example.com/c"}],
        }
        slim, all_payload = build_latest_payloads(latest_payload)
        self.assertIn("items_ai", slim)
        self.assertIn("creator_items_ai", slim)
        self.assertNotIn("items_all", slim)
        self.assertNotIn("items_all_raw", slim)
        self.assertEqual(slim["all_mode_data_url"], "data/latest-24h-all.json")
        self.assertEqual(slim["stories_data_url"], "data/stories-merged.json")
        self.assertEqual(all_payload["items_all"][0]["title"], "All post")
        self.assertEqual(all_payload["items_all_raw"][0]["title"], "Raw post")

    def test_agentmail_digest_strips_body_addresses_and_secrets(self):
        payload = build_agentmail_digest_payload(
            [
                {
                    "message_id": "msg_private_1",
                    "timestamp": "2026-05-03T00:00:00Z",
                    "from": "Private Sender <newsletter@example.com>",
                    "to": ["reader@personal.example"],
                    "subject": "OpenAI update for reader@personal.example",
                    "preview": "New model notes. token=supersecret123 and contact reader@personal.example",
                    "text": "FULL PRIVATE BODY SHOULD NOT SHIP",
                    "html": "<p>FULL PRIVATE HTML SHOULD NOT SHIP</p>",
                    "extracted_text": "EXTRACTED BODY SHOULD NOT SHIP",
                    "labels": ["newsletter", "private-client"],
                    "attachments": [{"filename": "deck.pdf"}],
                }
            ],
            generated_at="2026-05-03T01:00:00Z",
            window_hours=24,
        )
        item = payload["items"][0]
        dumped = str(payload)
        self.assertEqual(payload["privacy"], "metadata_only_no_body")
        self.assertEqual(item["sender_domain"], "example.com")
        self.assertIn("[redacted-email]", item["subject"])
        self.assertIn("[redacted-secret]", item["preview"])
        self.assertTrue(item["has_attachments"])
        self.assertNotIn("newsletter@example.com", dumped)
        self.assertNotIn("reader@personal.example", dumped)
        self.assertNotIn("FULL PRIVATE BODY", dumped)
        self.assertNotIn("EXTRACTED BODY", dumped)
        self.assertNotIn("private-client", dumped)

    def test_agentmail_digest_can_filter_single_sender_domain(self):
        payload = build_agentmail_digest_payload(
            [
                {
                    "message_id": "msg_alpha",
                    "timestamp": "2026-05-03T00:00:00Z",
                    "from": "AlphaSignal <daily@mail.alphasignal.ai>",
                    "subject": "AI research digest",
                    "preview": "New papers and repos",
                },
                {
                    "message_id": "msg_other",
                    "timestamp": "2026-05-03T00:00:00Z",
                    "from": "Other Newsletter <news@example.com>",
                    "subject": "Should not be included",
                    "preview": "Noise",
                },
            ],
            generated_at="2026-05-03T01:00:00Z",
            window_hours=24,
            allowed_sender_domains=["alphasignal.ai"],
        )
        self.assertEqual(payload["allowed_sender_domains"], ["alphasignal.ai"])
        self.assertEqual(payload["total_messages"], 1)
        self.assertEqual(payload["items"][0]["sender_domain"], "mail.alphasignal.ai")
        self.assertIn("AI research digest", payload["items"][0]["subject"])

    def test_fetch_agentmail_digest_uses_list_messages_endpoint_only(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "messages": [
                        {
                            "message_id": "msg_2",
                            "timestamp": "2026-05-03T00:00:00Z",
                            "from": "AI Newsletter <news@example.com>",
                            "subject": "Claude ships a new feature",
                            "preview": "Short public-ish preview",
                        }
                    ]
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        payload = fetch_agentmail_digest(
            session,
            api_key="test-key",
            inbox_id="inbox_123",
            generated_at="2026-05-03T01:00:00Z",
            after="2026-05-02T01:00:00Z",
            limit=10,
            base_url="https://api.agentmail.to",
        )
        self.assertEqual(len(session.calls), 1)
        url, kwargs = session.calls[0]
        self.assertEqual(url, "https://api.agentmail.to/v0/inboxes/inbox_123/messages")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["params"]["after"], "2026-05-02T01:00:00Z")
        self.assertNotIn("raw", url)
        self.assertEqual(payload["items"][0]["sender_domain"], "example.com")

    def test_agentmail_default_off_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("AgentMail should stay offline unless explicitly enabled")

        session = NoNetworkSession()
        with patch.dict("os.environ", {}, clear=True):
            payload, status = maybe_fetch_agentmail_digest(
                session,
                generated_at="2026-05-03T01:00:00Z",
                after="2026-05-02T01:00:00Z",
                window_hours=24,
            )
        self.assertIsNone(payload)
        self.assertFalse(status["enabled"])
        self.assertIsNone(status["ok"])
        self.assertEqual(session.calls, 0)

    def test_agentmail_enabled_without_credentials_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("AgentMail should not fetch without full credentials")

        session = NoNetworkSession()
        with patch.dict("os.environ", {"EMAIL_DIGEST_ENABLED": "1"}, clear=True):
            payload, status = maybe_fetch_agentmail_digest(
                session,
                generated_at="2026-05-03T01:00:00Z",
                after="2026-05-02T01:00:00Z",
                window_hours=24,
            )
        self.assertIsNone(payload)
        self.assertTrue(status["enabled"])
        self.assertFalse(status["ok"])
        self.assertEqual(status["error"], "missing_agentmail_credentials")
        self.assertEqual(session.calls, 0)

    def test_x_api_default_off_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("X API should stay offline unless explicitly enabled")

        session = NoNetworkSession()
        with patch.dict("os.environ", {}, clear=True):
            items, status = maybe_fetch_x_api_updates(session, __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"))
        self.assertEqual(items, [])
        self.assertFalse(status["enabled"])
        self.assertEqual(session.calls, 0)

    def test_x_api_default_on_when_token_present(self):
        # Bearer token present, X_API_ENABLED unset -> treated as enabled (token
        # is the switch); outside the daily window it schedules without calling.
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("should wait for the daily window, not call now")

        session = NoNetworkSession()
        env = {"X_BEARER_TOKEN": "test", "X_API_RUN_UTC_HOUR": "0"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_x_api_updates(session, __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"))
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(session.calls, 0)

    def test_x_api_enabled_outside_daily_window_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("X API should wait for its daily run window")

        session = NoNetworkSession()
        env = {"X_API_ENABLED": "1", "X_BEARER_TOKEN": "test", "X_API_RUN_UTC_HOUR": "0"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_x_api_updates(session, __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"))
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(status["skip_reason"], "outside_x_api_daily_window")
        self.assertEqual(session.calls, 0)

    def test_x_api_force_run_maps_recent_search_posts(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "data": [
                        {
                            "id": "12345",
                            "author_id": "u1",
                            "text": "OpenAI ships a useful AI agent update",
                            "created_at": "2026-05-03T00:00:00Z",
                            "lang": "en",
                            "public_metrics": {"like_count": 10},
                        }
                    ],
                    "includes": {"users": [{"id": "u1", "username": "builder"}]},
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        env = {"X_API_ENABLED": "1", "X_BEARER_TOKEN": "test", "X_API_FORCE_RUN": "1", "X_API_MAX_RESULTS": "10"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_x_api_updates(session, __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"))
        self.assertTrue(status["ok"])
        self.assertEqual(status["item_count"], 1)
        self.assertEqual(status["estimated_cost_usd"], 0.005)
        self.assertEqual(items[0].site_id, "xapi")
        self.assertEqual(items[0].source, "@builder")
        self.assertEqual(items[0].url, "https://x.com/builder/status/12345")
        url, kwargs = session.calls[0]
        self.assertEqual(url, "https://api.x.com/2/tweets/search/recent")
        self.assertEqual(kwargs["params"]["max_results"], 10)

    def test_source_tiers_separate_discussion_signals_from_core_sources(self):
        self.assertEqual(source_tier_for_site("official_ai")["source_tier"], "official")
        self.assertEqual(source_tier_for_site("aihot")["source_tier"], "ai_vertical")
        self.assertEqual(source_tier_for_site("curated_media")["source_tier"], "ai_media")
        self.assertEqual(source_tier_for_site("followbuilders")["source_tier"], "builders")
        self.assertEqual(source_tier_for_site("opmlrss:abc123")["source_tier"], "user_opml")
        self.assertEqual(source_tier_for_site("socialdata_x")["source_tier"], "advanced")
        self.assertEqual(source_tier_for_site("tikhub_xiaohongshu")["source_tier"], "self_media")
        self.assertEqual(source_tier_for_site(RABBIT_PROFESSOR_WECHAT_SITE_ID)["source_tier"], "self_media")
        self.assertEqual(source_tier_for_site(DIGITAL_LIFE_KHAZIX_WECHAT_SITE_ID)["source_tier"], "self_media")
        self.assertEqual(source_tier_for_site(AI_WATTS_WECHAT_SITE_ID)["source_tier"], "self_media")
        self.assertEqual(source_tier_for_site("zeli")["source_tier"], "discussion")
        self.assertEqual(source_tier_for_site("newsnow")["source_tier_label"], "热议参考")

    def test_source_tier_fields_and_sort_put_discussion_after_core_sources(self):
        official = add_source_tier_fields(
            {
                "site_id": "official_ai",
                "site_name": "Official AI Updates",
                "source": "OpenAI News",
                "title": "OpenAI ships a model",
                "url": "https://example.com/openai",
                "published_at": "2026-05-03T00:00:00Z",
            }
        )
        discussion = add_source_tier_fields(
            {
                "site_id": "zeli",
                "site_name": "Zeli",
                "source": "Hacker News · 24h最热",
                "title": "AI tool discussion",
                "url": "https://example.com/hn",
                "published_at": "2026-05-03T01:00:00Z",
            }
        )
        self.assertEqual(official["source_tier_label"], "官方一手源")
        self.assertEqual(discussion["source_tier_label"], "热议参考")
        self.assertLess(source_tier_sort_key(official), source_tier_sort_key(discussion))

    def test_dedupe_prefers_core_source_over_newer_discussion_duplicate(self):
        official = add_source_tier_fields(
            {
                "id": "official",
                "site_id": "official_ai",
                "site_name": "Official AI Updates",
                "source": "OpenAI News",
                "title": "OpenAI ships a model",
                "url": "https://example.com/same",
                "published_at": "2026-05-03T00:00:00Z",
            }
        )
        discussion = add_source_tier_fields(
            {
                "id": "discussion",
                "site_id": "zeli",
                "site_name": "Zeli",
                "source": "Hacker News · 24h最热",
                "title": "OpenAI ships a model",
                "url": "https://example.com/same",
                "published_at": "2026-05-03T01:00:00Z",
            }
        )
        deduped = dedupe_items_by_title_url([discussion, official], random_pick=False)
        self.assertEqual(deduped[0]["id"], "official")

    def test_fetch_ai_hubtoday_parses_rss_feed(self):
        # ai.hubtoday.app moved to hex2077.dev; we now read its RSS feed.
        rss = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<rss version="2.0"><channel><title>hex2077</title>'
            '<item><title>AI 资讯日报 2026/6/20 多家发布</title>'
            '<link>https://hex2077.dev/docs/2026-06/2026-06-20/</link>'
            '<pubDate>Sat, 20 Jun 2026 00:00:00 GMT</pubDate></item>'
            '<item><title>AI 深度信号周报 W24</title>'
            '<link>https://hex2077.dev/blog/weekly/2026-w24/</link>'
            '<pubDate>Fri, 19 Jun 2026 10:00:00 GMT</pubDate></item>'
            '</channel></rss>'
        ).encode("utf-8")

        class FakeResponse:
            content = rss

            def raise_for_status(self):
                return None

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append(url)
                return FakeResponse()

        session = FakeSession()
        items = fetch_ai_hubtoday(
            session,
            __import__("datetime").datetime.fromisoformat("2026-06-20T12:00:00+00:00"),
        )
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i.site_id == "aihubtoday" for i in items))
        self.assertEqual(items[0].url, "https://hex2077.dev/docs/2026-06/2026-06-20/")
        self.assertIsNotNone(items[0].published_at)
        self.assertEqual(session.calls[0], "https://hex2077.dev/rss-zh-CN.xml")

    def test_socialdata_default_off_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("SocialData should stay offline unless explicitly enabled")

        session = NoNetworkSession()
        with patch.dict("os.environ", {}, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        self.assertFalse(status["enabled"])
        self.assertEqual(session.calls, 0)

    def test_socialdata_enabled_without_key_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("SocialData should not run without an API key")

        session = NoNetworkSession()
        env = {"SOCIALDATA_ENABLED": "1", "SOCIALDATA_FORCE_RUN": "1"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        # Key-first policy: no key -> not enabled, regardless of ENABLED=1.
        self.assertFalse(status["enabled"])
        self.assertTrue(status["enable_toggle"])
        self.assertFalse(status["api_key_present"])
        self.assertEqual(status["disabled_reason"], "no_api_key")
        self.assertEqual(session.calls, 0)

    def test_socialdata_default_on_when_key_present(self):
        # API key present, ENABLED unset -> treated as enabled (key is the switch).
        # 01:00 is outside the initial run window, so it schedules but does not call.
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("should wait for the run window, not call now")

        session = NoNetworkSession()
        env = {"SOCIALDATA_API_KEY": "test"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(session.calls, 0)

    def test_socialdata_enabled_zero_is_kill_switch(self):
        # Explicit ENABLED=0 hard-stops the source even with a key and FORCE_RUN.
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("ENABLED=0 must hard-stop SocialData")

        session = NoNetworkSession()
        env = {"SOCIALDATA_API_KEY": "test", "SOCIALDATA_ENABLED": "0", "SOCIALDATA_FORCE_RUN": "1"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        self.assertFalse(status["enabled"])
        self.assertFalse(status["enable_toggle"])
        self.assertEqual(status["disabled_reason"], "disabled_by_toggle")
        self.assertEqual(session.calls, 0)

    def test_socialdata_interval_state_skips_without_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("SocialData should not run before the paid-source interval")

        session = NoNetworkSession()
        state = {"sources": {"socialdata": {"last_run_at": "2026-05-03T00:00:00Z"}}}
        env = {
            "SOCIALDATA_ENABLED": "1",
            "SOCIALDATA_API_KEY": "test",
            "SOCIALDATA_RUN_INTERVAL_HOURS": "24",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T12:00:00+00:00"),
                state,
            )
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(status["skip_reason"], "before_socialdata_run_interval")
        self.assertEqual(status["run_interval_hours"], 24)
        self.assertEqual(session.calls, 0)

    def test_socialdata_force_run_maps_search_tweets(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "tweets": [
                        {
                            "id_str": "1734810168053956719",
                            "full_text": "OpenAI ships a useful AI agent update",
                            "tweet_created_at": "2026-05-03T00:00:00.000000Z",
                            "lang": "en",
                            "favorite_count": 42,
                            "user": {"screen_name": "builder"},
                        },
                        {
                            "id_str": "1734810168053956720",
                            "full_text": "Extra item beyond the cap",
                            "tweet_created_at": "2026-05-03T00:01:00.000000Z",
                            "user": {"screen_name": "builder"},
                        },
                    ]
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        env = {
            "SOCIALDATA_ENABLED": "1",
            "SOCIALDATA_API_KEY": "test",
            "SOCIALDATA_FORCE_RUN": "1",
            "SOCIALDATA_MAX_RESULTS": "1",
            "SOCIALDATA_LIST_ENABLED": "0",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertTrue(status["ok"])
        self.assertEqual(status["item_count"], 1)
        # Cost now tracks raw tweet READS (2), not mapped items (1).
        self.assertEqual(status["estimated_cost_usd"], 0.0004)
        self.assertEqual(status["raw_reads"], 2)
        self.assertEqual(status["diagnostics"]["raw_tweet_count"], 2)
        self.assertEqual(status["diagnostics"]["mapped_tweet_count"], 1)
        self.assertEqual(items[0].site_id, "socialdata_x")
        self.assertEqual(items[0].source, "@builder")
        self.assertEqual(items[0].url, "https://x.com/builder/status/1734810168053956719")
        url, kwargs = session.calls[0]
        self.assertEqual(url, "https://api.socialdata.tools/twitter/search")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test")
        self.assertEqual(kwargs["params"]["type"], "Latest")

    def test_socialdata_drops_tweets_older_than_recency_window(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "tweets": [
                        {"id_str": "fresh", "full_text": "最新 AI 进展",
                         "tweet_created_at": "2026-05-03T00:00:00.000000Z",
                         "user": {"screen_name": "builder"}},
                        {"id_str": "stale", "full_text": "两周前的 AI 旧闻",
                         "tweet_created_at": "2026-04-20T00:00:00.000000Z",
                         "user": {"screen_name": "builder"}},
                    ]
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        env = {
            "SOCIALDATA_ENABLED": "1",
            "SOCIALDATA_API_KEY": "test",
            "SOCIALDATA_FORCE_RUN": "1",
            "SOCIALDATA_MAX_RESULTS": "10",
            "SOCIALDATA_LIST_ENABLED": "0",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual([item.meta["post_id"] for item in items], ["fresh"])
        self.assertEqual(status["item_count"], 1)
        self.assertEqual(status["recency_days"], 4)
        self.assertEqual(status["skipped_stale_count"], 1)
        # Cost still counts the stale tweet — we paid to READ it before dropping it.
        self.assertEqual(status["raw_reads"], 2)

    def test_socialdata_status_cost_ceiling_includes_list(self):
        env = {"SOCIALDATA_API_KEY": "test"}  # list on by default
        with patch.dict("os.environ", env, clear=True):
            status = socialdata_status_base(
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")
            )
        # search cap (20) + list cap (50) both counted in the per-run ceiling.
        self.assertEqual(status["search_result_cap"], 20)
        self.assertEqual(status["list_result_cap"], 50)
        self.assertEqual(status["combined_result_cap"], 70)
        self.assertEqual(status["estimated_max_cost_usd_per_run"], round(70 * 0.0002, 4))

    def test_socialdata_paginates_until_result_cap(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                if "cursor" not in kwargs["params"]:
                    return FakeResponse(
                        {
                            "next_cursor": "CURSOR_2",
                            "tweets": [
                                {
                                    "id_str": "1",
                                    "full_text": "AI search result one",
                                    "tweet_created_at": "2026-05-03T00:00:00.000000Z",
                                    "user": {"screen_name": "builder"},
                                },
                                {
                                    "id_str": "2",
                                    "full_text": "AI search result two",
                                    "tweet_created_at": "2026-05-03T00:01:00.000000Z",
                                    "user": {"screen_name": "builder"},
                                },
                            ],
                        }
                    )
                return FakeResponse(
                    {
                        "next_cursor": None,
                        "tweets": [
                            {
                                "id_str": "3",
                                "full_text": "AI search result three",
                                "tweet_created_at": "2026-05-03T00:02:00.000000Z",
                                "user": {"screen_name": "builder"},
                            },
                            {
                                "id_str": "4",
                                "full_text": "Beyond configured cap",
                                "tweet_created_at": "2026-05-03T00:03:00.000000Z",
                                "user": {"screen_name": "builder"},
                            },
                        ],
                    }
                )

        session = FakeSession()
        env = {
            "SOCIALDATA_ENABLED": "1",
            "SOCIALDATA_API_KEY": "test",
            "SOCIALDATA_FORCE_RUN": "1",
            "SOCIALDATA_MAX_RESULTS": "3",
            "SOCIALDATA_DAILY_TWEET_LIMIT": "3",
            "SOCIALDATA_LIST_ENABLED": "0",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )

        self.assertEqual([item.url for item in items], [
            "https://x.com/builder/status/1",
            "https://x.com/builder/status/2",
            "https://x.com/builder/status/3",
        ])
        self.assertEqual(status["item_count"], 3)
        self.assertEqual(status["diagnostics"]["page_count"], 2)
        self.assertEqual(status["diagnostics"]["cursor_request_count"], 1)
        self.assertTrue(status["diagnostics"]["reached_result_cap"])
        self.assertEqual(session.calls[1][1]["params"]["cursor"], "CURSOR_2")

    def test_socialdata_empty_response_records_diagnostics(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {"next_cursor": None, "tweets": []}

        class FakeSession:
            def get(self, *args, **kwargs):
                return FakeResponse()

        env = {
            "SOCIALDATA_ENABLED": "1",
            "SOCIALDATA_API_KEY": "test",
            "SOCIALDATA_FORCE_RUN": "1",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_socialdata_updates(
                FakeSession(),
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )

        self.assertEqual(items, [])
        self.assertTrue(status["ok"])
        self.assertEqual(status["item_count"], 0)
        self.assertEqual(status["diagnostics"]["response_top_level_keys"], ["next_cursor", "tweets"])
        self.assertEqual(status["diagnostics"]["empty_reason"], "no_tweets_returned_by_socialdata")

    def test_socialdata_list_filters_noise_and_excludes_owner(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "next_cursor": None,
                    "tweets": [
                        {
                            "id_str": "10",
                            "type": "tweet",
                            "full_text": "First-party AI insight from a member",
                            "tweet_created_at": "2026-05-03T00:00:00.000000Z",
                            "lang": "en",
                            "user": {"screen_name": "karminski3"},
                        },
                        {
                            "id_str": "11",
                            "type": "quote",
                            "full_text": "成员对大模型的中文评论",
                            "tweet_created_at": "2026-05-03T00:01:00.000000Z",
                            "lang": "zh",
                            "user": {"screen_name": "dotey"},
                        },
                        {
                            "id_str": "12",
                            "type": "retweet",
                            "full_text": "RT @someone: not authored by the member",
                            "tweet_created_at": "2026-05-03T00:02:00.000000Z",
                            "user": {"screen_name": "dotey"},
                        },
                        {
                            "id_str": "13",
                            "type": "reply",
                            "full_text": "@x conversational reply noise",
                            "tweet_created_at": "2026-05-03T00:03:00.000000Z",
                            "user": {"screen_name": "vista8"},
                        },
                        {
                            "id_str": "14",
                            "type": "tweet",
                            "full_text": "owner self-promo to drop",
                            "tweet_created_at": "2026-05-03T00:04:00.000000Z",
                            "user": {"screen_name": "aiwarts"},
                        },
                        {
                            "id_str": "15",
                            "type": "tweet",
                            "full_text": "egg-avatar bot spam",
                            "tweet_created_at": "2026-05-03T00:05:00.000000Z",
                            "user": {"screen_name": "spammer", "default_profile_image": True},
                        },
                    ],
                }

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                return FakeResponse()

        session = FakeSession()
        items, diagnostics = fetch_socialdata_list_tweets(
            session,
            api_key="test",
            list_id="1695376776867062037",
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            max_results=50,
            exclude_handles={"aiwarts"},
        )

        self.assertEqual([item.source for item in items], ["@karminski3", "@dotey"])
        self.assertTrue(all(item.site_id == "socialdata_x" for item in items))
        self.assertTrue(all(item.meta["via"] == "list" for item in items))
        self.assertEqual(items[0].url, "https://x.com/karminski3/status/10")
        self.assertEqual(diagnostics["mapped_tweet_count"], 2)
        self.assertEqual(diagnostics["skipped"]["retweet_or_reply"], 2)
        self.assertEqual(diagnostics["skipped"]["excluded_author"], 1)
        self.assertEqual(diagnostics["skipped"]["bot_like"], 1)
        url, kwargs = session.calls[0]
        self.assertEqual(
            url, "https://api.socialdata.tools/twitter/list/1695376776867062037/tweets"
        )
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test")

    def test_tikhub_default_off_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should stay offline unless explicitly enabled")

            def post(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should stay offline unless explicitly enabled")

        session = NoNetworkSession()
        with patch.dict("os.environ", {}, clear=True):
            items, status = maybe_fetch_tikhub_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        self.assertFalse(status["enabled"])
        self.assertEqual(session.calls, 0)

    def test_tikhub_enabled_without_key_does_not_request_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should not run without an API key")

            def post(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should not run without an API key")

        session = NoNetworkSession()
        env = {"TIKHUB_ENABLED": "1", "TIKHUB_FORCE_RUN": "1"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_tikhub_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        # Key-first policy: no key -> not enabled, regardless of ENABLED=1.
        self.assertFalse(status["enabled"])
        self.assertTrue(status["enable_toggle"])
        self.assertFalse(status["api_key_present"])
        self.assertEqual(status["disabled_reason"], "no_api_key")
        self.assertEqual(session.calls, 0)

    def test_tikhub_default_on_when_key_present(self):
        # API key present, ENABLED unset -> treated as enabled; outside the run
        # window it schedules without calling the network.
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("should wait for the run window, not call now")

            def post(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("should wait for the run window, not call now")

        session = NoNetworkSession()
        env = {"TIKHUB_API_KEY": "test"}
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_tikhub_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            )
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(session.calls, 0)

    def test_tikhub_interval_state_skips_without_network(self):
        class NoNetworkSession:
            def __init__(self):
                self.calls = 0

            def get(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should not run before the paid-source interval")

            def post(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("TikHub should not run before the paid-source interval")

        session = NoNetworkSession()
        state = {"sources": {"tikhub": {"last_run_at": "2026-05-03T00:00:00Z"}}}
        env = {
            "TIKHUB_ENABLED": "1",
            "TIKHUB_API_KEY": "test",
            "TIKHUB_RUN_INTERVAL_HOURS": "24",
        }
        with patch.dict("os.environ", env, clear=True):
            items, status = maybe_fetch_tikhub_updates(
                session,
                __import__("datetime").datetime.fromisoformat("2026-05-03T12:00:00+00:00"),
                state,
            )
        self.assertEqual(items, [])
        self.assertTrue(status["enabled"])
        self.assertTrue(status["skipped"])
        self.assertEqual(status["skip_reason"], "before_tikhub_run_interval")
        self.assertEqual(status["run_interval_hours"], 24)
        self.assertEqual(session.calls, 0)

    def test_parse_tikhub_douyin_items(self):
        payload = {
            "data": [
                {
                    "aweme_info": {
                        "aweme_id": "712345",
                        "desc": "OpenAI 发布新的 AI Agent 工作流",
                        "create_time": 1770000000,
                        "author": {"nickname": "AI观察"},
                        "statistics": {"digg_count": 42},
                    }
                }
            ]
        }
        items = parse_tikhub_douyin_items(
            payload,
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            keyword="AI",
            limit=5,
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "tikhub_douyin")
        self.assertEqual(items[0].source, "AI观察")
        self.assertEqual(items[0].url, "https://www.douyin.com/video/712345")
        self.assertEqual(items[0].meta["keyword"], "AI")

    def test_parse_tikhub_douyin_uses_meaningful_fallback_title_and_camel_case_time(self):
        now = __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")
        created_at = int((now - __import__("datetime").timedelta(days=2)).timestamp())
        payload = {
            "data": [
                {
                    "aweme_info": {
                        "aweme_id": "fallback-title",
                        "desc": "@AI大道创作的原声",
                        "caption": "用 AI 做了一个自动化工作流",
                        "createTime": created_at,
                        "author": {"nickname": "AI创作者"},
                    }
                },
                {
                    "aweme_info": {
                        "aweme_id": "audio-only",
                        "desc": "@AI大道创作的原声",
                        "create_time": created_at,
                        "author": {"nickname": "应被跳过"},
                    }
                },
            ]
        }

        items = parse_tikhub_douyin_items(payload, now=now, keyword="AI", limit=5)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "用 AI 做了一个自动化工作流")
        self.assertEqual(items[0].published_at, __import__("datetime").datetime.fromtimestamp(created_at, tz=timezone.utc))

    def test_fetch_tikhub_search_drops_posts_older_than_recency_window(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-05-03T01:00:00+00:00")
        recent_ts = int((now - _dt.timedelta(days=2)).timestamp())
        stale_ts = int((now - _dt.timedelta(days=10)).timestamp())
        payload = {
            "data": [
                {"aweme_info": {"aweme_id": "fresh1", "desc": "最新 AI Agent 发布解读",
                                "create_time": recent_ts, "author": {"nickname": "AI观察"},
                                "statistics": {"digg_count": 42}}},
                {"aweme_info": {"aweme_id": "stale1", "desc": "十天前的 AI 大模型视频",
                                "create_time": stale_ts, "author": {"nickname": "AI观察"},
                                "statistics": {"digg_count": 10}}},
            ]
        }

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return payload

        class FakeSession:
            def __init__(self):
                self.calls = 0

            def post(self, url, **kwargs):
                self.calls += 1
                return FakeResponse()

        session = FakeSession()
        items, diagnostics = fetch_tikhub_search(
            session, api_key="test", query="AI", now=now, max_results=10, platforms=["douyin"]
        )
        self.assertEqual(len(items), 1)
        self.assertIn("fresh1", items[0].url)
        self.assertEqual(diagnostics["recency_days"], 7)
        self.assertEqual(diagnostics["skipped_stale_count"], 1)

    def test_parse_tikhub_xiaohongshu_items(self):
        payload = {
            "data": {
                "items": [
                    {
                        "id": "69f53e8000000000180190e6",
                        "note_card": {
                            "display_title": "Claude Code 实测：AI 编程代理",
                            "user": {"nickname": "工具研究员"},
                            "interact_info": {
                                "liked_count": "99",
                                "comments_count": "7",
                                "collected_count": "31",
                                "shared_count": "12",
                            },
                        },
                    }
                ]
            }
        }
        items = parse_tikhub_xiaohongshu_items(
            payload,
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            keyword="AI工具",
            limit=5,
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "tikhub_xiaohongshu")
        self.assertEqual(items[0].source, "工具研究员")
        self.assertEqual(items[0].url, "https://www.xiaohongshu.com/explore/69f53e8000000000180190e6")
        self.assertEqual(items[0].meta["post_id"], "69f53e8000000000180190e6")
        self.assertEqual(
            items[0].meta["creator_metrics"],
            {"likes": 99, "comments": 7, "collects": 31, "shares": 12},
        )
        self.assertEqual(
            items[0].published_at,
            __import__("datetime").datetime.fromtimestamp(int("69f53e80", 16), tz=timezone.utc),
        )

    def test_parse_tikhub_xiaohongshu_accepts_camel_case_publish_time(self):
        now = __import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00")
        created_at = int((now - __import__("datetime").timedelta(days=2)).timestamp())
        payload = {
            "data": {
                "items": [
                    {
                        "id": "xhs-camel-time",
                        "note_card": {
                            "display_title": "AI 编程工作流实测",
                            "createTime": created_at,
                            "user": {"nickname": "时间字段测试"},
                        },
                    }
                ]
            }
        }

        items = parse_tikhub_xiaohongshu_items(payload, now=now, keyword="AI", limit=5)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].published_at, __import__("datetime").datetime.fromtimestamp(created_at, tz=timezone.utc))

    def test_parse_tikhub_xiaohongshu_ignores_zero_api_time_and_uses_note_id(self):
        now = __import__("datetime").datetime.fromisoformat("2026-06-22T01:30:00+00:00")
        note_id = "6a388dd1000000001503c7b5"
        payload = {
            "data": {
                "items": [
                    {
                        "id": note_id,
                        "desc": "今日 AI 大事件",
                        "last_update_time": 0,
                        "user": {"nickname": "AI观察"},
                    }
                ]
            }
        }

        items = parse_tikhub_xiaohongshu_items(payload, now=now, keyword="AI", limit=5)

        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0].published_at,
            __import__("datetime").datetime.fromtimestamp(int(note_id[:8], 16), tz=timezone.utc),
        )

    def test_creator_hot_ranking_keeps_heat_primary_and_adds_24h_bonus(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-22T01:30:00+00:00")
        hot_week_item = add_creator_ranking_fields(
            {
                "site_id": "tikhub_xiaohongshu",
                "published_at": (now - _dt.timedelta(days=3)).isoformat(),
                "creator_metrics": {"likes": 2800, "comments": 70, "collects": 3600, "shares": 1400},
            },
            now,
        )
        fresh_low_item = add_creator_ranking_fields(
            {
                "site_id": "tikhub_xiaohongshu",
                "published_at": (now - _dt.timedelta(hours=1)).isoformat(),
                "creator_metrics": {"likes": 2, "comments": 0, "collects": 0, "shares": 0},
            },
            now,
        )

        self.assertEqual(hot_week_item["creator_freshness_bonus"], 0)
        self.assertEqual(fresh_low_item["creator_freshness_bonus"], 15)
        self.assertGreater(hot_week_item["creator_hot_score"], fresh_low_item["creator_hot_score"])

    def test_build_creator_hot_items_uses_seven_day_window_and_hot_score_order(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-22T01:30:00+00:00")

        def record(item_id, age, likes):
            return {
                "id": item_id,
                "site_id": "tikhub_xiaohongshu",
                "site_name": "TikHub Xiaohongshu",
                "source": "AI作者",
                "title": f"OpenAI 热门内容 {item_id}",
                "url": f"https://example.com/{item_id}",
                "published_at": (now - age).isoformat(),
                "first_seen_at": now.isoformat(),
                "last_seen_at": now.isoformat(),
                "creator_metrics": {"likes": likes, "comments": 0, "collects": 0, "shares": 0},
            }

        archive = {
            "week-hot": record("week-hot", _dt.timedelta(days=3), 2000),
            "fresh-low": record("fresh-low", _dt.timedelta(hours=1), 2),
            "stale": record("stale", _dt.timedelta(days=8), 99999),
        }

        items = build_creator_hot_items(archive, now, ai_only=True)

        self.assertEqual([item["id"] for item in items], ["week-hot", "fresh-low"])
        self.assertGreater(items[0]["creator_hot_score"], items[1]["creator_hot_score"])

    def test_build_creator_hot_items_includes_manual_wechat_self_media(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-07-02T12:30:00+00:00")
        archive = {
            "rabbit": {
                "id": "rabbit",
                "site_id": RABBIT_PROFESSOR_WECHAT_SITE_ID,
                "site_name": "兔教授是我",
                "source": "公众号：兔教授是我",
                "title": "实测 Claude Science 写文献综述：它强在哪儿？",
                "url": "https://mp.weixin.qq.com/s/zXN92yhSewXnKijZhJddUA",
                "published_at": "2026-07-02T09:54:30Z",
                "first_seen_at": now.isoformat(),
                "last_seen_at": now.isoformat(),
                "summary": "Claude Science 写文献综述，查 PubMed 并核验 DOI/PMID。",
                "creator_metrics": {"likes": 0, "comments": 0, "collects": 0, "shares": 0},
                "ai_is_related": True,
                "ai_score": 0.9,
            }
        }

        items = build_creator_hot_items(archive, now, ai_only=True)

        self.assertEqual([item["id"] for item in items], ["rabbit"])
        self.assertEqual(items[0]["source_tier"], "self_media")

    def test_parse_tikhub_xiaohongshu_accepts_millisecond_api_time(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-22T01:30:00+00:00")
        published = now - _dt.timedelta(hours=2)
        payload = {
            "data": {
                "items": [
                    {
                        "id": "67934b0c00000000180190e6",
                        "desc": "毫秒时间的 AI 笔记",
                        "create_time": int(published.timestamp() * 1000),
                        "user": {"nickname": "毫秒时间作者"},
                    }
                ]
            }
        }

        items = parse_tikhub_xiaohongshu_items(payload, now=now, keyword="AI", limit=5)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].published_at, published)

    def test_parse_tikhub_xiaohongshu_rejects_future_api_time_and_uses_note_id(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-22T01:30:00+00:00")
        note_time = now - _dt.timedelta(hours=1)
        note_id = f"{int(note_time.timestamp()):x}00000000180190e6"
        payload = {
            "data": {
                "items": [
                    {
                        "id": note_id,
                        "desc": "未来 API 时间应回退 note_id",
                        "create_time": int((now + _dt.timedelta(minutes=1)).timestamp()),
                        "user": {"nickname": "未来时间作者"},
                    }
                ]
            }
        }

        items = parse_tikhub_xiaohongshu_items(payload, now=now, keyword="AI", limit=5)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].published_at, note_time)

    def test_fetch_tikhub_xiaohongshu_enforces_exact_seven_day_boundary(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-22T01:30:00+00:00")
        cutoff = now - _dt.timedelta(days=7)
        boundary_note_id = f"{int(cutoff.timestamp()):x}00000000180190e6"
        stale_note_id = f"{int((cutoff - _dt.timedelta(seconds=1)).timestamp()):x}00000000180190e6"

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def get(self, url, **kwargs):
                if "/web_v3/fetch_search_notes" in url:
                    return FakeResponse({"data": {"items": []}})
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {"id": stale_note_id, "desc": "超过七天一秒", "user": {"nickname": "旧帖"}},
                                {"id": "not-a-timestamp", "desc": "无法确认时间", "user": {"nickname": "未知时间"}},
                                {"id": boundary_note_id, "desc": "恰好七天", "user": {"nickname": "边界帖"}},
                            ]
                        }
                    }
                )

        items, diagnostics = fetch_tikhub_search(
            FakeSession(),
            api_key="test",
            query="AI",
            now=now,
            max_results=10,
            platforms=["xiaohongshu"],
        )

        self.assertEqual([item.meta["post_id"] for item in items], [boundary_note_id])
        self.assertEqual(items[0].published_at, cutoff)
        self.assertEqual(diagnostics["skipped_stale_count"], 1)
        self.assertEqual(diagnostics["skipped_missing_published_at_count"], 1)

    def test_fetch_tikhub_xiaohongshu_drops_old_note_id_when_api_time_missing(self):
        import datetime as _dt

        now = _dt.datetime.fromisoformat("2026-06-21T16:00:00+00:00")
        recent_ts = int((now - _dt.timedelta(days=1)).timestamp())
        recent_note_id = f"{recent_ts:x}00000000180190e6"
        old_note_id = "67934b0c00000000180190e6"
        future_ts = int((now + _dt.timedelta(seconds=1)).timestamp())
        future_note_id = f"{future_ts:x}00000000180190e6"

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def get(self, url, **kwargs):
                if "/web_v3/fetch_search_notes" in url:
                    return FakeResponse({"data": {"items": []}})
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {
                                    "id": old_note_id,
                                    "note_card": {
                                        "display_title": "一月旧 AI 大模型合集",
                                        "user": {"nickname": "旧帖作者"},
                                    },
                                },
                                {
                                    "id": future_note_id,
                                    "note_card": {
                                        "display_title": "未来时间的 AI 笔记",
                                        "user": {"nickname": "异常时间作者"},
                                    },
                                },
                                {
                                    "id": recent_note_id,
                                    "note_card": {
                                        "display_title": "今天的 AI Agent 笔记",
                                        "user": {"nickname": "小红书AI"},
                                    },
                                },
                            ]
                        }
                    }
                )

        items, diagnostics = fetch_tikhub_search(
            FakeSession(),
            api_key="test",
            query="AI",
            now=now,
            max_results=1,
            platforms=["xiaohongshu"],
        )

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].meta["post_id"], recent_note_id)
        self.assertEqual(items[0].published_at, _dt.datetime.fromtimestamp(recent_ts, tz=timezone.utc))
        self.assertEqual(diagnostics["skipped_stale_count"], 1)
        self.assertEqual(diagnostics["skipped_missing_published_at_count"], 1)

    def test_fetch_tikhub_search_calls_both_platforms(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def __init__(self):
                self.calls = []

            def post(self, url, **kwargs):
                self.calls.append(("POST", url, kwargs))
                return FakeResponse(
                    {
                        "data": [
                            {
                                "aweme_info": {
                                    "aweme_id": "douyin1",
                                    "desc": "OpenAI Agent 发布",
                                    "author": {"nickname": "抖音AI"},
                                }
                            }
                        ]
                    }
                )

            def get(self, url, **kwargs):
                self.calls.append(("GET", url, kwargs))
                if "/web_v3/fetch_search_notes" in url:
                    return FakeResponse(
                        {
                            "data": {
                                "items": [
                                    {
                                        "id": "69f53e8100000000180190e6",
                                        "note_card": {
                                            "display_title": "Web 端 AI 工具更新",
                                            "user": {"nickname": "小红书Web"},
                                        },
                                    }
                                ]
                            }
                        }
                    )
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {
                                    "id": "69f53e8000000000180190e6",
                                    "note_card": {
                                        "display_title": "大模型工具更新",
                                        "user": {"nickname": "小红书AI"},
                                    },
                                }
                            ]
                        }
                    }
                )

        session = FakeSession()
        items, diagnostics = fetch_tikhub_search(
            session,
            api_key="test",
            query="AI",
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            max_results=4,
            platforms=["douyin", "xiaohongshu"],
        )
        self.assertEqual([item.site_id for item in items], ["tikhub_douyin", "tikhub_xiaohongshu", "tikhub_xiaohongshu"])
        self.assertEqual([item.meta["search_surface"] for item in items], [
            "douyin_general_v2",
            "xiaohongshu_app_v2",
            "xiaohongshu_web_v3",
        ])
        self.assertEqual([call[0] for call in session.calls], ["POST", "GET", "GET"])
        self.assertEqual(session.calls[0][2]["json"]["sort_type"], "1")
        self.assertEqual(session.calls[0][2]["json"]["publish_time"], "7")
        self.assertIn("/api/v1/xiaohongshu/app_v2/search_notes", session.calls[1][1])
        self.assertEqual(session.calls[1][2]["params"]["sort_type"], "popularity_descending")
        self.assertEqual(session.calls[1][2]["params"]["time_filter"], "一周内")
        self.assertIn("/api/v1/xiaohongshu/web_v3/fetch_search_notes", session.calls[2][1])
        self.assertEqual(session.calls[2][2]["params"]["sort"], "popularity_descending")
        self.assertEqual(diagnostics["mapped_item_count"], 3)

    def test_fetch_tikhub_search_falls_back_to_xiaohongshu_web_v3(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append(("GET", url, kwargs))
                if "/app_v2/search_notes" in url:
                    return FakeResponse({"data": {"items": []}})
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {
                                    "id": "69f53e8200000000180190e6",
                                    "note_card": {
                                        "display_title": "AI 工作流笔记",
                                        "user": {"nickname": "Web V3 用户"},
                                    },
                                }
                            ]
                        }
                    }
                )

        session = FakeSession()
        items, diagnostics = fetch_tikhub_search(
            session,
            api_key="test",
            query="AI",
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            max_results=1,
            platforms=["xiaohongshu"],
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].site_id, "tikhub_xiaohongshu")
        self.assertEqual([call[1] for call in session.calls], [
            "https://api.tikhub.io/api/v1/xiaohongshu/app_v2/search_notes",
            "https://api.tikhub.io/api/v1/xiaohongshu/web_v3/fetch_search_notes",
        ])
        self.assertEqual(diagnostics["requests"][0]["fallback_reason"], "no_items_mapped_try_web_v3")

    def test_fetch_tikhub_search_dedupes_xiaohongshu_app_and_web_results(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def __init__(self):
                self.calls = []

            def get(self, url, **kwargs):
                self.calls.append(("GET", url, kwargs))
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {
                                    "id": "69f53e8300000000180190e6",
                                    "note_card": {
                                        "display_title": "同一条 AI 笔记",
                                        "user": {"nickname": "同一作者"},
                                    },
                                }
                            ]
                        }
                    }
                )

        session = FakeSession()
        items, diagnostics = fetch_tikhub_search(
            session,
            api_key="test",
            query="AI",
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            max_results=4,
            platforms=["xiaohongshu"],
        )
        self.assertEqual(len(items), 1)
        self.assertEqual([call[1] for call in session.calls], [
            "https://api.tikhub.io/api/v1/xiaohongshu/app_v2/search_notes",
            "https://api.tikhub.io/api/v1/xiaohongshu/web_v3/fetch_search_notes",
        ])
        self.assertEqual(diagnostics["requests"][0]["appended_item_count"], 1)
        self.assertEqual(diagnostics["requests"][1]["mapped_item_count"], 1)
        self.assertEqual(diagnostics["requests"][1]["appended_item_count"], 0)

    def test_fetch_tikhub_search_keeps_app_results_when_web_surface_fails(self):
        class FakeResponse:
            def __init__(self, payload=None, status_code=200):
                self.payload = payload or {}
                self.status_code = status_code

            def raise_for_status(self):
                if self.status_code >= 400:
                    import requests

                    raise requests.HTTPError(f"{self.status_code} error", response=self)
                return None

            def json(self):
                return self.payload

        class FakeSession:
            def get(self, url, **kwargs):
                if "/web_v3/fetch_search_notes" in url:
                    return FakeResponse(status_code=400)
                return FakeResponse(
                    {
                        "data": {
                            "items": [
                                {
                                    "id": "69f53e8400000000180190e6",
                                    "note_card": {
                                        "display_title": "App 端 AI 笔记",
                                        "user": {"nickname": "App 用户"},
                                    },
                                }
                            ]
                        }
                    }
                )

        items, diagnostics = fetch_tikhub_search(
            FakeSession(),
            api_key="test",
            query="AI",
            now=__import__("datetime").datetime.fromisoformat("2026-05-03T01:00:00+00:00"),
            max_results=4,
            platforms=["xiaohongshu"],
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].meta["search_surface"], "xiaohongshu_app_v2")
        self.assertEqual(diagnostics["successful_request_count"], 1)
        self.assertEqual(diagnostics["request_error_count"], 1)
        self.assertEqual(diagnostics["requests"][1]["surface"], "xiaohongshu_web_v3")
        self.assertEqual(diagnostics["requests"][1]["status_code"], 400)


if __name__ == "__main__":
    unittest.main()
