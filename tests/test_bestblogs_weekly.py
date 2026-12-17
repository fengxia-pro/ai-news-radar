"""Offline fixtures for BestBlogs. Never call live news, translation or paid services."""
from datetime import datetime, timezone, timedelta
import json
import sys
import requests

from scripts import update_news as radar

NOW = datetime(2026, 12, 17, 9, tzinfo=timezone.utc)


def cover(n=117, title="走进现实", date="10-16", lang="zh"):
    href = f"/{'en/' if lang == 'en' else ''}newsletter/issue{n}"
    return f"""<a href="{href}">
      <span>第 {n} 期</span><h3 class="line-clamp-3">{title}</h3>
      <div class="line-clamp-3">大家好！欢迎阅读 BestBlogs.dev 第 {n} 期 AI 精选周刊。
      如何判断程序算得对不对？先用一个知道答案的例子做测试。
      欢迎内测 https://example.invalid/news。{'不应存到标题里。' * 600}</div>
      <span>{date}</span></a>"""


def edition(*args, **kwargs):
    return radar.bestblogs_issues(cover(*args, **kwargs))[0]


def test_headline_and_short_intro_not_whole_anchor():
    entry = edition()
    assert entry.title == "走进现实"
    assert entry.meta["summary"] == "如何判断程序算得对不对？先用一个知道答案的例子做测试。"
    assert entry.meta["date_label"] == "10-16"
    assert entry.published_at is None
    assert entry.url == "https://www.bestblogs.dev/zh/newsletter/issue117"
    assert entry.meta["issue"] == 117
    assert "问题" not in entry.title and len(entry.meta["summary"]) < 92


def test_filter_untrusted_or_broken_cards_and_use_verified_dates():
    assert not radar.bestblogs_issues(cover().replace('href="/', 'href="https://other.example/'))
    assert not radar.bestblogs_issues(cover().replace("h3", "span"))
    assert not radar.bestblogs_issues(cover(title="一段长长的整期通讯" * 100))
    assert not radar.bestblogs_issues(cover().replace("issue117", "issue117x"))
    assert edition(date="02-30").meta["date_label"] == ""
    with_time = cover().replace("<span>10-16</span>", '<time datetime="2026-11-20T05:00:00Z">本周</time>')
    assert radar.bestblogs_issues(with_time)[0].meta["date_label"] == "11-20"
    none = cover().replace("如何判断", "欢迎扫码内测，如何判断")
    assert radar.bestblogs_issues(none)[0].meta["summary"] == ""


def test_distinct_latest_ten_and_fallback_language():
    rows = radar.bestblogs_issues(cover() + "".join(cover(i) for i in range(115,127)))
    assert [r.meta["issue"] for r in rows] == list(range(126,116,-1))
    assert edition(title="BestBlogs.dev Issue #117: Into the Real World", lang="en").title == "Into the Real World"

    class Session:
        def get(self, url, **kwargs):
            if "/zh/" in url:
                raise requests.Timeout()
            response = requests.Response()
            response.status_code = 200
            response._content = cover(title="Issue #117: Into the Real World", lang="en").encode()
            return response

    rows = radar.fetch_bestblogs(Session(), NOW)
    assert rows[0].meta["lang"] == "en"
    assert rows[0].title == "Into the Real World"


def test_preserve_reviewed_notes_without_carrying_over_to_another_title(tmp_path):
    path = tmp_path / radar.BESTBLOGS_FILE
    def read():
        return json.loads(path.read_text("utf8"))
    first = edition()
    first.meta.update(guide="简短中文导读", title_en="Into the Real World")
    radar.write_bestblogs_weekly(path, [first], NOW)
    radar.write_bestblogs_weekly(path, [edition()], NOW)
    old = read()
    assert old["items"][0]["guide"] == "简短中文导读"
    assert "summary" not in old["items"][0]
    radar.write_bestblogs_weekly(path, [], NOW+timedelta(days=1))
    assert read()["items"] == old["items"]
    assert read()["last_success"] == old["last_success"] and read()["status"] == "retained"
    radar.write_bestblogs_weekly(path, [edition(116)], NOW+timedelta(days=1))
    assert read()["status"] == "retained" and read()["items"] == old["items"]
    radar.write_bestblogs_weekly(path, [edition(title="Into the Real World",lang="en")], NOW)
    assert read()["items"] == old["items"]
    radar.write_bestblogs_weekly(path, [edition(title="修改后的标题")], NOW)
    assert "guide" not in read()["items"][0]
    radar.write_bestblogs_weekly(path, [edition(n) for n in range(118,128)], NOW)
    assert [x["issue"] for x in read()["items"]] == list(range(127,117,-1))


def test_pipeline_splits_existing_archive_and_new_issues_before_daily_ranking(monkeypatch, tmp_path):
    """Exercise the actual snapshot writer, isolated from ALL external inputs."""
    def forbid(*args, **kwargs):
        raise AssertionError("no network in the fixture")
    monkeypatch.setattr(requests.Session,"request",forbid)
    monkeypatch.setattr(sys, "argv", ["update_news", "--output-dir", str(tmp_path), "--translate-max-new", "0"])
    monkeypatch.setattr(radar,"utc_now",lambda:NOW)
    for name in ["collect_grant_policy_sources","collect_github_project_sources"]:
        monkeypatch.setattr(radar, name, lambda *a, **kw: ([], []))
    for name in ["maybe_fetch_socialdata_updates","maybe_fetch_x_api_updates","maybe_fetch_tikhub_updates"]:
        monkeypatch.setattr(radar, name, lambda *a, **kw: ([], {"enabled":False}))
    monkeypatch.setattr(radar,"maybe_fetch_agentmail_digest",lambda *a,**kw:(None, {"enabled":False}))
    monkeypatch.setattr(radar,"fetch_waytoagi_recent_7d",lambda *a,**kw:{"updates":[], "items":[]})
    news = radar.RawItem("official_ai","Official AI Updates","OpenAI",
        "OpenAI GPT 大语言模型与人工智能推理能力更新","https://openai.com/index/fixture",NOW,{})
    status = [{"site_id":"bestblogs", "site_name":"BestBlogs", "item_count":1, "ok":True}]
    monkeypatch.setattr(radar,"collect_all",lambda *a:([edition(),news],status))
    item = dict(id="legacy",site_id="bestblogs",site_name="BestBlogs",source="Weekly Newsletter",
                url="https://www.bestblogs.dev/en/newsletter/issue116", title="Issue 116 " + "AI " * 1000,
                first_seen_at=radar.iso(NOW),last_seen_at=radar.iso(NOW),published_at=None)
    (tmp_path/"archive.json").write_text(json.dumps({"items":[item]}),"utf8")
    assert radar.main() == 0
    def load(filename):
        return json.loads((tmp_path / filename).read_text("utf8"))
    assert load(radar.BESTBLOGS_FILE)["items"][0]["title"] == "走进现实"
    for filename in ["latest-24h.json","latest-24h-all.json","daily-brief.json","stories-merged.json","title-zh-cache.json"]:
        assert "newsletter/issue" not in json.dumps(load(filename))
    assert any(x["id"]=="legacy" for x in load("archive.json")["items"])
    assert len(load("latest-24h-all.json")["items_all"]) == 1
    assert load("latest-24h-all.json")["items_all"][0]["url"] == news.url
    assert any(x["site_id"]=="bestblogs" and x["ok"] for x in load("source-status.json")["sites"])
