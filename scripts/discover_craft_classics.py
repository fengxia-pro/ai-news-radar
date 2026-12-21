"""On-demand historical bibliography for editors. Never publish candidates or download articles."""
import argparse
from datetime import date, datetime
from html import escape, unescape
import json
from pathlib import Path
import re
import time
from unicodedata import normalize

if __package__:
    from . import update_research_craft as daily
else:
    import update_research_craft as daily

# Separate from the daily rules: short editorial titles and pre-2018 Nature DOIs are common here.
TOPICS = {
    "reviewing": ("投稿与审稿", ("peer review", "writing scientific papers", "literature review"),
                  r"peer[ -]review|referee|reviewer[s'’ ]|rebuttal|writing (?:\w+ ){0,3}(?:paper|article|review|thesis)|"
                  r"how to (?:write|publish)|literature (?:review|search)|reading (?:scientific )?papers|authorship"),
    "figures": ("图表与数据", ("error bars", "data visualization", "statistical significance"),
                r"error bars?|data visuali[sz]ation|points of view:|points of significance:|colou?r blindness|"
                r"graphs? and charts?|box plots?|confidence intervals?|statistical significance|\bp[ -]values?\b|"
                r"data (?:sharing|availability|presentation)|figures? for (?:papers|publication)"),
    "design": ("实验设计", ("experimental design", "reproducibility", "sample size"),
               r"experimental design|design(?:ing)? (?:\w+ ){0,3}experiments|reproducib\w*|sample size|"
               r"replication (?:studies|crisis)|technical replicates|preregistration|statistical power|control groups?"),
    "mentoring": ("组会与指导", ("PhD supervision", "research mentoring", "scientific talks"),
                  r"\bmentors?\b|mentoring|mentorship|(?:doctoral|academic|graduate|phd) (?:co-)?supervis\w+|"
                  r"supervising (?:a |your )?(?:student|phd|graduate|doctoral)|laboratory meetings?|lab meetings?|"
                  r"(?:lightning|scientific|conference) talks?|giving (?:\w+ ){0,3}presentations?|"
                  r"how to (?:run|lead) (?:a |your )?(?:lab|research group)"),
}
LEGACY = {
    "Nature": r"10\.1038/(?:nature\d{4,6}|[1-5]\d{2}[a-z]?\d{2,5}[a-z]?\d?)",
    "Nature Methods": r"10\.1038/nmeth(?:\.\d+|\d{4}-\d+[a-z]?)",
    "Nature Biotechnology": r"10\.1038/nbt(?:\.\d+|\d{4}-\d+[a-z]?)",
}
SKIP = re.compile(r"\b(?:corrigendum|errata|erratum|retracted|withdrawn|publisher.s note|corrections?|"
                  r"addenda|comment on|in reply|reply to|news in brief|review reports?|book review|"
                  r"submit now|call for (?:papers|submissions|nominations)|mentoring awards?|announcement|"
                  r"elsewhere in science|content collection|vision transformer|deep learning|neural networks?)\b", re.I)
LIMIT = 60


def title_key(text):
    return re.sub(r"[\W_]", "", normalize("NFKC", text).casefold())


def known_records(data, weekly):
    known = set()
    for item in data["items"] + data.get("discovery", {}).get("items", []) + weekly["items"]:
        doi = (item.get("doi") or "").lower().strip()
        url = (item.get("url") or "").lower().split("?")[0].split("#")[0]
        known.add(doi.removeprefix("https://doi.org/"))
        if "nature.com/articles/" in url:
            known.add("10.1038/" + url.split("articles/")[-1])
        if "10.1126/" in url:
            known.add("10.1126/" + url.split("10.1126/")[-1])
        known.add(title_key(item.get("title") or ""))
    return known


def parse(item, journal, topic, first, last):
    if not isinstance(item, dict) or not isinstance(item.get("container-title"), list) or journal not in item["container-title"]:
        return None
    if item.get("update-to") or item.get("type", "journal-article") != "journal-article":
        return None
    doi = str(item.get("DOI") or "").lower().strip()
    modern = daily.JOURNALS[journal][1] + r"[a-z0-9][a-z0-9.-]*[a-z0-9]"
    if not re.fullmatch(modern, doi) and not re.fullmatch(LEGACY.get(journal, r"(?!)"), doi):
        return None
    titles = item.get("title")
    if not isinstance(titles, list) or not titles or not isinstance(titles[0], str):
        return None
    title = " ".join(unescape(re.sub(r"<[^>]+>", "", titles[0])).split())
    group, _, pattern = TOPICS[topic]
    if not 5 <= len(title) <= 260 or daily.EXCLUDE.search(title) or SKIP.search(title) or not re.search(pattern, title, re.I):
        return None
    published = item.get("published-online") or item.get("published") or item.get("published-print") or {}
    try:
        when = date(*published["date-parts"][0])
    except (ValueError, KeyError, TypeError, IndexError, OverflowError):
        return None
    if not first <= when <= last:
        return None
    url = ("https://www.nature.com/articles/" + doi.split("/")[1] if doi.startswith("10.1038/")
           else "https://www.science.org/doi/" + doi)
    return dict(group=group, journal=journal, date=when.isoformat(), title=title, doi=doi, url=url)


