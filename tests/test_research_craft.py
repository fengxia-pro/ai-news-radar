"""Daily study feeds. All network responses are fakes, including throttling and fallback."""
from datetime import date
import json
from pathlib import Path

from bs4 import BeautifulSoup
import pytest
import requests

from scripts import update_research_craft as craft
from scripts import update_shelf_topics as shelf


def read(name):
    return json.loads((Path(__file__).resolve().parents[1] / "data" / name).read_text(encoding="utf8"))


def detail(guide, score="8.5", count="100", isbn=None, title=None):
    return BeautifulSoup(f'<h1><span property="v:itemreviewed">{title or guide["title"]}</span></h1>'
                         f'<div id="info">ISBN: {isbn or guide["isbn"]}</div><strong class="rating_num">{score}</strong>'
                         f'<span property="v:votes">{count}</span>', "html.parser")


def test_detail_checks_score_count_isbn_title():
    g = dict(id="douban-12", title="认知思维", isbn="9781234567897", edition="教育出版社")
    assert shelf.detail(detail(g), g, "url")["count"] == 100
    for args in [dict(score="8.4"), dict(count="99")]:
        assert shelf.detail(detail(g, **args), g, "url") is None
    for args in [dict(title="认知思维 · 旧版"), dict(score="11"), dict(count=""), dict(isbn="9781234567875")]:
        with pytest.raises(ValueError):
            shelf.detail(detail(g, **args), g, "url")


def themed_guides():
    return {"items": [dict(id=f"douban-{i}", title=f"教材{i}", topic=t, isbn=f"978123456789{i}",
                           edition="某出版社") for i,t in enumerate(shelf.TOPICS,1)]}


def test_failed_and_below_threshold_editions_do_not_leak_between_versions():
    guides = themed_guides()
    first = guides["items"][0]
    second = guides["items"][1]
    rows = [dict(g, url="https://book.douban.com/subject/"+g["id"][7:]+"/", checked_at="2020-01-01T00:00:00Z",
                 count=165, score=9.0) for g in guides["items"]]
    old = {"topics": [{"books": rows}]}
    def read_page(url):
        if "/1/" in url:
            return detail(first, score="8.4")
        if "/2/" in url:
            return detail(second, score="9.4", count="123")
        raise requests.Timeout()
    rows[3]["title"] = "另一个版本"
    out = shelf.snapshot(old, guides, {}, read_page, 0)
    a,b,c,d = out["topics"]
    assert a["ok"] and not a["books"] and not a["checks"][0]["eligible"]
    assert b["ok"] and b["books"][0]["count"] == 123
    assert not c["ok"] and c["books"][0]["checked_at"] == rows[2]["checked_at"] and not c["books"][0]["ok"]
    assert not d["ok"] and not d["books"]
    assert not any(t["checked_at"] for t in out["lists"])


def test_no_more_douban_requests_after_throttling():
    calls = []
    def stop(url):
        calls.append(url)
        response = requests.Response()
        response.status_code = 429
        response.raise_for_status()
    out = shelf.snapshot({}, themed_guides(), {}, stop, 0)
    assert len(calls) == 1 and all(not t["ok"] for t in out["topics"] + out["lists"])


@pytest.mark.parametrize("title,expected", [
    ("How to write a rebuttal letter", "投稿与审稿"),
    ("The good referee", "投稿与审稿"),
    ("A guide to experimental design", "实验设计"),
    ("How to run better lab meetings", "组会与指导"),
    ("Advancing undergraduates’ skills for communicating science with the public", "组会与指导"),
    ("Scientists should still avoid red–green", "图表与数据"),
    ("Author correction: How to design experiments", None),
    ("AI for peer review", None),
    ("Large language models for data visualization", None),
    ("How the tides affect coastal currents", None),
    ("How social interactions shape deep learning", None),
])
def test_title_rules(title, expected):
    assert craft.classify(title) == expected


def test_true_online_date_and_scope():
    start, now = date(2026,11,19), date(2026,12,16)
    doi = "10.1038/s41592-026-00000-0"
    def build(day, journal="Nature Methods", code=doi):
        return craft.candidate(journal, code, "How to write a rebuttal letter", day, start, now)
    assert build(start) and build(now)
    assert not build(date(2026,11,18)) and not build(date(2026,12,17))
    assert not build(start, journal="Science")
    assert not build(start, code=doi+"?x=bad")
    assert not build(start, code="https://wrong.site/")
    assert not craft.candidate("Science","10.1126/sciadv.abc123","How to run lab meetings",now,start,now)


