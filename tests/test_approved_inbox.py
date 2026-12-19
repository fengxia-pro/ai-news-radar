"""All article data in tests is synthetic or already in the public archive. No external requests."""
from datetime import datetime, timedelta, timezone
from email.message import Message
from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil

import pytest

from scripts import approved_inbox as inbox
from scripts import update_news as news

NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
FILES = ("latest-slow-professor-7d.json", "latest-slow-professor-3d.json")
CARD = {
    "url": "https://mp.weixin.qq.com/s/" + "a" * 22,
    "title": "给论文回复信做一次检查",
    "kind": "长文",
    "summary": "先找到审稿人质疑的结论，再逐条核对证据。",
    "published_at": "2026-12-18T05:30:00Z",
    "topic": "论文与写作",
    "approved": True, "free": True,
}
SHORT = dict(CARD, url=CARD["url"].replace("a"*22, "d"*22), title="看一眼线路图，再想论文的主线",
             topic="科研方法", kind="短文", published_at="2026-01-15T00:25:00Z")
RICH = dict(CARD, url="https://mp.weixin.qq.com/s?__biz=Mzg4MTIzNDU%3D&mid=22222222&idx=1&sn="+"a"*32,
            title="实验与计算的关系", topic="科研方法", kind="图文")
PRIOR = json.loads((Path("data")/FILES[0]).read_text("utf-8"))


def payload(*rows):
    return json.dumps({"version": 1, "items": list(rows)}, ensure_ascii=False).encode()


def merge(path, prior=PRIOR, now=NOW, extra=()):
    return news.build_slow_professor_payload(
        list(extra), [], generated_at=news.iso(now), now=now, existing_payload=prior, approved_path=path
    )


@pytest.mark.parametrize("delta", [
    {"free": False}, {"free": "true"}, {"approved": 1}, {"approved": False}, {"approved": None},
    {"kind": "微信付费阅读"}, {"summary": "该文章是付费阅读，请购买后查看。"},
    {"summary": "移去"}, {"summary": "暂时没有打开 https://example.org/"}, {"topic": ""},
    {"title": "标题待核实"}, {"title": "联系 name@example.org"}, {"topic": "x" * 26},
    {"summary": "<script>不能保留正文</script>"}, {"private_notes": "不能公开"}, {"stage": "pending"},
    {"owner": "private"}, {"body": "not public"}, {"published_at": "2026-12-19T12:01:00Z"},
    {"published_at": "2026-02-29T12:00:00Z"}, {"url": "https://example.org/s/" + "b"*22},
    {"url": CARD["url"] + "?scene=1"}, {"url": RICH["url"] + "&from=timeline"},
    {"url": RICH["url"].replace("idx=1", "idx=0")}, {"url": RICH["url"].replace("sn=", "sn=1&sn=")},
])
def test_no_partial_import_if_any_field_is_not_public(delta):
    with pytest.raises(ValueError):
        inbox.decode(payload(SHORT, dict(CARD, **delta)), NOW)


@pytest.mark.parametrize("raw", [
    b'{}', b'{"version":true,"items":[]}', b'{"version":1,"items":[],"editor":{}}',
    b'{"version":1,"items":[],"items":[]}', b'<html>login</html>', payload(CARD, CARD),
    payload({k: v for k, v in CARD.items() if k != "approved"}), pytest.param(b"x" * (inbox.MAX_BYTES+1), id="oversized")
])
def test_unsupported_export_is_rejected(raw):
    with pytest.raises(ValueError):
        inbox.decode(raw, NOW)


def test_draft_or_rediscovered_feed_does_not_enter_the_archive(tmp_path):
    path = tmp_path / "approved.json"
    outsider = news.RawItem(news.SLOW_PROFESSOR_WECHAT_SITE_ID, "other", "rss", "未经审核",
                            CARD["url"], NOW - timedelta(hours=2), {})
    original = {x["url"] for x in PRIOR["items"]}
    for bad in (None, b"bad", payload(), payload(dict(CARD, free=False))):
        if bad is not None:
            path.write_bytes(bad)
        data = merge(path, extra=(outsider,))
        assert {x["url"] for x in data["items"]} == original
        assert CARD["url"] not in original


