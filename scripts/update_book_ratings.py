"""Refresh publicly rated editions for the teaching bookshelf, independent of editorial notes."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time
import unicodedata
from urllib.parse import quote

from bs4 import BeautifulSoup
import requests

OUTPUT = Path(__file__).resolve().parents[1] / "data/book-ratings.json"
THRESHOLDS = {"douban": 8.5, "jd": 98}
MIN_COUNT = 100
# A shortlist per topic keeps a high-volume subject from crowding out the others.
DOUBAN = {
    "学术写作": r"论文|学术|科研|写作|writing|academic|science|发表",
    "科研": r"科学|科研|研究|学术|论文|博士|investigator|phd|科学家|research|science|文献综述|基金",
    "研究方法": r"研究方法|研究设计|实证方法|研究的|craft of research|回归分析|统计分析|定量研究|结构方程|测量方法|方法论|质性研究|过程追踪",
    "统计学": r"metrics|统计|回归分析|因果|分析方法|量化数据|inference|causality|book of why",
    "教学": r"大学教学|高校教学|教学法|教学原理|教学七律|教学机智|教学勇气|聪明教学|课堂教学|如何教学|教学设计|大学教师|教学方法",
}
JD = {
    "文献综述": ("1713f9f950dbea6fb800", r"文献综述|文献检索|阅读文献|综述写作"),
    "统计分析": ("1713dacdda53eab72ae4", r"统计分析|科研数据|回归分析|统计学|统计建模|多元分析"),
}
UNRELATED = re.compile(r"高考|小学|初中|中考|中学|公务员|雅思|教资|套装|英语考试|吉他|办公软件|高效办公|二手|考试真题|全[0-9一二三四五六七八九]+册")
HEADERS = {"User-Agent": "AIResearchRadar/1.0 (+https://fengxia-pro.github.io/ai-news-radar/)"}


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def identity(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


def daystamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fetch(url):
    # Only fixed, public listing pages. No authentication, challenges or private APIs.
    response = requests.get(url, headers=HEADERS, timeout=(4, 8), allow_redirects=False)
    if response.status_code in (403, 429):
        response.raise_for_status()
    if response.status_code != 200 or len(response.content) > 3000000:
        raise ValueError("listing unavailable")
    encoding = "gb18030" if re.search(br'charset=[ "]*gb(?:k|2312|18030)', response.content[:2500], re.I) else "utf-8"
    return BeautifulSoup(response.content.decode(encoding, "replace"), "html.parser")


def douban_rows(page, topic, source, title_pattern=None):
    if not page.title or "豆瓣图书标签" not in page.title.get_text() or topic not in page.title.get_text():
        raise ValueError("wrong tag")
    rows, parsed = [], 0
    for entry in page.select("li.subject-item"):
        a, pub, score, votes = (entry.select_one(sel) for sel in ("h2 a", ".pub", ".star .rating_nums", ".star .pl"))
        if not all((a, pub, score, votes)):
            continue
        match = re.fullmatch(r"https://book\.douban\.com/subject/(\d+)/?", a.get("href","").split("?")[0])
        num = re.search(r"([\d,]+)\s*人评价", votes.get_text())
        if not match or not num or not re.fullmatch(r"\d{1,2}(?:\.\d+)?", score.get_text(strip=True)):
            continue
        rating = float(score.get_text(strip=True))
        count = int(num.group(1).replace(",", ""))
        title = normalize(a.get_text(" ", strip=True)).replace(" : ", " · ")
        main, _, subtitle = title.partition(" · ")
        if subtitle and subtitle in main:
            title = main
        details = normalize(pub.get_text(" ", strip=True))
        parts = re.split(r"\s+/\s+", details)
        date_idx = next((i for i in range(len(parts)-1,0,-1) if re.fullmatch(r"(?:19|20)\d{2}(?:-\d{1,2}){0,2}",parts[i])), -1)
        if not (0 < rating <= 10 and title and date_idx >= 2):
            continue
        parsed += 1
        if rating < THRESHOLDS["douban"] or count < MIN_COUNT or UNRELATED.search(title):
            continue
        if not re.search(title_pattern or DOUBAN[topic], title, re.I):
            continue
        sid = match.group(1)
        rows.append({"id": "douban-"+sid, "title": title, "edition": " · ".join([parts[0],parts[date_idx-1],parts[date_idx]]),
                     "score": rating, "count": count, "count_display": f"{count:,} 人评价",
                     "url": "https://book.douban.com/subject/"+sid+"/", "source": source})
    if parsed < 5:
        raise ValueError("insufficient book metadata")
    return rows


def sku_of(a):
    if not a:
        return None
    match = re.fullmatch(r"(?:https:)?//item\.jd\.com/+(\d+)\.html", re.split(r"[?#]", a.get("href",""))[0])
    return match.group(1) if match else None


def jd_rows(reviews, ranks, topic, source, rank_url):
    for page in (reviews,ranks):
        if not page.title or topic not in page.title.get_text() or "京东" not in page.title.get_text():
            raise ValueError("wrong JD topic")
    counts = {}
    for card in ranks.select("li.sku-detail"):
        a = card.select_one("a.price-href")
        code = sku_of(a)
        votes = card.select_one(".comment-num a")
        if not code or sku_of(votes) != code:
            continue
        digits = re.fullmatch(r"(\d+(?:\.\d+)?)(万?)(\+?)", votes.get_text(strip=True).replace(",",""))
        if not digits:
            continue
        count = int(float(digits[1]) * (10000 if digits[2] else 1))
        counts[code] = (identity(a.get_text(strip=True)),count,f"{count:,}{digits[3]} 条评论")
    rows, parsed = [], 0
    for entry in reviews.select(".top5 li"):
        a = entry.select_one(".topGoodsTitle a")
        code = sku_of(a)
        label, rate = entry.select_one(".circle label"), entry.select_one(".circle strong")
        if not code or not label or "好评度" not in label.get_text() or not rate:
            continue
        m = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)%", rate.get_text(strip=True))
        if not m or not (0 <= float(m[1]) <= 100):
            continue
        title = normalize(a.get_text(" ",strip=True))
        score = float(m[1])
        if UNRELATED.search(title) or not re.search(JD[topic][1], title, re.I):
            continue
        if code not in counts or counts[code][0] != identity(title):
            continue
        _,count,count_display = counts[code]
        parsed += 1
        if count < MIN_COUNT or score < THRESHOLDS["jd"]:
            continue
        rows.append({"id":"jd-"+code, "title":title, "edition":"京东商品编号 "+code, "count":count,
                     "count_display":count_display,"score":score, "url":"https://item.jd.com/"+code+".html",
                     "source":source, "count_source":rank_url})
    if not parsed or not counts:
        raise ValueError("ratings cannot be tied to the same edition")
    return rows


def sources(platform):
    if platform == "douban":
        for topic in DOUBAN:
            yield topic, ["https://book.douban.com/tag/"+quote(topic)+"?type=S"]
    else:
        for topic, (key,_) in JD.items():
            yield topic, [f"https://yp.jd.com/{key}.html",f"https://www.jd.com/hotitem/{key}.html"]


def collect(platform, prior, getter=fetch, pause=1.5):
    out, seen = [], set()
    requests_made = 0
    for topic, urls in sources(platform):
        previous = next((row for row in prior if row["platform"]==platform and row["topic"]==topic),{})
        status = {"topic":topic,"platform":platform,"sources":urls}
        try:
            pages = []
            for url in urls:
                if requests_made and pause:
                    time.sleep(pause)
                requests_made += 1
                pages.append(getter(url))
            entries = douban_rows(*pages,topic,*urls) if platform=="douban" else jd_rows(*pages,topic,*urls)
            # Prefer the best-rated edition in this topic, deduplicate exact platform identifiers.
            entries.sort(key=lambda x:(-x["score"],-x["count"],x["id"]))
            fresh = []
            for row in entries:
                if row["id"] not in seen:
                    fresh.append(row)
                    seen.add(row["id"])
                if len(fresh) >= 5:
                    break
            previous_ids = {book["id"]: book for book in previous.get("books", [])}
            stamp = daystamp()
            for book in fresh:
                prior_book = previous_ids.get(book["id"])
                if prior_book is not None and prior_book.get("added_at"):
                    book["added_at"] = prior_book["added_at"]
                elif previous.get("checked_at") and prior_book is None:
                    book["added_at"] = stamp
            status.update(ok=True, checked_at=stamp, books=fresh)
        except (requests.RequestException, ValueError, TypeError, AttributeError, IndexError, KeyError) as exc:
            print(f"::warning::{platform} {topic} missing or incomplete ({type(exc).__name__}). Retaining verified editions.")
            status.update(ok=False,checked_at=previous.get("checked_at"),books=previous.get("books",[]))
            seen.update(row["id"] for row in status["books"])
        out.append(status)
    return out


def snapshot(old, getter=fetch, pause=1.5):
    prior = old.get("topics",[])
    with ThreadPoolExecutor(max_workers=2) as pool:
        sets = list(pool.map(lambda name: collect(name,prior,getter,pause), THRESHOLDS))
    topics = [row for group in sets for row in group]
    return dict(schema_version=1, attempted_at=daystamp(), thresholds=THRESHOLDS, min_count=MIN_COUNT, topics=topics)


def update(path=OUTPUT):
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    payload = snapshot(previous)
    if not any(s["checked_at"] for s in payload["topics"]):
        raise ValueError("No verified source. Existing file not touched.")
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)
    for src in payload["topics"]:
        print(src["platform"],src["topic"],"ok" if src["ok"] else "cached/unavailable",len(src["books"]),src["checked_at"])


if __name__ == "__main__":
    update()
