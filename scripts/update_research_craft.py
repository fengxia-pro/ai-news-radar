"""Public journal discovery for 科研基本功. Do not modify signed-off editorial entries."""
from __future__ import annotations

from datetime import datetime, timezone, date, timedelta
from html import unescape
import json
from pathlib import Path
import re
import time
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

import requests

DATA = Path(__file__).resolve().parents[1] / "data"
ZONE = ZoneInfo("America/New_York")
WINDOW = 28
HEADERS = {"User-Agent": "AIResearchRadar/1.0 (+https://fengxia-pro.github.io/ai-news-radar/)"}
# Check the actual container title, DOI family and publication date of each record.
JOURNALS = {
    "Nature": ("1476-4687", r"10\.1038/(?:d41586|s41586)-", "nature"),
    "Nature Methods": ("1548-7091", r"10\.1038/s41592-", "nmeth"),
    "Nature Biotechnology": ("1546-1696", r"10\.1038/s41587-", "nbt"),
    "Nature Biomedical Engineering": ("2157-846X", r"10\.1038/s41551-", "natbiomedeng"),
    "Science": ("1095-9203", r"10\.1126/science\.", "science"),
    "Science Advances": ("2375-2548", r"10\.1126/sciadv\.", "sciadv"),
}
# Specific tasks, not a broad match on "How", "nature", "research" or "method".
RULES = [
    ("组会与指导", r"undergraduates?.{0,35}communicating science|teaching (?:science|research) communication"),
    ("投稿与审稿", r"peer[ -]review(?:ing|ers?)?\b|reviewer (?:reports?|comments?|feedback)|rebuttal letter|"
     r"writing a (?:paper|review)|appealing a decision|respond(?:ing)? to (?:the )?reviewers|"
     r"(?:write|writing|publish|publishing|revise|revising|submit|submitting|reviewing) (?:a |your |an? scientific )?(?:scientific |research )?(?:paper|manuscript|abstract)\b|"
     r"authorship (?:practices|disputes|credit|guidelines|decisions)|(?:make|credit) experimental contributions|"
     r"researchers?.{0,24}credit|the good referee|predatory journals?"),
    ("图表与数据", r"data (?:visuali[sz]ation|sharing|availability|management plan|presentation)|"
     r"(?:sharing|share|visuali[sz]e|annotate) (?:your |research |scientific )?data\b|"
     r"scientists should still avoid red.green|(?:improve|design|make|making|preparing|create|readable) (?:better |accessible |scientific )?(?:figures|graphs|color maps)|"
     r"figure preparation|points of view:|points of significance:|statistical reporting|error bars|communicating science|science communication"),
    ("实验设计", r"(?:how to|guide to|best practices (?:in|for)|robust|improving|principles of) (?:plan |planning |design |designing )?(?:experimental design|experiments|reproducible research|replication|reproducibility)|"
     r"reproducibility (?:checklist|in science)|pre-?registration of (?:studies|experiments|research)|"
     r"biological (?:and|vs\.?|versus) technical replicates|statistical (?:power|pitfalls|mistakes)|sample size (?:calculation|planning)|"
     r"designing (?:a )?(?:good|better|reproducible) experiment"),
    ("组会与指导", r"\blab(?:oratory)? meetings?\b|research (?:mentors?|mentoring|mentorship|supervisors?)\b|"
     r"(?:ph\.?d\.?|postdoctoral|graduate|doctoral|student) (?:mentors?|mentoring|supervision|supervisors?|advisers?|advisors?)|"
     r"(?:supervising|mentoring|guiding|supporting) (?:a |your )?(?:students|trainees|phds|postdocs|graduate students)|"
     r"(?:running|managing|starting|setting up|leading|building) (?:my |a |your |a research )?(?:lab\b|research group)|"
     r"lab (?:culture|leadership|management)|how to (?:become|be|find) a (?:better |good |great )?(?:mentor|supervisor)|"
     r"early.career researchers.{0,45}research autonomy|impost[oae]r syndrome|grief in academia"),
]
EXCLUDE = re.compile(r"(?:correction|erratum|retraction|addendum|expression of concern|obituary|podcast|daily briefing|"
                     r"author reply|retracted article|editorial note|peer review file|artificial intelligence|"
                     r"\bAI\b|\bLLMs?\b|chatgpt|generative ai|machine learning|large language model)", re.I)
ERRORS = (requests.RequestException, ValueError, IndexError, KeyError, TypeError, AttributeError, ET.ParseError)


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def classify(title):
    if EXCLUDE.search(title):
        return None
    return next((topic for topic, pattern in RULES if re.search(pattern, title, re.I)), None)


def candidate(journal, doi, title, published, first, today):
    doi = str(doi).strip().lower()
    title = " ".join(unescape(re.sub(r"<[^>]+>", "", title)).split())
    if not first <= published <= today or not 8 <= len(title) <= 320:
        return None
    if not re.fullmatch(JOURNALS[journal][1] + r"[a-z0-9][a-z0-9.-]*[a-z0-9]", doi):
        return None
    topic = classify(title)
    if not topic:
        return None
    url = ("https://www.nature.com/articles/" + doi.split("/")[1] if doi.startswith("10.1038/")
           else "https://www.science.org/doi/" + doi)
    return dict(id="craft-" + doi.replace("/", "-"), group=topic, journal=journal, date=published.isoformat(),
                title=title, doi=doi, url=url)


def get(url, params=None):
    r = requests.get(url, params=params, timeout=(4, 10), headers=HEADERS, allow_redirects=False)
    if r.status_code != 200 or not 0 < len(r.content) <= 4_000_000:
        raise ValueError("unavailable publication source")
    return r