def test_rolling_window_dedup_and_preserved_guide(monkeypatch):
    monkeypatch.setattr(craft, "JOURNALS", {"Nature":craft.JOURNALS["Nature"]})
    class Response:
        def json(self):
            def row(i, day=10, journal="Nature"):
                return {"container-title":[journal], "DOI":f"10.1038/d41586-026-0000{i}-1",
                        "title":["How to run <i>lab meetings</i>"],
                        "published-online":{"date-parts":[[2026,12,day]]},
                        "published":{"date-parts":[[2026,12,11]]}}
            rows=[row(1),row(1),row(2),row(3),row(4,17),row(5,journal="Science")]
            return {"message":{"items":rows,"total-results":len(rows)}}
    old={"reviewed_at":"2026-01-01", "items":[{"doi":"10.1038/d41586-026-00002-1","summary":"已有导读"}]}
    result=craft.snapshot(old, ["10.1038/d41586-026-00003-1"], date(2026,12,16), lambda *a:Response(), 0)
    assert result["items"]==old["items"] and result["reviewed_at"]==old["reviewed_at"]
    fresh=result["discovery"]
    assert len(fresh["items"])==1 and fresh["items"][0]["date"]=="2026-12-10"
    assert fresh["items"][0]["title"]=="How to run lab meetings"
    def failed(*a):
        raise requests.Timeout()
    cached=craft.snapshot(result, [], date(2026,12,17), failed, 0)["discovery"]
    assert not cached["sources"][0]["ok"] and cached["sources"][0]["checked_at"]==fresh["sources"][0]["checked_at"]
    assert cached["items"][0]["cached"] and cached["items"][0]["checked_at"]==fresh["items"][0]["checked_at"]
    assert not craft.snapshot(result, [], date(2027,1,7), failed, 0)["discovery"]["items"]


def test_publisher_fallback_is_marked_partial(monkeypatch):
    monkeypatch.setattr(craft, "JOURNALS", {"Science":craft.JOURNALS["Science"]})
    class Feed:
        content=b"<rss><channel><item><title>How to run lab meetings</title><date>2026-12-10T12:00:00Z</date><doi>10.1126/science.abc1</doi></item></channel></rss>"
    def get(url,*args):
        if "crossref.org" in url:
            raise requests.Timeout()
        return Feed()
    d=craft.snapshot({"items":[{"doi":"10.1038/legacy"}]}, [], date(2026,12,16), get, 0)["discovery"]
    assert d["sources"][0]["ok"] and d["sources"][0]["mode"]=="publisher"
    assert not d["sources"][0]["last_full_check"] and len(d["items"])==1


def test_guide_references_are_bidirectional_and_valid():
    papers=read("research-craft.json")["items"]
    guides=read("book-guides.json")["items"]
    ids={a["id"] for a in papers}
    books={g["id"] for g in guides}
    assert len(papers)==len(ids)==len({a["doi"] for a in papers})
    for paper in papers:
        assert paper["question"] and paper["boundary"] and paper["basis"] and paper["application"]
        assert not paper.get("paired") or paper["paired"] in ids
        assert not paper.get("book") or "douban-"+paper["book"] in books
    for guide in guides:
        assert not guide.get("related") or guide["related"] in ids


def test_plain_language_guides_keep_journal_evidence_separate_from_site_examples():
    papers = read("research-craft.json")["items"]
    books = {g["id"]: g for g in read("book-guides.json")["items"]}
    questions = {p["id"]: p["question"] for p in papers}
    for article in papers:
        for key in ("summary", "reader", "basis", "title", "date", "doi", "url"):
            assert article[key].strip()
        assert article["summary"] != article["application"]
        if article.get("scene"):
            assert all(article.get(k) for k in ("exampleLabel", "sceneTitle", "exampleTitle", "application"))
        if article.get("book"):
            book = books["douban-" + article["book"]]
            assert article.get("bookNote") and book.get("related") == article["id"]
        if article["id"] in ("reply", "review"):
            assert not article.get("book")
    for book in books.values():
        if book.get("related"):
            assert book["relatedLabel"] == questions[book["related"]]


def test_daily_search_cannot_overwrite_handwritten_articles_even_when_offline():
    data = read("research-craft.json")
    before = json.loads(json.dumps(data))

    def failed(*args, **kwargs):
        raise requests.ConnectionError("offline")

    after = craft.snapshot(data, [], date(2026, 12, 16), failed, 0)
    for k in ("items", "edited_at", "reading_prompts", "reviewed_at"):
        assert after[k] == before[k]
    assert all("reader" not in item for item in after["discovery"]["items"])