def discover(data, weekly, start, end, topics, request=daily.get, pause=1.1, today=None):
    today = today or datetime.now(daily.ZONE).date()
    if not 1900 <= start <= end < today.year:
        raise ValueError("回查限于 1900 年至上一完整自然年。")
    first, last = date(start, 1, 1), date(end, 12, 31)
    seen = known_records(data, weekly)
    records, checks = [], []
    for journal, (issn, _, _) in daily.JOURNALS.items():
        url = f"https://api.crossref.org/journals/{issn}/works"
        for topic in topics:
            for term in TOPICS[topic][1]:
                if checks and pause:
                    time.sleep(pause)
                params = {"filter": f"from-pub-date:{first},until-pub-date:{last},type:journal-article",
                          "query.title": term, "rows": LIMIT, "sort": "relevance",
                          "select": "DOI,title,container-title,published,published-online,published-print,update-to"}
                check = dict(journal=journal, topic=topic, term=term, ok=False, scanned=0, accepted=0)
                checks.append(check)
                try:
                    response = request(url, params).json()["message"]
                    items = response["items"]
                    if not isinstance(items, list) or (response.get("total-results") and not items):
                        raise ValueError("bad response")
                except daily.ERRORS as exc:
                    check["error"] = type(exc).__name__
                    continue
                check.update(ok=True, scanned=len(items), total=response.get("total-results"))
                for item in items:
                    row = parse(item, journal, topic, first, last)
                    if not row or row["doi"] in seen or title_key(row["title"]) in seen:
                        continue
                    seen.update((row["doi"], title_key(row["title"])))
                    records.append(row)
                    check["accepted"] += 1
        print(journal, sum(c["accepted"] for c in checks if c["journal"] == journal), "条待核读", flush=True)
    return dict(checked_at=daily.stamp(), start=start, end=end, limit=LIMIT, checks=checks, candidates=records)


def private_folder(path):
    dest = Path(path).expanduser().resolve()
    if dest.is_relative_to(daily.DATA.parent.resolve()) or any((p/".git").exists() for p in (dest, *dest.parents)):
        raise ValueError("待核读清单只能写到公开仓库和其他版本库之外。")
    return dest


def previous_dois(folder):
    seen = set()
    for path in folder.glob("经典选文待核读_*/检索记录.json"):
        if not path.resolve().is_relative_to(folder) or path.stat().st_size > 5_000_000:
            continue
        try:
            report = json.loads(path.read_text(encoding="utf8"))
            seen.update(row["doi"].lower() for row in report["candidates"] if isinstance(row.get("doi"), str))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            print("历史清单未能读取，可能出现重复线索。", path.name)
    return seen


def save(report, folder):
    dest = private_folder(folder)
    seen = previous_dois(dest)
    report["first_seen"] = [r["doi"] for r in report["candidates"] if r["doi"] not in seen]
    label = report["checked_at"].replace("-", "").replace(":", "")
    run = dest / ("经典选文待核读_" + label)
    run.mkdir(parents=True, exist_ok=False)
    (run/"检索记录.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows, checks = report["candidates"], report["checks"]
    n = sum(c["ok"] for c in checks)
    lines = ["# 科研基本功 · 历年选文待核读", "",
             f'{report["start"]} 至 {report["end"]} 年。{n}/{len(checks)} 次题名查询成功。去重后有 {len(rows)} 条线索。',
             f'本目录历次检索中首次出现 {len(report["first_seen"])} 条，已在各组前排标出。首次检出日期与发表日期无关。',
             f'各刊每个检索词仅取相关度靠前的 {report["limit"]} 条，可能漏检或误选。仅供选文，未核读、未上站。', "",
             "先看能解决哪个具体问题，再核实文章、更正或撤稿情况、原文依据与适用范围。每篇另写本站例子。", ""]
    if n < len(checks):
        failed = [c["journal"] + " / " + c["term"] for c in checks if not c["ok"]]
        lines += ["本轮未完成的检索有 " + "、".join(failed) + "。请保留以前的清单。", ""]
    for group, _, _ in TOPICS.values():
        group_rows = [r for r in rows if r["group"] == group]
        if not group_rows:
            continue
        lines += [f"## {group}（{len(group_rows)} 条）", ""]
        group_rows.sort(key=lambda row: row["doi"] in seen)
        for r in group_rows:
            title = re.sub(r"([\\\[\]\x60*_])", r"\\\1", escape(r["title"]))
            flag = "首次检出 · " if r["doi"] not in seen else ""
            lines.append(f'- [ ] {flag}{r["journal"]} · {r["date"]} · [{title}]({r["url"]}) · {r["doi"]}')
        lines += [""]
    (run/"待核读清单.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--start-year", type=int, default=1990)
    parser.add_argument("--end-year", type=int, default=datetime.now(daily.ZONE).year - 1)
    parser.add_argument("--topic", action="append", choices=TOPICS)
    args = parser.parse_args()
    dest = private_folder(args.output_dir)
    craft, weekly = [json.loads((daily.DATA/file).read_text(encoding="utf8"))
                     for file in ("research-craft.json", "research-ai-weekly.json")]
    result = discover(craft, weekly, args.start_year, args.end_year, list(dict.fromkeys(args.topic or TOPICS)))
    print(save(result, dest))
    if not all(c["ok"] for c in result["checks"]):
        raise SystemExit("有检索未完成。请查看本次记录，已保留上次清单。")


if __name__ == "__main__":
    main()