def crossref(journal, first, today, request=get):
    code = JOURNALS[journal][0]
    url = f"https://api.crossref.org/journals/{code}/works"
    params = {"filter": f"from-pub-date:{first},until-pub-date:{today},type:journal-article",
              "select": "DOI,title,container-title,published,published-online,published-print", "rows": 900}
    data = request(url, params).json()["message"]
    rows = data["items"]
    if not rows or len(rows) < data["total-results"]:
        raise ValueError("empty or incomplete journal response")
    parsed, found = 0, []
    for item in rows:
        if journal not in item.get("container-title", []) or not item.get("title"):
            continue
        published = item.get("published-online") or item.get("published") or item.get("published-print") or {}
        parts = (published.get("date-parts") or [[]])[0]
        if len(parts) != 3 or not item.get("DOI"):
            continue
        day = date(*parts)
        if not first <= day <= today or not re.match(JOURNALS[journal][1], item["DOI"], re.I):
            continue
        parsed += 1
        record = candidate(journal, item["DOI"], item["title"][0], day, first, today)
        if record:
            found.append(record)
    if parsed == 0:
        raise ValueError("no usable records from expected journal")
    return parsed, found


def publisher(journal, first, today, request=get):
    key = JOURNALS[journal][2]
    url = (f"https://www.nature.com/{key}.rss" if journal.startswith("Nature")
           else f"https://www.science.org/action/showFeed?type=etoc&feed=rss&jc={key}")
    raw = request(url).content
    if b"<!ENTITY" in raw.upper() or b"<!DOCTYPE" in raw.upper():
        raise ValueError("unexpected XML declaration")
    parsed, found = 0, []
    for item in ET.fromstring(raw).findall(".//{*}item"):
        title = item.findtext("{*}title") or ""
        doi = item.findtext("{*}doi") or ""
        value = item.findtext("{*}date") or ""
        if not re.match(JOURNALS[journal][1], doi, re.I) or not title or not value:
            continue
        day = date.fromisoformat(value[:10])
        if first <= day <= today:
            parsed += 1
            record = candidate(journal, doi, title, day, first, today)
            if record:
                found.append(record)
    if not parsed:
        raise ValueError("no usable publisher records")
    return parsed, found


def snapshot(old, excluded=(), today=None, request=get, pause=1.5):
    today = today or datetime.now(ZONE).date()
    first = today - timedelta(days=WINDOW - 1)
    archive = old.get("discovery", {})
    seen = {str(doi).lower() for doi in excluded}
    seen.update(i["doi"].lower() for i in old["items"])
    if not old["items"] or len({i["doi"] for i in old["items"]}) != len(old["items"]):
        raise ValueError("missing or duplicate editorial DOI")
    previous = {s["journal"]: s for s in archive.get("sources", [])}
    sources, recent = [], []
    start = time.monotonic()
    for journal in JOURNALS:
        prior = previous.get(journal, {})
        info = dict(journal=journal, ok=False, mode="cached", checked_at=prior.get("checked_at"),
                    last_full_check=prior.get("last_full_check"), scanned=0)
        rows = []
        for name, reader in (("crossref", crossref), ("publisher", publisher)):
            if time.monotonic() - start > 140:
                break
            try:
                scanned, rows = reader(journal, first, today, request)
                info.update(ok=True, mode=name, checked_at=stamp(), scanned=scanned)
                if name == "crossref":
                    info["last_full_check"] = info["checked_at"]
                break
            except ERRORS as exc:
                print(f"::warning::{journal} {name} unavailable ({type(exc).__name__}).")
        # A latest-issue feed covers less than the full window. Save earlier valid matches.
        if info["mode"] != "crossref":
            for item in archive.get("items", []):
                if item["journal"] != journal:
                    continue
                verified = candidate(journal, item["doi"], item["title"], date.fromisoformat(item["date"]), first, today)
                if verified and item.get("checked_at"):
                    rows.append(dict(verified, checked_at=item["checked_at"], cached=True))
        count = 0
        for row in rows:
            if row["doi"] in seen:
                continue
            seen.add(row["doi"])
            row.setdefault("checked_at", info["checked_at"])
            recent.append(row)
            count += 1
        sources.append(info)
        print(journal, info["mode"], "scanned", info["scanned"], "matched", count, flush=True)
        if pause:
            time.sleep(pause)
    recent.sort(key=lambda i: (i["date"], i["doi"]), reverse=True)
    return dict(old, discovery=dict(attempted_at=stamp(), window_days=WINDOW, timezone=ZONE.key,
                                    start=first.isoformat(), end=today.isoformat(), sources=sources, items=recent))


def update(directory=DATA):
    path = directory / "research-craft.json"
    weekly = json.loads((directory / "research-ai-weekly.json").read_text(encoding="utf-8"))
    excluded = set()
    for item in weekly["items"]:
        excluded.add(item.get("doi") or "")
        link = item.get("url", "")
        if "nature.com/articles/" in link:
            excluded.add("10.1038/" + link.split("articles/")[-1].split("?")[0])
        if "10.1126/" in link:
            excluded.add("10.1126/" + link.split("10.1126/")[-1].split("?")[0])
    payload = snapshot(json.loads(path.read_text(encoding="utf-8")), excluded)
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)
    if not any(s["ok"] for s in payload["discovery"]["sources"]):
        raise RuntimeError("No current journal results. Retained previous dates and guides.")


if __name__ == "__main__":
    update()
