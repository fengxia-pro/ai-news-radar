"""Classic guides remain editorial, archived search results never enter the public payload."""
from datetime import date
from copy import deepcopy
import json
import re

import pytest
import requests

from scripts import discover_craft_classics as history
from scripts import update_research_craft as daily


def data():
    return json.loads((daily.DATA / "research-craft.json").read_text(encoding="utf8"))


def record(doi="10.1038/nmeth.2659", title="Error bars", journal="Nature Methods", year=2013):
    return {"container-title": [journal], "DOI": doi, "title": [title],
            "published-online": {"date-parts": [[year, 9, 27]]}}


def parse(item, journal="Nature Methods", topic="figures"):
    return history.parse(item, journal, topic, date(1990, 1, 1), date(2025, 12, 31))


def test_historical_ids_scoped_to_journal_year_and_title():
    assert parse(record())["url"] == "https://www.nature.com/articles/nmeth.2659"
    assert parse(record("10.1038/nmeth0607-472b", "Need an error bar refresher?"))
    assert parse(record("10.1038/545158b", "PhD supervisors: invest more time", "Nature"), "Nature", "mentoring")
    assert parse(record("10.1126/science.aac4716", "Estimating the reproducibility of psychological science",
                        "Science"), "Science", "design")
    assert parse(record("10.1126/sciadv.abc1234", "Peer review reforms", "Science Advances"),
                 "Science Advances", "reviewing")
    assert parse(record("10.1038/s41592-021-00033-x"))["journal"] == "Nature Methods"
    assert parse(record(year=2026)) is None and parse(record(year=1989)) is None
    assert not parse(record("10.1038/nbt.2659"))
    assert not parse(record(journal="Nature"))
    assert not parse(record("10.1038/nmeth.2659?redirect=1"))
    assert not parse(dict(record(), **{"published-online": {"date-parts": [[2013]]}}))
    assert not parse(dict(record(), **{"update-to": [{"type": "correction"}]}))
    for title in ["Correction: Error bars", "AI for error bars", "Retraction: Error bars",
                  "Error bars with deep learning", "An unrelated paper"]:
        assert not parse(record(title=title))
    for title in ["Mentoring award 2006", "NextGen Voices: Submit Now Peer mentoring",
                  "Presynaptic supervision of cortical spine dynamics in motor learning"]:
        assert not parse(record(title=title), topic="mentoring")


def test_query_is_bounded_de_duplicates_prior_material_and_never_promotes(monkeypatch):
    monkeypatch.setattr(daily, "JOURNALS", {"Nature Methods": daily.JOURNALS["Nature Methods"]})
    original = {"items": [{"doi": "10.1038/NMETH.2659"}],
                "discovery": {"items": [{"title": "Error bars: a guide"}]}}
    weekly = {"items": [{"url": "https://www.nature.com/articles/nmeth.1233?ref=latest"}]}
    prior = deepcopy(original)
    rows = [record(), record("10.1038/nmeth.1232", "Error bars — A guide"),
            record("10.1038/nmeth.1233", "Error bars for research"), record("10.1038/nmeth.1234", "Confidence intervals"),
            record("10.1038/nmeth.1235", "Confidence intervals!"), record(year=2026)]
    calls = []

    class Response:
        def json(self):
            return {"message": {"items": rows, "total-results": 1800}}

    def get(url, params):
        calls.append((url, params))
        if len(calls) == 2:
            raise requests.Timeout()
        return Response()

    result = history.discover(original, weekly, 2000, 2025, ["figures"], get, pause=0, today=date(2026, 12, 1))
    assert [r["doi"] for r in result["candidates"]] == ["10.1038/nmeth.1234"]
    assert "summary" not in result["candidates"][0]
    assert [r["ok"] for r in result["checks"]] == [True, False, True]
    assert original == prior
    assert all(url.endswith("/1548-7091/works") and p["rows"] == history.LIMIT and
               "until-pub-date:2025-12-31" in p["filter"] for url, p in calls)
    with pytest.raises(ValueError):
        history.discover(original, weekly, 2025, 2026, ["design"], get, pause=0, today=date(2026, 12, 1))


def test_local_queue_is_private_dated_and_counts_repeats(tmp_path):
    with pytest.raises(ValueError):
        history.private_folder(daily.DATA / "history")
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    with pytest.raises(ValueError):
        history.private_folder(tmp_path / "repo" / "docs")
    row = parse(record())
    one = dict(checked_at="2026-10-20T00:00:00Z", start=2010, end=2015, candidates=[row],
               limit=history.LIMIT, checks=[dict(ok=True)])
    folder = history.save(one, tmp_path)
    assert one["first_seen"] == [row["doi"]]
    before = (folder / "待核读清单.md").read_bytes()
    two = dict(one, checked_at="2026-10-22T00:00:00Z", checks=[dict(ok=False, journal="Nature", term="error bars")])
    other = history.save(two, tmp_path)
    assert two["first_seen"] == []
    assert (folder / "待核读清单.md").read_bytes() == before
    assert "未完成" in (other / "待核读清单.md").read_text(encoding="utf8")
    with pytest.raises(FileExistsError):
        history.save(two, tmp_path)


def test_verified_guides_and_series_references_survive_daily_outage():
    d = data()
    series = d["classic_series"]
    assert date.fromisoformat(series["starts_on"]).weekday() == 0
    ids = {a["id"]: a for a in d["items"]}
    assert len(ids) == len(d["items"])
    assert not set(ids) & {"all", "classic", "latest", "year", *history.TOPICS}
    assert not {x["doi"] for x in d["items"]} & {x["doi"] for x in d["discovery"]["items"]}
    batch = series["latest_batch"]
    assert len(batch["ids"]) == len(set(batch["ids"])) > 0
    for key in batch["ids"]:
        a = ids[key]
        assert re.fullmatch("[a-z]+", key)
        assert date.fromisoformat(a["date"]).year < date.fromisoformat(batch["date"]).year
        assert all(a[k] for k in ("summary", "reader", "basis", "scene", "application", "boundary", "keywords"))
        assert a["url"] == ("https://www.nature.com/articles/" + a["doi"].split("/")[1] if
                            a["journal"].startswith("Nature") else "https://www.science.org/doi/" + a["doi"])
    assert len({r["id"] for r in series["rounds"]}) == len(series["rounds"])
    for r in series["rounds"]:
        assert re.fullmatch("[a-z]+", r["id"]) and r["theme"] and r["exercise"]
        assert len(set(r["ids"])) == len(r["ids"]) == 2
        assert all(ids[k]["date"][:4] < series["starts_on"][:4] for k in r["ids"])
    assert all(not p.get("classic_id") or p["classic_id"] in ids for p in d["reading_prompts"].values())

    def offline(*args, **kwargs):
        raise requests.ConnectionError()

    frozen = deepcopy(d)
    result = daily.snapshot(d, today=date(2027, 2, 1), request=offline, pause=0)
    assert not result["discovery"]["items"] and result["discovery"]["window_days"] == 28
    assert {k: v for k, v in result.items() if k != "discovery"} == {k: v for k, v in frozen.items() if k != "discovery"}
    assert "candidates" not in d
