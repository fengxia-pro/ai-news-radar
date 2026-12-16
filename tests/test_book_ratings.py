"""Check title matching, rating cutoffs, source isolation, and edition-specific guides."""
import json
from pathlib import Path

from bs4 import BeautifulSoup
import pytest

from scripts import update_book_ratings as books


def soup(s):
    return BeautifulSoup(s, "html.parser")


def douban(rows, topic="教学"):
    return soup(f"<title>豆瓣图书标签 {topic}</title><ul>" + "".join(
        f'<li class="subject-item"><h2><a href="https://book.douban.com/subject/{i}/">{title}</a></h2>'
        '<p class="pub">作者 / 甲出版社 / 2023-01 / 35.00</p>'
        f'<div class="star"><span class="rating_nums">{score}</span><span class="pl">({count}人评价)</span></div></li>'
        for i, (title, score, count) in enumerate(rows, 1000)
    ) + "</ul>")


def jd(rows):
    title = '<title>京东 文献综述</title>'
    rank = title
    review = title + '<div class="top5">'
    for code, name, other, score, count, count_id in rows:
        link = f'//item.jd.com/{code}.html'
        rank += (f'<li class="sku-detail"><a class="price-href" href="{link}">{name}</a>'
                 f'<span class="comment-num"><a href="//item.jd.com//{count_id}.html#comment">{count}</a></span></li>')
        review += (f'<li><span class="topGoodsTitle"><a href="{link}">{other}</a></span>'
                   f'<span class="circle"><label>好评度</label><strong>{score}%</strong></span></li>')
    return soup(review + '</div>'), soup(rank)


def test_douban_requires_both_score_and_vote_count():
    source = douban([("教学设计",8.5,100),("大学教学",9.9,99),("教学机智",8.4,1300),
                     ("小学教学设计",9,120),("教学方法",9,"1,120")])
    results = books.douban_rows(source,"教学","https://book.douban.com/")
    assert [x["id"] for x in results] == ["douban-1000","douban-1004"]
    assert results[1]["count"] == 1120
    with pytest.raises(ValueError):
        books.douban_rows(soup('<title>验证</title>'),"教学","")
    with pytest.raises(ValueError):
        books.douban_rows(douban([("教学方法",9,105)]),"教学","")


def test_jd_uses_same_sku_and_title_never_sales_as_rating():
    pages = jd([(100,"文献综述","文献综述",98,"1.2万+",100),
                (101,"文献综述","文献综述（第二版）",99,2000,101),
                (102,"文献综述","文献综述",100,10000,103),
                (104,"文献综述","文献综述",97,"20万+",104),
                (105,"文献综述","文献综述",100,"99+",105)])
    results = books.jd_rows(*pages,"文献综述","reviews","count")
    assert len(results) == 1
    assert results[0]["id"] == "jd-100" and results[0]["score"] == 98
    assert results[0]["count"] == 12000 and "+" in results[0]["count_display"]
    with pytest.raises(ValueError):
        books.jd_rows(*jd([(1,"文献综述","文献综述",98,200,2)]),"文献综述","a","b")


def test_each_topic_keeps_its_own_last_good_check_on_failure():
    previous = {"topics":[{"platform":"douban","topic":"科研","books":[{"id":"douban-12"}],
                           "checked_at":"2025-01-01T00:00:00Z"}]}
    def getter(url):
        if url == dict(books.sources("douban"))["教学"][0]:
            return douban([("教学设计",9.0,200)]*7)
        raise ValueError("incomplete source")
    data = books.snapshot(previous,getter=getter,pause=0)
    by_topic = {s["topic"]:s for s in data["topics"]}
    assert not by_topic["科研"]["ok"]
    assert by_topic["科研"]["books"] == previous["topics"][0]["books"]
    assert by_topic["科研"]["checked_at"] == "2025-01-01T00:00:00Z"
    assert by_topic["教学"]["ok"] and len(by_topic["教学"]["books"]) == 5
    assert not by_topic["文献综述"]["books"] and not by_topic["文献综述"]["checked_at"]


def test_guides_have_unique_ids_and_specific_content():
    data = Path(__file__).resolve().parents[1] / "data"
    guides = json.loads((data/"book-guides.json").read_text(encoding="utf-8"))["items"]
    assert len(guides) == len({g["id"] for g in guides}) > 0
    assert all(g["content"].strip() and g["reason"].strip() and g["basis"] for g in guides)
    assert len({g["reason"] for g in guides}) == len(guides)
    # The rated list can change independently. Never require future editions to reuse an older guide.
    notes = json.loads((data/"grant-books.json").read_text(encoding="utf-8"))["items"]
    indexed = {g["id"]:g["title"] for g in guides}
    assert all(indexed.get(n["id"]) == n["title"] for n in notes)
