"""Contract for the free daily edition. Fixtures contain no user settings."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import re
import shutil
import xml.etree.ElementTree as ET
from types import SimpleNamespace

import pytest
import yaml

from scripts import public_feeds, public_snapshot as p, news_titles as titles, update_news as u

DATA = Path("data")
NOW = datetime(2026, 12, 18, 3, 30, tzinfo=timezone.utc)


def test_private_subscriptions_and_names_never_reach_collector(monkeypatch):
    public = "https://example.org/feed"
    key = public_feeds.hashlib.sha256(public.encode()).hexdigest()
    monkeypatch.setattr(public_feeds, "APPROVED", {key: "公开来源"})
    clean, ok, denied = public_feeds.approved_opml((
        '<opml><outline title="私人备注" htmlUrl="https://example.org/private" xmlUrl="' + public + '"/>'
        '<outline xmlUrl="https://example.org/unknown"/></opml>').encode())
    assert (ok, denied) == (1, 1)
    assert ET.fromstring(clean).find(".//outline").attrib == {"text": "公开来源", "title": "公开来源", "type": "rss", "xmlUrl": public}
    with pytest.raises(ValueError):
        public_feeds.approved_opml(b"<!DOCTYPE opml><opml/>")


def test_original_address_and_error_details_never_reach_public_status():
    data = {"generated_at": NOW.isoformat(), "rss_opml": {"enabled": True, "feeds": [{"feed_url": "private"}],
            "failed_feeds": ["private"], "replaced_feeds": [{"from": "private"}]},
            "sites": [{"site_id": "grant_nsfc", "site_name": "国自然", "ok": False, "error": "403 private",
                      "source_url": "private"}], "agentmail": {"subject": "private"}}
    out = p.public_status(data, {"generated_at": (NOW-timedelta(days=1)).isoformat(),
                                "sites": [{"site_id": "grant_nsfc", "ok": True}]})
    assert "private" not in json.dumps(out)
    assert out["critical_failures"] == ["国自然"]
    assert out["sites"][0]["last_success_at"] == (NOW-timedelta(days=1)).isoformat()
    assert out["rss_opml"]["failed_feeds"] == 1
    assert out["rss_opml"]["replaced_feeds"] == 1
    assert out == p.public_status(out, out)


@pytest.mark.parametrize("value", [{"feed_url": "details"}, {"authorization": "private"},
                                   {"error": "raw exception"}, {"url": "file:///unavailable"},
                                   {"url": "https://example.org/?token=example"}, {"title": "reader@example.org"}])
def test_unpublishable_data_is_blocked(value):
    with pytest.raises(ValueError):
        p.safe_tree({"items": [value]})


@pytest.mark.parametrize("site,url", [("opmlrss", "https://example.org/?key=sample"), ("mail", "https://example.org"),
                                      ("socialdata_x", "https://example.org"), ("techurls", "https://example.org/?auth=demo")])
def test_unsafe_inputs_do_not_reach_translation(site, url):
    rows = [dict(site_id=site, url=url, title="Public example title")]
    assert not p.allowed_public_item(site,url,rows[0]["title"],"Demo")
    titles.translate_public_titles(rows, {}, lambda _: pytest.fail("unexpected external call"))


def test_time_coverage():
    assert p.date_label({"published_at": NOW.isoformat()}, NOW) == "published"
    assert p.date_label({"first_seen_at": NOW.isoformat()}, NOW) == "discovered"
    assert p.date_label({"published_at": (NOW+timedelta(hours=1)).isoformat()}, NOW) == "unverified"
    assert p.date_label({"published_at": (NOW-timedelta(days=2)).isoformat()}, NOW) == "unverified"


def test_translations_preserve_order_names_and_versions():
    batch = ["Gemini 2.5 in Xcode", "Working with Claude Code"]
    assert not titles.decode_group(batch, "[102] 内容二\n[101] 内容一")
    assert not titles.decode_group(batch, "[101] 内容一")
    assert not titles.clean_translation(batch[0], "Gemini 3.5 新版")
    assert titles.clean_translation("$1.2 billion", "12 亿美元") == "12 亿美元"
    assert titles.decode_group(batch, "[101] 双子座 2.5 支持 Xcode\n[102] 使用克劳德代码") == {
        batch[0]: "Gemini 2.5 支持 Xcode", batch[1]: "使用Claude Code"}


def test_free_translation_batches_limit_requests_reuse_cache_and_retain_original():
    items = [dict(title="Update number " + str(i), site_id="official_ai", url="https://example.org") for i in range(105)]
    calls = []
    def translate(packet):
        calls.append(packet)
        return packet.replace("Update number ", "版本更新 ")
    cache = {}
    summary = titles.translate_public_titles(items*2, cache, translate)
    assert summary["added"] == 105 and len(calls) == 14
    assert titles.translate_public_titles(items, cache, translate)["attempts"] == 0
    titles.project(items, cache)
    assert all(x["title_zh"] == "版本更新 " + str(i) and x["title_en"] == x["title"] for i,x in enumerate(items))
    missing = titles.translate_public_titles(items, {}, lambda _: None)
    assert missing["attempts"] == 3 and missing["remaining"] == 105


def test_outage_preserves_the_previous_dates_not_the_current_time():
    new = {"generated_at": NOW.isoformat(),"items":[{"site_id":"grant_qstheory","url":"https://example.org/current"}],
           "sources":[{"site_id":"grant_nsfc_guides","ok":False}]}
    when = (NOW-timedelta(days=2)).isoformat()
    old = {"generated_at": (NOW-timedelta(days=1)).isoformat(),"items":[
        {"site_id":"grant_nsfc_guides","url":"https://example.org/earlier","retained_at":when}]}
    p.preserve_sources("latest-grants-24h",new,old,{"sites":[]})
    assert new["total_items"]==2 and new["items"][1]["retained_at"]==when
    p.preserve_sources("latest-grants-24h",new,old,{"sites":[]})
    assert len(new["items"])==2


def test_failed_daily_source_history_is_outside_the_daily_count():
    old={"generated_at":NOW.isoformat(),"items":[{"site_id":"official_ai","url":"https://example.org","title":"Old","title_zh":"旧文"}]}
    status={"failed_sites":["official_ai"]}
    p.keep_previous_heads(old,{},status)
    assert status["previous_headlines"]["official_ai"]["items"][0]["title"]=="旧文"
    assert "items" not in status


def test_journal_month_does_not_imply_a_publication_day():
    doc = {"DOI":"10.1016/j.fmre.2026.000001","title":["Test title"],"container-title":["Fundamental Research"],
           "issued":{"date-parts":[[2026,12]]}}
    response = SimpleNamespace(raise_for_status=lambda:None, json=lambda:{"message":{"items":[doc,doc,
        {**doc,"DOI":"10.1016/j.fmre.2026.000002", "container-title":["Another Journal"]}]}})
    session = SimpleNamespace(get=lambda *a,**kw:response)
    rows = u.crossref_issue_alternative(session, {"site_id":"grant_fundamental_research","site_name":"Fundamental Research"},NOW)
    assert len(rows)==1 and rows[0].published_at is None
    record = u.grant_policy_record_from_raw(rows[0],NOW)
    assert record["published_at"] is None and record["grant_date_label"].startswith("2026-12")


def test_github_indices_use_only_the_expected_repository_path():
    source = next(s for s in u.GITHUB_PROJECT_SOURCES if s["site_id"]=="github_weekly")
    calls = []
    def get(url,**kwargs):
        calls.append(url)
        return SimpleNamespace(raise_for_status=lambda:None, text="[A](docs/issue-2.md) [B](docs/issue-31.md) [C](https://example.org/issue-999.md)")
    result = u.fetch_github_source_markdowns(SimpleNamespace(get=get),source)
    assert len(result)==2 and result[0][0].endswith("/issue-31.md")
    assert all(link.startswith("https://raw.githubusercontent.com/ruanyf/weekly/master/") for link in calls)


def test_default_workflow_is_free_and_uses_distinct_roles():
    raw=Path(".github/workflows/update-news.yml").read_text(encoding="utf-8")
    workflow=yaml.load(raw,Loader=yaml.BaseLoader)
    assert workflow["on"]["schedule"]==[{"cron":"17 13 * * *"}]
    assert workflow["permissions"]=={"contents":"read"}
    jobs=workflow["jobs"]
    assert jobs["publish"]["permissions"]=={"contents":"write"}
    assert jobs["verify"]["permissions"]["contents"]=="read"
    assert re.findall(r"secrets\.(\w+)",raw)==["FOLLOW_OPML_B64","RADAR_INBOX_ORIGIN","RADAR_INBOX_READER"]
    steps=jobs["collect"]["steps"]
    checks=[step for step in steps if "RADAR_INBOX_READER" in step.get("env",{})]
    assert len(checks)==1
    read=checks[0]
    assert set(read["env"])=={"RADAR_INBOX_READER","RADAR_INBOX_ORIGIN"}
    assert read["if"]=="github.repository == 'fengxia-pro/ai-news-radar' && github.event_name == 'schedule'"
    assert read["run"]=='python -I -S -B scripts/approved_inbox.py "$RUNNER_TEMP/approved-inbox.json"'
    assert read["continue-on-error"]=="true"
    assert "github.ref == 'refs/heads/master'" in jobs["collect"]["if"]
    assert raw.index(read["run"]) < raw.index("pip install")
    assert raw.index("approved_inbox.py check") < raw.index("public_snapshot.py export")
    assert "RADAR_INBOX" not in raw.split("  publish:",1)[1]
    assert "git add data/" not in raw and "git add -f" not in raw and "git push --force" not in raw
    assert "TIKHUB_API_KEY" not in raw and "AGENTMAIL" not in raw
    for action in re.findall(r"uses: (\S+)", raw):
        assert re.fullmatch(r"actions/[\w/-]+@[a-f0-9]{40}", action)


def test_publication_refuses_stale_empty_mixed_or_additional_files(tmp_path):
    for name in p.PUBLIC:
        shutil.copyfile(DATA/name,tmp_path/name)
    obj=p.load(tmp_path,"latest-24h")
    when=p.stamp(obj["generated_at"])
    p.check_public(tmp_path,now=when)
    with pytest.raises(ValueError):
        p.check_public(tmp_path,now=when+timedelta(hours=3))
    with pytest.raises(ValueError):
        p.check_public(tmp_path,now=when-timedelta(minutes=8))
    with pytest.raises(ValueError):
        p.check_public(tmp_path,DATA,now=when)
    p.save(tmp_path,"daily-brief",{**p.load(tmp_path,"daily-brief"),"items":[]})
    with pytest.raises(ValueError):
        p.check_public(tmp_path,now=when)
    (tmp_path/"unapproved.json").write_text("{}",encoding="utf-8")
    with pytest.raises(ValueError,match="Unexpected"):
        p.check_public(tmp_path,now=when)
