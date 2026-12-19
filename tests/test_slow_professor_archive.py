"""The WeChat archive keeps verified publications when the rolling feed is empty."""
from datetime import datetime, timedelta, timezone

from scripts import update_news as news


def archived(now, previous=None):
    return news.build_slow_professor_payload(
        [], [], generated_at=news.iso(now), now=now, existing_payload=previous,
    )


def test_december_backfill_survives_the_next_empty_feed():
    now = datetime(2026, 12, 19, 3, 0, tzinfo=timezone.utc)
    archive = archived(now)
    saved = {x["url"]: x for x in archive["items"]}
    base = "https://mp.weixin.qq.com/s/"
    assert len(saved) == archive["total_items"] >= 135
    assert saved[base + "0uQVAg-NdX85-9uAIBYSdA"]["published_at"] == "2026-08-27T23:16:26Z"
    assert saved[base + "XccKVz2Rs-F6DYZKuCb7Yg"]["published_at"] == "2026-12-18T21:30:00Z"
    assert saved[base + "Uhbq56SFOdtH7WIhqlBeZw"]["title"] == "国自然 B06 环境化学解析"
    assert saved[base + "FW9i_gNRCIpYPUKDwm4LUw"]["article_type"] == "微信付费阅读"
    assert saved[base + "Ce4GuW78X3PAp1RGzORmuQ"]["article_type"] == "图文"
    note = saved[base + "R91tNvDxEWpbW0fm-YiIUg"]
    assert note["article_type"] == "短文" and note["title_source"] == "opening_sentence"
    assert note["title"] == "坐地铁，咱们很少盯着窗外认路，抬头看一眼线路图就够了"
    assert saved[base + "-2tBjy2CxR6EWPyM_WlGDw"]["title"] == "组会之我的探案过程"
    for item in saved.values():
        if item["date_status"] != "verified_wechat":
            continue
        assert item["published_at"] and item["summary"] and item["article_theme"]
        assert item["title"] and "标题待核实" not in item["title"]
    following = archived(now + timedelta(days=8), archive)
    current = {x["url"]: x for x in following["items"]}
    assert saved.keys() <= current.keys()
    for url, item in saved.items():
        published = news.parse_iso(item["published_at"])
        if published and published <= now:
            assert current[url]["is_historical"] and not current[url]["is_recent_3d"]
            assert current[url]["title"] == item["title"]
            assert current[url]["first_seen_at"] == item["first_seen_at"]


def test_future_stamp_is_not_recent_and_old_pending_entry_cannot_win():
    now = datetime(2026, 12, 19, 3, 0, tzinfo=timezone.utc)
    url = "https://mp.weixin.qq.com/s/wVPwn7SoPPdgmM_c5MgjbA"
    cached = {"items": [{"site_id": news.SLOW_PROFESSOR_WECHAT_SITE_ID, "url": url,
                         "title": "标题待核实", "first_seen_at": "2026-09-26T01:00:00Z"}]}
    current = [i for i in archived(now, cached)["items"] if i["url"] == url]
    assert len(current) == 1
    assert current[0]["date_status"] == "verified_wechat" and current[0]["published_at"]
    assert current[0]["first_seen_at"] == cached["items"][0]["first_seen_at"]
    future = news.refresh_slow_professor_recency(
        {"published_at": news.iso(now + timedelta(hours=1))}, now
    )
    assert not future["is_recent_3d"] and not future["is_recent_7d"]
