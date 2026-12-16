"""Official grant meeting lists, dates, duplicates and independent fallbacks."""
from datetime import datetime, timezone
from types import SimpleNamespace

from scripts import update_news as feed

NOW = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
SRC = next(s for s in feed.GRANT_POLICY_SOURCES if s["site_id"] == "grant_shuangqing")


def row(number=483, path="/p1/3381/2821/147578.html", date="2026-12-15", text="研讨会"):
    return f'<li><div><a href="{path}">第{number}期双清论坛“{text}”</a></div><div>{date}</div></li>'


def test_forum_requires_public_reports_and_separate_dates():
    page = "".join([
        "<li><a href='/p1/4086/sqlt.html'>双清论坛</a></li>",
        row(text="2026-10-10 举行"), row(483, "/p1/3381/2821/100.html"), row(475),
        row(479, "https://offsite.invalid/p1/3381/2821/800.html"),
        row(470, "/p1/3381/2821/801.html", date="2026-12-22"),
        row(469, "/p1/3381/2821/802.html", date=""),
        row(468, "/p1/3381/2821/803.html", date="2026-11-31"),
        row(467, "/p1/3381/2821/805.html", date="2026-11-25", text="论坛").replace("双清论坛","学术会议"),
        row(481, "/p1/3381/2821/804.html", date="2026-12-07", text="青年论坛"),
    ])
    result = feed.parse_shuangqing_items(page, SRC, NOW)
    assert len(result) == 2 and result[0].title.startswith("第483期双清论坛")
    assert feed.iso(result[0].published_at) == "2026-12-14T16:00:00Z"
    assert result[0].url == "https://www.nsfc.gov.cn/p1/3381/2821/147578.html"
    assert result[1].meta["grant_source_type"] == "conference"


def test_encoded_news_and_empty_official_page():
    def load(html):
        return SimpleNamespace(get=lambda *a, **kw: SimpleNamespace(
            content=html.encode("utf8"), raise_for_status=lambda: None))
    items, status = feed.fetch_grant_policy_source(load(row()), SRC, NOW)
    assert status["ok"] and len(items) == 1
    items, status = feed.fetch_grant_policy_source(load("<p>not available</p>"), SRC, NOW)
    assert not items and status["candidate"] and not status["ok"]


def test_old_meetings_keep_original_check_date_even_after_two_outages():
    success = "2026-12-15T10:00:00Z"
    older = {"generated_at":success, "items":[{"site_id":"grant_xssc","url":"https://xssc.ac.cn/#/meeting-A"},
                                             {"site_id":"grant_xssc","url":"https://xssc.ac.cn/#/meeting-B"}],
             "sources":[{"site_id":"grant_xssc","ok":True}]}
    for stamp in ["2026-12-16T12:00:00Z", "2026-12-17T12:00:00Z"]:
        target = {"generated_at":stamp, "items":[{"site_id":"grant_nsfc","url":"same"},
                  {"site_id":"grant_shuangqing","url":"same"}], "sources":[
                  {"site_id":"grant_xssc","ok":False,"item_count":0},
                  {"site_id":"grant_shuangqing","ok":True,"item_count":1}]}
        feed.retain_meeting_history(target,older,stamp)
        assert target["total_items"] == 3
        assert target["sources"][0]["last_success_at"] == success
        assert target["sources"][0]["retained"] == 2
        assert target["sources"][1]["last_success_at"] == stamp
        assert len([i for i in target["items"] if i.get("meeting_cached_at") == success]) == 2
        older=target

def test_homepage_news_separate_from_upcoming_notices_and_offsite_text():
    src = next(s for s in feed.GRANT_POLICY_SOURCES if s["site_id"] == "grant_xssc_news")
    first = dict(id="f" * 32, docName="香山科学会议第805次在北京召开", docDate=1792468800000)
    older = {**first, "id": "a" * 32, "docName": "香山科学会议第804次召开", "docDate": 1792382400000}
    rows = [older, first, first, {**first, "id": "b" * 32, "docName": "香山科学会议将于10月召开"},
            {**first, "id": "outside/other"}, {**first, "id": "d"*32, "docDate": None},
            {**first, "id": "e"*32, "docName": "其他学术会议"},
            {**first, "id": "1"*32, "docDate": 1900048800000}]
    items = feed.parse_xssc_news_items(rows, src, NOW)
    assert [s.title for s in items] == [first["docName"], older["docName"]]
    assert items[0].url.endswith("#/xsscNew/detailsNew/" + first["id"])
    assert items[0].meta["grant_topic"] == "会后报道"
    payload = feed.build_grant_policy_payload(items, [], generated_at=feed.iso(NOW), window_hours=24, now=NOW)
    assert {x["url"] for x in payload["items"]} == {x.url for x in items}


def test_missing_homepage_reports_do_not_block_announcements_or_nsfc():
    src = next(s for s in feed.GRANT_POLICY_SOURCES if s["site_id"] == "grant_xssc_news")
    client = SimpleNamespace(post=lambda url, **opts: SimpleNamespace(
        json=lambda: [], raise_for_status=lambda: None))
    items, status = feed.fetch_grant_policy_source(client, src, NOW)
    assert not items and status["ok"] is False
    old = {"generated_at": "2026-12-01T02:00:00Z",
           "sources": [{"site_id": "grant_xssc_news", "ok": True}],
           "items": [{"site_id": "grant_xssc_news", "url": "report"}]}
    active = {"sources": [status, {"site_id": "grant_xssc", "ok": True, "item_count": 1},
                           {"site_id": "grant_shuangqing", "ok": True, "item_count": 1}],
              "items": [{"site_id": "grant_xssc", "url": "notice"},
                        {"site_id": "grant_shuangqing", "url": "forum"}]}
    feed.retain_meeting_history(active, old, feed.iso(NOW))
    assert {i["url"] for i in active["items"]} == {"report", "notice", "forum"}
    assert status["cached"] and status["last_success_at"] == old["generated_at"]
    assert all(s["last_success_at"] == feed.iso(NOW) for s in active["sources"][1:])
