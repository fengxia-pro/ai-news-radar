"""Collection dates do not create publication dates or paid excerpts."""
from datetime import datetime, timedelta, timezone

from scripts import update_news as news


def test_public_links_without_publication_time_keep_collection_order(tmp_path):
    now = datetime(2026, 12, 25, 3, tzinfo=timezone.utc)
    url = "https://mp.weixin.qq.com/s/" + "k" * 22
    candidate = {
        "site_id": news.SLOW_PROFESSOR_WECHAT_SITE_ID,
        "url": url, "title": "付费示例", "summary": "",
        "article_type": "微信付费阅读", "date_status": "collected_only",
        "date_label": "2026-12-25 收录", "first_seen_at": news.iso(now), "published_at": None,
    }
    previous = {"items": [dict(candidate, title="较早发布", url=url.replace("kk", "zz"),
                               published_at=news.iso(now - timedelta(hours=1)), date_status="known"),
                          candidate]}
    for days in (0, 1, 9):
        later = now + timedelta(days=days)
        previous = news.build_slow_professor_payload(
            [], [], now=later, generated_at=news.iso(later), existing_payload=previous,
            approved_path=tmp_path / "empty.json",
        )
        first = previous["items"][0]
        assert first["url"] == url and not first.get("published_at")
        assert not first["is_recent_7d"] and not first["is_recent_3d"]
        assert first["first_seen_at"] == candidate["first_seen_at"]
        assert not first["summary"] and first["article_type"] == "微信付费阅读"
        assert sum(row.get("url") == url for row in previous["items"]) == 1
