"""Recheck exact editions and discover other qualified titles without replacing guides."""
from __future__ import annotations

import json
from pathlib import Path
import re
import time
from urllib.parse import quote

import requests

if __package__:
    from . import update_book_ratings as ratings
else:
    import update_book_ratings as ratings

DATA = Path(__file__).resolve().parents[1] / "data"
TOPICS = {
    "自我与学习": {
        "认知心理学": r"认知心理学|认知科学|认知设计|记忆错觉|认知偏差|学习策略|学习方法|认识自己|自我认知|注意力",
    },
    "学生心理与指导": {
        "教育心理学": r"教育心理学|教学心理学|学习心理学|学生心理|学习动机|教师不可不知的心理学|教育中的心理效应|学习科学",
    },
    "营销与传播": {
        "市场营销": r"市场营销|营销原理|营销管理|营销学|消费者行为|品牌传播|传播学|创新扩散|传播策略",
    },
    "讲故事与表达": {
        "讲故事": r"讲好一个故事|科学需要讲故事|非虚构写作|故事的设计|讲故事的艺术|叙事的艺术|故事思维|故事力",
        "数据可视化": r"图表说话|图表简报|[数數][据據]可[视視]化|信息[图圖]表|[数數][据據][讲講]故事|可[视視]化设计|storytelling with data",
    },
}
FALLBACK_ERRORS = (requests.RequestException, ValueError, TypeError, AttributeError, IndexError, KeyError)


def detail(page, guide, url):
    """Require title and ISBN on the exact requested subject, even when the edition looks similar."""
    def text(selector):
        node = page.select_one(selector)
        return ratings.normalize(node.get_text(" ", strip=True)) if node else ""

    isbn = re.search(r"\bISBN\s*[:：]\s*(\d{13})\b", text("#info"))
    title = text('h1 [property="v:itemreviewed"]')
    if not isbn or isbn[1] != guide["isbn"] or title != guide["title"]:
        raise ValueError("unverified edition")
    score = text("strong.rating_num")
    count = text('[property="v:votes"]').replace(",", "")
    if not re.fullmatch(r"\d{1,2}(?:\.\d+)?", score) or not re.fullmatch(r"\d+", count):
        raise ValueError("missing rating")
    score, count = float(score), int(count)
    if not 0 < score <= 10:
        raise ValueError("invalid rating")
    if score < ratings.THRESHOLDS["douban"] or count < ratings.MIN_COUNT:
        return None
    return dict(id=guide["id"], title=title, isbn=isbn[1], edition=guide["edition"],
                url=url, source=url, score=score, count=count, count_display=f"{count:,} 人评价")


def title_key(title):
    # Keep one title per discovery list. Do not merge scores or import another edition's guide.
    main = title.split(" · ")[0]
    return re.split(r"[(（:：]", ratings.identity(main))[0]


def snapshot(old, guides, catalog, getter=ratings.fetch, pause=1.5):
    previous = {b["id"]: b for t in old.get("topics", []) for b in t["books"]}
    old_tags = {r["tag"]: r for r in old.get("lists", [])}
    by_topic = {name: [] for name in TOPICS}
    exclude = {b["id"] for t in catalog.get("topics", []) for b in t["books"]}
    titles = {title_key(b["title"]) for t in catalog.get("topics", []) for b in t["books"]}
    for g in guides["items"]:
        if g.get("topic") not in TOPICS:
            continue
        if not re.fullmatch(r"douban-\d+", g["id"]) or not re.fullmatch(r"\d{13}", g["isbn"]):
            raise ValueError("invalid subject or ISBN")
        by_topic[g["topic"]].append(g)
        exclude.add(g["id"])
        titles.add(title_key(g["title"]))
    if not all(by_topic.values()):
        raise ValueError("missing featured topics")

    calls = 0
    stop = False
    started = time.monotonic()

    def get(url):
        nonlocal calls, stop
        if stop or time.monotonic() - started > 144:
            raise ValueError("per-run request limit")
        if calls and pause:
            time.sleep(pause)
        calls += 1
        try:
            return getter(url)
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code in (403, 429):
                stop = True
            raise

    topics, lists = [], []
    for name, group in by_topic.items():
        books, checks = [], []
        for guide in group:
            key = guide["id"]
            link = "https://book.douban.com/subject/" + key[7:] + "/"
            prior = previous.get(key, {})
            try:
                book = detail(get(link), guide, link)
                stamp = ratings.daystamp()
                if book:
                    book.update(checked_at=stamp, ok=True, added_at=prior.get("added_at") or stamp)
                    books.append(book)
                checks.append(dict(id=key, ok=True, checked_at=stamp, eligible=bool(book)))
            except FALLBACK_ERRORS as exc:
                verified = (prior.get("isbn") == guide["isbn"] and prior.get("title") == guide["title"]
                            and prior.get("url") == link and prior.get("checked_at"))
                if verified:
                    books.append(dict(prior, ok=False))
                checks.append(dict(id=key, ok=False, checked_at=prior.get("checked_at") if verified else None))
                print(f"::warning::Book {key} not verified ({type(exc).__name__}); keeping last valid edition if available.")
        dates = [c["checked_at"] for c in checks if c["checked_at"]]
        topics.append(dict(topic=name, platform="douban", checks=checks, books=books,
                           sources=[b["url"] for b in books], ok=all(c["ok"] for c in checks),
                           checked_at=min(dates, default=None)))

    for name, feeds in TOPICS.items():
        for tag, pattern in feeds.items():
            url = "https://book.douban.com/tag/" + quote(tag) + "?type=S"
            try:
                found = ratings.douban_rows(get(url), tag, url, pattern)
                found.sort(key=lambda b: (-b["score"], -b["count"], b["id"]))
                record = dict(tag=tag, topic=name, source=url, checked_at=ratings.daystamp(), ok=True)
            except FALLBACK_ERRORS as exc:
                prior = old_tags.get(tag, {})
                record = dict(tag=tag, topic=name, source=url, checked_at=prior.get("checked_at"), ok=False)
                found = prior.get("books", []) if record["checked_at"] else []
                print(f"::warning::Discovery list {tag} unavailable ({type(exc).__name__}).")
            picks = []
            for book in found:
                key = title_key(book["title"])
                if book["id"] in exclude or not key or key in titles:
                    continue
                if not (ratings.THRESHOLDS["douban"] <= book["score"] <= 10 and book["count"] >= ratings.MIN_COUNT):
                    continue
                picks.append(book)
                exclude.add(book["id"])
                titles.add(key)
                if len(picks) == 2:
                    break
            lists.append(dict(record, books=picks))
    return dict(schema_version=1, attempted_at=ratings.daystamp(), topics=topics, lists=lists,
                thresholds=ratings.THRESHOLDS, min_count=ratings.MIN_COUNT)


def update(directory=DATA):
    def read(name):
        return json.loads((directory / name).read_text(encoding="utf-8"))
    path = directory / "book-themes.json"
    payload = snapshot(read(path.name) if path.is_file() else {}, read("book-guides.json"), read("book-ratings.json"))
    checks = [c for t in payload["topics"] for c in t["checks"]]
    groups = payload["lists"]
    print("Featured editions checked:", sum(c["ok"] for c in checks), "/", len(checks),
          "discovery lists:", sum(g["ok"] for g in groups), "/", len(groups),
          "additional titles:", sum(len(g["books"]) for g in groups))
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)
    if not any(c["ok"] for c in checks + groups):
        raise RuntimeError("No public book page could be rechecked. Previous dates kept.")


if __name__ == "__main__":
    update()
