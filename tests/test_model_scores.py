from copy import deepcopy
from datetime import datetime, timezone
import json
from unittest.mock import Mock

import pytest
import requests

from scripts.update_model_scores import COHORTS, FIELDS, build_snapshot, refresh

NOW = datetime(2026, 9, 20, tzinfo=timezone.utc)


def previous():
    return {
        "generated_at": "2026-07-25T00:00:00Z", "items": [{"id": "old"}],
        "research_metrics": [{"id": key, "label": key, "title": key, "items": [{"model": "Old", "score": 10}]} for key in FIELDS],
    }


PINNED = {**COHORTS, "aime": ("aime-2025", "aime-2025", "AIME 2025"),
          "arc-agi": ("arc-agi-2", "arc-agi-2", "ARC-AGI 2")}


def source_html(missing=None):
    scores = [80, 81, 82, 83, 84, 85, True, 999, 0]
    models = [{"id": str(i), "name": f"Model {i}"} for i in range(len(scores))]
    rankings = [{"id": str(i), "score": score} for i, score in enumerate(scores)]
    rankings.extend([{"id": "5", "score": 99}, {"id": "unknown", "score": 100}])
    benchmarks = []
    for key, (slug, benchmark_id, label) in PINNED.items():
        if key == missing:
            continue
        cohort = {"benchmarkId": benchmark_id, "version": label, "setup": "", "unit": "%",
                  "higherIsBetter": True, "models": rankings}
        other = {**cohort, "setup": "unrelated", "models": [{"id": "1", "score": 98}]}
        benchmarks.append({"slug": slug, "cohorts": [cohort, other]})
    data = json.dumps({"models": models, "benchmarks": benchmarks})
    chunks = [data[:37], data[37:]]
    return '<div>Data as of: Sep 4, 2026</div>' + "".join(
        f'<script>self.__next_f.push({json.dumps([1, chunk])})</script>' for chunk in chunks)


def test_refresh_six_pinned_benchmarks_without_mutating_previous():
    old = previous()
    unchanged = deepcopy(old)
    result = build_snapshot(old, source_html(), NOW)
    assert old == unchanged
    assert len(result["items"]) == 30
    assert result["generated_at"] == "2026-09-20T00:00:00Z"
    assert result["updated_label"] == "Sep 4, 2026"
    for metric in result["research_metrics"]:
        assert metric["items"][0]["model"] == "Model 5"
        assert metric["items"][0]["score"] == 85
        assert metric["available_models"] == 7
        assert len(metric["items"]) == 5
        assert metric["source_field"] == PINNED[metric["id"]][1]
    assert all(item["published_at"] is None for item in result["items"])


def test_blocked_source_cannot_be_published_as_current():
    with pytest.raises(ValueError):
        build_snapshot(previous(), "<html>Blocked</html>", NOW)


@pytest.mark.parametrize("missing", list(PINNED))
def test_missing_cohort_retains_only_its_previous_capture(missing):
    old = previous()
    result = build_snapshot(old, source_html(missing=missing), NOW)
    assert result["retained_metrics"] == [missing]
    assert len(result["updated_metrics"]) == 5
    stale = next(m for m in result["research_metrics"] if m["id"] == missing)
    assert stale["generated_at"] == old["generated_at"]
    assert stale["items"] == [{"model": "Old", "score": 10}]
    assert not stale["refresh_status"]["ok"]
    assert [x["captured_at"] for x in result["items"] if x["historical"]] == [old["generated_at"]]


def test_different_year_does_not_replace_aime_2025():
    result = build_snapshot(previous(), source_html().replace("AIME 2025","AIME 2026"), NOW)
    assert result["retained_metrics"] == ["aime"]


@pytest.mark.parametrize("failure", [requests.HTTPError("403"), None])
def test_failed_refresh_keeps_original_capture_date_and_all_scores(tmp_path, failure):
    path = tmp_path / "model-scores.json"
    path.write_text(json.dumps(previous()), encoding="utf-8")
    get = Mock(side_effect=failure) if failure else Mock(return_value=Mock(text="<html>Changed layout</html>"))
    result = refresh(path, NOW, get=get)
    assert result["generated_at"] == previous()["generated_at"]
    assert result["research_metrics"] == previous()["research_metrics"]
    assert result["items"] == previous()["items"]
    assert result["refresh_status"]["ok"] is False
    assert json.loads(path.read_text(encoding="utf-8")) == result


def test_daily_refresh_runs_once_and_force_can_retry(tmp_path):
    path = tmp_path / "model-scores.json"
    path.write_text(json.dumps(previous()), encoding="utf-8")
    get = Mock(return_value=Mock(text=source_html()))
    refresh(path, NOW, get=get)
    refresh(path, NOW, get=get)
    assert get.call_count == 1
    assert json.loads(path.read_text(encoding="utf-8"))["refresh_status"]["ok"] is True
    refresh(path, NOW, force=True, get=get)
    assert get.call_count == 2


def test_early_next_day_schedule_is_allowed(tmp_path):
    path = tmp_path / "model-scores.json"
    old = previous()
    old["refresh_status"] = {"checked_at": "2026-09-19T00:05:00Z"}
    path.write_text(json.dumps(old), encoding="utf-8")
    get = Mock(return_value=Mock(text=source_html()))
    assert refresh(path, NOW, get=get)["refresh_status"]["ok"]
    assert get.call_count == 1


def test_public_automation_supplement_requires_same_task_set_and_scoring():
    html = source_html().replace("AutomationBench 1.0.6", "1.0.6 / Zapier held-out private set")
    # IDs 6 and 7 have invalid background scores. Clearing their rows makes them HTML-only candidates.
    html = html.replace(r'{\"id\": \"6\", \"score\": true}, ', '').replace(
        r'{\"id\": \"7\", \"score\": 999}, ', '')
    html += ('<article class="benchmark-card"><a href="/benchmarks/automationbench">AutomationBench 1.0.6</a>'
             '<ol class="benchmark-ranking"><li data-score="96" data-model-id="6" data-source="https://example.com" '
             'title="Private held-out 657 tasks, API mode, strict completion"></li>'
             '<li data-score="98" data-model-id="7" data-source="https://example.com" title="API mode"></li>'
             '</ol></article>')
    result = build_snapshot(previous(), html, NOW)
    work = next(m for m in result["research_metrics"] if m["id"] == "work-automations")
    assert work["items"][0]["model"] == "Model 6"
    assert work["available_models"] == 8
