"""Reader checks use synthetic fixtures. They never contact production."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import re

import pytest

from scripts import public_snapshot as p, public_transport, verify_pages, update_news, public_feeds


def test_production_versions_match_local_cli():
    lock = Path("requirements-public.lock").read_text("utf8").splitlines()
    install = Path("requirements.txt").read_text("utf8").splitlines()
    assert {x.split()[0] for x in lock if "==" in x} == {x for x in install if "==" in x}
    assert all(re.search(r"--hash=sha256:[a-f0-9]{64}", x) for x in lock if "==" in x)


@pytest.mark.parametrize("field", ["api_token", "private_email", "mailbox", "session_cookie", "API_SECRET"])
def test_nested_restricted_fields_not_permitted(field):
    with pytest.raises(ValueError):
        p.safe_tree([{"summary":{field:"withheld"}}])


def test_successful_connection_with_no_priority_items_keeps_previous_date():
    older = "2026-02-01T04:00:00Z"
    prior = {"sites":[{"site_id":"grant_nsfc","ok":True,"item_count":4}],"generated_at":older}
    entry = {"generated_at":"2026-02-02T04:00:00Z","sites":[
        {"site_id":"grant_nsfc","site_name":"基金委","ok":True,"item_count":0}]}
    status = p.public_status(entry, prior)
    assert status["critical_failures"] == ["基金委"]
    assert status["sites"][0]["last_success_at"] == older
    assert p.public_status(entry,status)["sites"][0]["last_success_at"] == older
    entry["sites"][0]["item_count"] = 5
    assert p.public_status(entry,status)["sites"][0]["last_success_at"] == entry["generated_at"]


def test_reader_parameters_are_not_article_identifiers():
    canonical = "https://mp.weixin.qq.com/s?mid=42&idx=1"
    assert p.public_article_url(canonical + "&sessionid=example&wxdesk_comment_id=3") == canonical
    other = "https://example.org/edition?sessionid=example"
    assert p.public_article_url(other) == other
    assert not p.http_url(other)
    assert p.http_url("https://example.org/sk-hynix-memory-chips-new-market-report.html")
    assert not p.http_url("https://example.org/?signature=example")


def test_cached_state_limited_and_revalidated(tmp_path):
    raw = tmp_path/"inputs"
    cache = tmp_path/"cache"
    raw.mkdir()
    for name in p.PUBLIC:
        p.save(raw,Path(name).stem,{})
    at = "2026-02-01T04:00:00Z"
    one = {"id":"1","title":"Public announcement","source":"Publisher","site_id":"official_ai",
           "url":"https://example.org/item","first_seen_at":at}
    private = {**one,"id":"2","site_id":"private"}
    p.save(raw,"latest-24h",{"generated_at":at})
    p.save(raw,"latest-24h-all",{"items_all_raw":[one]})
    p.save(raw,"archive",{"items":[{**one,"comments":"local"},private]})
    p.save(raw,"title-zh-cache",{one["title"]:"公开发布","other":"其他"})
    p.remember(raw,cache)
    assert len(p.load(cache,"archive")["items"]) == 1
    assert "comments" not in p.load(cache,"archive")["items"][0]
    assert p.load(cache,"title-zh-cache")=={one["title"]:"公开发布"}
    p.save(raw,"title-zh-cache",{})
    p.prepare(raw,tmp_path/"edition-one",cache)
    assert p.load(raw,"title-zh-cache")[one["title"]]=="公开发布"
    p.save(cache,"title-zh-cache",{"other":"错误"})
    p.prepare(raw,tmp_path/"edition-two",cache)
    assert "other" not in p.load(raw,"title-zh-cache")
    assert p.load(raw,"archive")["items"][0]["first_seen_at"]==at


def test_website_checks_ignore_successful_push_if_reader_is_old_or_mixed():
    at=datetime.now(timezone.utc).isoformat()
    news={"generated_at":at,"total_items":1,"items":[{"title":"一条新闻","url":"https://example.org"}]}
    status={"generated_at":at,"items_in_24h":1,"rss_opml":{"ok_feeds":1}}
    def fixture(path):
        if path=="data/latest-24h.json":
            return json.dumps(news)
        if path=="data/source-status.json":
            return json.dumps(status)
        return Path(path+"index.html" if path in ("","app/") else path).read_text("utf8")
    assert verify_pages.verify(at,fixture)
    status["generated_at"]=(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()
    with pytest.raises(ValueError):
        verify_pages.verify(at,fixture)
    status["generated_at"]=news["generated_at"]=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
    with pytest.raises(ValueError):
        verify_pages.verify(news["generated_at"],fixture)


def test_public_request_policy_validates_all_returned_addresses_without_sending_requests():
    def stub(*addresses):
        return lambda *args,**kwargs:[(0,0,0,'',(x,443)) for x in addresses]
    public = "https://example.org/guide"
    assert public_transport.public_host(public,stub("1.1.1.1"))=="example.org"
    assert public_transport.public_host(public,stub("1.1.1.1","127.0.0.1")) is None
    assert public_transport.public_host(public,stub("::1")) is None
    transient = stub("198.18.1.5")
    assert public_transport.public_host(public,transient) is None
    assert public_transport.public_host(public,transient,desktop=True) == "example.org"
    assert public_transport.public_host("https://198.18.1.5",transient,desktop=True) is None
    assert public_transport.public_host(public,stub("10.0.1.1"),desktop=True) is None
    for url in ("file:///preview", "https://localhost/","https://example.org:8081/",
                "https://name@example.org/","https://example.local/"):
        assert public_transport.public_host(url,stub("1.1.1.1")) is None


def test_public_mode_rechecks_input_file_even_if_preprocessor_is_skipped(monkeypatch,tmp_path):
    monkeypatch.setattr(update_news,"_PUBLIC_MODE",True)
    monkeypatch.setattr(public_feeds,"APPROVED",{})
    sample=tmp_path/"fixture.opml"
    sample.write_text('<opml><outline title="Example" xmlUrl="https://example.org/unknown"/></opml>',"utf8")
    assert not update_news.parse_opml_subscriptions(sample)


def test_unrelated_headlines_never_share_translations_because_of_one_homepage(monkeypatch):
    monkeypatch.setattr(update_news,"_PUBLIC_MODE",True)
    rows=[{"title":"Different article on the same homepage","url":"https://example.org/"},
          {"title":"前一天的另一篇文章","url":"https://example.org/"}]
    result,_,_=update_news.add_bilingual_fields(rows,rows,None,{},0)
    assert result[0]["title_en"]==rows[0]["title"]
    assert result[0]["title_zh"] is None


def test_journal_uses_published_date_even_when_a_more_recent_update_is_available():
    source = {"site_id":"grant_fundamental_research","site_name":"Fundamental Research",
              "source":"Journal","url":"https://example.org/feed.xml","source_type":"journal","max_items":5}
    now = datetime(2026,12,18,tzinfo=timezone.utc)
    xml = b"""<feed xmlns="http://www.w3.org/2005/Atom">
    <entry><title>Research funding</title><link href="https://example.org/a"/>
    <published>2026-12-11T04:01:02Z</published><updated>2026-12-17T03:02:01Z</updated></entry>
    <entry><title>Review methods</title><link href="https://example.org/b"/>
    <updated>2026-12-16T05:02:01Z</updated></entry></feed>"""
    items = update_news.parse_grant_policy_feed_items(xml,source,now)
    assert {x.url:x.published_at for x in items} == {
        "https://example.org/a":datetime(2026,12,11,4,1,2,tzinfo=timezone.utc),
        "https://example.org/b":datetime(2026,12,16,5,2,1,tzinfo=timezone.utc),
    }