def test_archive_additions_keep_public_fields_and_repeated_days_are_idempotent(tmp_path):
    path = tmp_path / "approved.json"
    old = {x["url"]: x for x in PRIOR["items"]}
    paid = next(row for row in old.values() if row.get("article_type") == "微信付费阅读")
    path.write_bytes(payload(CARD, SHORT, RICH, dict(CARD, url=paid["url"])))
    result = merge(path)
    new = {x["url"]: x for x in result["items"]}
    assert result["total_items"] == len(new) == len(old) + 3
    assert all(new[u]["title"] == v["title"] and new[u]["first_seen_at"] == v["first_seen_at"] for u,v in old.items())
    assert new[paid["url"]]["article_type"] == paid["article_type"]
    assert new[SHORT["url"]]["title_source"] == "opening_sentence" and new[SHORT["url"]]["is_historical"]
    assert new[RICH["url"]]["article_type"] == "图文"
    assert new[CARD["url"]]["is_recent_7d"] and new[CARD["url"]]["title_zh"] == CARD["title"]
    for item in (CARD, SHORT, RICH):
        row = new[item["url"]]
        assert row["summary"] == item["summary"] and row["published_at"] == item["published_at"]
        assert row["article_theme"] == item["topic"]
        assert not set(row) & {"free", "approved", "owner", "revision", "approvedAt", "stage", "evidence"}
    for run in range(1, 4):
        if run == 2:
            path.write_bytes(payload())
        if run == 3:
            path.write_bytes(b'{"error":"not available"}')
        result = merge(path, result, NOW + timedelta(days=run * 8))
        assert result["total_items"] == len(new)
        assert all(r["first_seen_at"] == new[r["url"]]["first_seen_at"] for r in result["items"])


def test_publication_guard_restores_both_editions_for_missing_or_invented_items(tmp_path, capsys):
    prior = tmp_path / "baseline"
    data = tmp_path / "data"
    prior.mkdir()
    data.mkdir()
    path = tmp_path / "approved.json"
    path.write_bytes(payload(CARD))
    result = merge(path)
    for name in FILES:
        shutil.copyfile(Path("data")/name, prior/name)
        (data/name).write_text(json.dumps(result), encoding="utf-8")
    assert inbox.check_update(prior, data, path) == 0
    assert "1 added" in capsys.readouterr().out
    for defect in ("lost", "changed", "unreviewed", "mismatched"):
        broken = json.loads(json.dumps(result))
        if defect == "lost":
            broken["items"].pop()
            broken["total_items"] -= 1
        elif defect in ("changed", "mismatched"):
            broken["items"][0]["summary"] = "改写"
        elif defect == "unreviewed":
            path.write_bytes(payload())
        for name in FILES:
            (data/name).write_text(json.dumps(broken if defect != "mismatched" or name == FILES[0] else result), encoding="utf-8")
        assert inbox.check_update(prior, data, path) == 0
        assert "::warning::" in capsys.readouterr().out
        assert all((prior/name).read_bytes() == (data/name).read_bytes() for name in FILES)
        path.write_bytes(payload(CARD))


def test_service_key_is_pinned_to_a_single_get_without_redirects(monkeypatch):
    origin = "https://test.space.chatgpt.site"
    monkeypatch.setattr(inbox, "ORIGIN_SHA256", hashlib.sha256(origin.encode()).hexdigest())
    calls = []
    class Reply(BytesIO):
        status = 200
        headers = Message()
        headers["Content-Type"] = "application/json; charset=utf-8"
        def geturl(self):
            return origin+"/api/approved"

    class Stub:
        def open(self, request, timeout):
            calls.append(request)
            assert request.get_method() == "GET" and request.data is None and timeout <= 25
            assert request.full_url == origin+"/api/approved"
            headers = {k.lower(): v for k,v in request.header_items()}
            assert headers["oai-sites-authorization"] == "Bearer example-reader"
            assert headers["x-radar-request"] == "approved-1"
            assert "cookie" not in headers
            return Reply(payload(SHORT))
    def client(policy):
        assert isinstance(policy, inbox.NoRedirect)
        assert policy.redirect_request() is None
        return Stub()
    monkeypatch.setattr(inbox, "build_opener", client)
    for bad in (origin+"/other", "https://test.space.chatgpt.site.example.org",
                "https://other.space.chatgpt.site", origin.replace("https:", "http:")):
        with pytest.raises(ValueError):
            inbox.retrieve(bad, "example-reader")
    assert not calls
    assert inbox.retrieve(origin, "example-reader")["items"] == [SHORT]
    assert len(calls) == 1


def test_failure_hides_request_details_and_does_not_stage_partial_data(tmp_path, capsys, monkeypatch):
    def fail(*args):
        raise OSError("this_detail_must_not_appear")
    monkeypatch.setattr(inbox, "retrieve", fail)
    output = tmp_path / "handoff.json"
    assert inbox.stage(output) != 0
    report = capsys.readouterr()
    assert "this_detail_must_not_appear" not in report.out+report.err and not output.exists()
    monkeypatch.setattr(inbox, "retrieve", lambda *args: {"version":1,"items":[CARD]})
    assert inbox.stage(output) == 0
    assert inbox.read_approved(output, NOW) == [CARD]
    assert CARD["title"] not in capsys.readouterr().out
