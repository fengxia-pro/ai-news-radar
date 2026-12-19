"""Publication boundary for the read-only collector and the small JSON-only publisher.

No external dependencies, private configuration, or execution of downloaded code.
Both jobs validate the exact same set. Never print source text or exception details.
"""
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import unquote, urlsplit

if __package__:
    from .news_titles import CJK, APPROVED
else:
    from news_titles import CJK, APPROVED

CORE = {"latest-24h", "latest-24h-all", "source-status", "daily-brief", "stories-merged", "merge-log"}
OPTIONAL = {"latest-grants-24h", "github-projects", "latest-slow-professor-7d",
            "latest-slow-professor-3d", "bestblogs-weekly", "waytoagi-7d",
            "model-scores", "book-ratings", "book-themes", "research-craft"}
PUBLIC = {n + ".json" for n in CORE | OPTIONAL}
STATE = {"archive.json", "title-zh-cache.json"}
PRIVATE = STATE | {"paid-source-state.json"}
CRITICAL = {"grant_nsfc", "grant_nsfc_guides", "grant_shuangqing", "grant_xssc", "grant_xssc_news"}
BACKUP_LABELS = {"crossref": "Crossref 题录", "rss_preview": "公开订阅，未参与排名"}
TOPICS = {"latest-grants-24h": "国自然与科研政策", "github-projects": "开源项目",
          "latest-slow-professor-7d": "慢老师文章", "latest-slow-professor-3d": "慢老师文章",
          "bestblogs-weekly": "精选周刊", "waytoagi-7d": "社区周报", "model-scores": "模型评分",
          "book-ratings": "教师书架", "book-themes": "书架专题", "research-craft": "科研基本功"}
ALLOWED_NEWS = APPROVED | {"wechat_rabbit_professor", "wechat_ai_watts", "wechat_digital_life_khazix", "wechat_slow_professor", "bestblogs"}
UNSAFE_KEY = re.compile(r"(?i)^(?:.*feed_url|feeds|opml|xmlurl|raw_body|authorization|access_token|private_key|(?:[a-z0-9_-]+[_-])?(?:api[_-]?key|cookie|secret|password|token|email)|mailbox|inbox_id|agentmail|traceback|stacktrace|password|secret|token|x_api|socialdata|tikhub)$")
SECRET = re.compile(r"(?i)(?:[?&#](?:access[_-]?token|api[_-]?key|key|token|secret|auth|signature|password|x-amz-signature|private_key|sessionid|session_key)=|https?://[^\s/?#]+:[^\s/?#]+@|\b(?:gh[pousr]_[a-zA-Z0-9]{28,}|github_pat_\w{28,}|sk-(?!(?-i:hynix-(?:[a-z0-9]+-){2,}[a-z0-9]+(?:\.html?)?(?:$|[/?#])))[a-zA-Z0-9_-]{30,})|-----BEGIN [A-Z ]*PRIVATE KEY-----|bearer [a-z0-9._-]{20,}|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b)")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$")


def require(ok, message="Invalid public snapshot"):
    if not ok:
        raise ValueError(message)


def stamp(v):
    if not isinstance(v, str) or not DATE.fullmatch(v):
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None


def http_url(value):
    if not isinstance(value, str) or re.search(r"[\x00-\x1f\\]", value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme in {"https", "http"} and bool(u.hostname) and u.username is None and not SECRET.search(unquote(value))
    except ValueError:
        return False


def public_article_url(url):
    """Keep the article identifier but discard transient reader-specific WeChat parameters."""
    if not isinstance(url, str) or not url.startswith("https://mp.weixin.qq.com/"):
        return url
    try:
        dest = urlsplit(url)
        params = [x for x in dest.query.split("&")
                  if unquote(x.partition("=")[0]).lower() not in {"sessionid", "wxdesk_comment_id"}]
        return dest._replace(query="&".join(params)).geturl()
    except ValueError:
        return ""


def allowed_public_item(sid, url, title, source):
    if sid not in ALLOWED_NEWS or not http_url(url):
        return False
    return not any(SECRET.search(unquote(s or "")) for s in (title, source))


def safe_error(detail):
    if not detail:
        return None
    msg = str(detail)
    if msg in ("原榜没有提供同版成绩", "访问受限", "来源未响应", "暂未获取", "保留上次数据", "目录格式变化"):
        return msg
    if re.search(r"\b(401|403|429)\b", msg):
        return "访问受限"
    if re.search("timeout|timed out|502|503|504|567|connect", msg, re.I):
        return "来源未响应"
    if "issue link" in msg:
        return "目录格式变化"
    return "暂未获取"


def tally(value):
    return len(value) if isinstance(value, list) else max(0, int(value or 0))


def public_status(raw, previous=None):
    """Allowlist aggregate fields. Drop subscription URLs, credentials, optional adapters and trace data."""
    previous = previous or {}
    old = {x["site_id"]: x for x in previous.get("sites", [])}
    when = raw["generated_at"]
    result = {"generated_at": when}
    for k in ("items_in_24h", "items_before_topic_filter", "fetched_raw_items", "omitted_items"):
        result[k] = tally(raw.get(k))
    sites = []
    for x in raw["sites"]:
        sid = x["site_id"]
        require(re.fullmatch("[a-z0-9_-]+", sid))
        last = old.get(sid, {})
        had_result = last.get("ok") and (sid not in CRITICAL or last.get("item_count", 1))
        past = last.get("last_success_at") or (previous.get("generated_at") if had_result else None)
        fresh = x.get("ok") is True and (sid not in CRITICAL or tally(x.get("item_count")) > 0)
        row = {"site_id": sid, "site_name": x["site_name"], "ok": x.get("ok") is True,
               "item_count": tally(x.get("item_count")), "error": None if x.get("ok") else safe_error(x.get("error") or "unknown"),
               "last_success_at": when if fresh else (past if stamp(past) else None)}
        if x.get("fallback") in BACKUP_LABELS:
            row["fallback"] = x["fallback"]
        if sid == "aihot" and row.get("fallback") == "rss_preview":
            row["unscored"] = [{"title": h["title"][:165], "url": h["url"], "published_at": h["published_at"]}
                               for h in x.get("unscored", [])[:3] if http_url(h.get("url")) and
                               stamp(h.get("published_at")) and isinstance(h.get("title"), str)]
        if x.get("partial_failures"):
            row["partial_failures"] = tally(x["partial_failures"])
        sites.append(row)
    result["sites"] = sites
    result["successful_sites"] = sum(x["ok"] for x in sites)
    result["failed_sites"] = [x["site_id"] for x in sites if not x["ok"]]
    result["zero_item_sites"] = [x["site_id"] for x in sites if x["ok"] and not x["item_count"]]
    result["critical_failures"] = [x["site_name"] for x in sites if x["site_id"] in CRITICAL and (not x["ok"] or not x["item_count"])]
    rss = raw.get("rss_opml", {})
    result["rss_opml"] = {"enabled": bool(rss.get("enabled")), **{
        k: tally(rss.get(k)) for k in ("feed_total", "effective_feed_total", "ok_feeds", "failed_feeds",
                                       "zero_item_feeds", "skipped_feeds", "replaced_feeds")}}
    for group in ("grant_policy", "slow_professor", "github_projects"):
        values = raw.get(group, {})
        result[group] = {k: tally(values[k]) for k in ("item_count", "recent_7d_count", "historical_count", "confirmed_entry_count",
                         "reference_source_count", "source_total", "ok_sources", "window_hours") if k in values}
        result[group]["enabled"] = values.get("enabled") is True
    return result


def safe_tree(value):
    if isinstance(value, dict):
        for k, v in value.items():
            require(not UNSAFE_KEY.fullmatch(k) and not SECRET.search(unquote(k)), "Private field found")
            if k in {"url", "primary_url", "article_url", "source_url", "original_url", "landing_url", "external_url"} and v:
                require(http_url(v), "Invalid publication link")
            if k == "error" and v:
                require(v == safe_error(v), "Raw error details")
            safe_tree(v)
    elif isinstance(value, list):
        for v in value:
            safe_tree(v)
    elif isinstance(value, str):
        if any(t in value for t in ("@", "=", "%", "gh", "sk-", "PRIVATE", "Bearer", "bearer")):
            require(not SECRET.search(unquote(value)), "Potentially sensitive public value")
    elif isinstance(value, float):
        require(math.isfinite(value))


def compress_errors(value):
    if isinstance(value, list):
        for x in value:
            compress_errors(x)
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "error" and v:
                value[k] = safe_error(v)
            elif isinstance(v, (list, dict)):
                compress_errors(v)


def load(folder, name):
    p = folder / (name + ".json")
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 90_000_000)
    return json.loads(p.read_text(encoding="utf-8"))


def save(folder, name, value):
    p = folder / (name + ".json")
    require(not p.is_symlink())
    compact = name in {"latest-24h-all", "stories-merged", "archive"}
    fmt = {"separators": (",", ":")} if compact else {"indent": 2}
    extra = "\n" if name in {"book-ratings", "book-themes", "model-scores", "research-craft", "bestblogs-weekly"} else ""
    p.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, **fmt) + extra, encoding="utf-8", newline="\n")


def date_label(item, when):
    published = stamp(item.get("published_at"))
    seen = stamp(item.get("first_seen_at"))
    if published and when - timedelta(hours=24) <= published <= when + timedelta(minutes=5):
        return "published"
    if published is None and seen and when - timedelta(hours=24) <= seen <= when + timedelta(minutes=5):
        return "discovered"
    return "unverified"


def report_news(news, status):
    now = stamp(news["generated_at"])
    tally_dates = Counter(date_label(x, now) for x in news["items"])
    news["time_counts"] = {k: tally_dates[k] for k in ("published", "discovered", "unverified")}
    status["translation"] = {
        "english": sum(bool(x.get("title_en")) for x in news["items"]),
        "pending": sum(not CJK.search(x.get("title_zh") or x["title"]) for x in news["items"]),
    }
    news["critical_failures"] = status.get("critical_failures", [])
    news["failed_sources"] = len(status["failed_sites"])


def valid_section(key, obj):
    if key == "latest-grants-24h" and "calls" in obj:
        if __package__:
            from .funding_calls import verify
        else:
            from funding_calls import verify
        verify(obj["calls"])
    if key in ("book-ratings", "book-themes"):
        return bool(obj["topics"]) and any(x.get("books") for x in obj["topics"])
    if key == "waytoagi-7d":
        return bool(obj["updates_7d"]) and not obj.get("has_error")
    if key == "model-scores":
        return {m["id"] for m in obj["research_metrics"] if m.get("items")} == {
            "gpqa", "aime", "arc-agi", "work-automations", "computer-use", "terminal-use"}
    if key == "research-craft":
        return bool(obj["items"]) and "discovery" in obj
    return isinstance(obj.get("items"), list) and bool(obj["items"]) and (
        key == "bestblogs-weekly" or obj["total_items"] == len(obj["items"]))


def preserve_sources(key, new, old, status):
    if key not in ("latest-grants-24h", "github-projects"):
        return
    failed = {x["site_id"] for x in new["sources"] if not x.get("ok")}
    if key == "latest-grants-24h":
        failed.update(x["site_id"] for x in new["sources"] if x["site_id"] in CRITICAL and not x.get("item_count"))
    sites = {x["site_id"]: x for x in status["sites"]}
    seen = {x.get("url") for x in new["items"]}
    for source in new["sources"]:
        site = sites.get(source["site_id"], {})
        source["last_success_at"] = site.get("last_success_at")
        if site.get("fallback"):
            source["fallback"] = site["fallback"]
    if not failed:
        return
    prior = {x.get("url"): x for x in old["items"]}
    for x in new["items"]:
        if x.get("site_id") in failed and x.get("url") in prior:
            x["retained_at"] = prior[x["url"]].get("retained_at") or old["generated_at"]
    for item in old["items"]:
        if item.get("site_id") not in failed or not item.get("url") or item["url"] in seen:
            continue
        saved = item.get("retained_at") or old["generated_at"]
        new["items"].append({**item, "retained_at": saved})
        seen.add(item["url"])
    new["total_items"] = len(new["items"])


def keep_previous_heads(previous_news, previous_status, status):
    # An outage never turns old headlines into today's news.
    summaries = {}
    for sid in status["failed_sites"]:
        if sid not in ALLOWED_NEWS or sid == "bestblogs":
            continue
        rows = [x for x in previous_news.get("items", []) if x.get("site_id") == sid and http_url(x.get("url"))]
        if rows:
            summaries[sid] = {"as_of": previous_news["generated_at"], "items": [
                {"title": (x.get("title_zh") or x["title"])[:140], "url": x["url"]} for x in rows[:3]]}
        elif sid in previous_status.get("previous_headlines", {}):
            summaries[sid] = previous_status["previous_headlines"][sid]
    if summaries:
        status["previous_headlines"] = summaries


def check_public(folder, previous=None, now=None):
    entries = list(folder.iterdir())
    require({p.name for p in entries} == PUBLIC and all(p.is_file() and not p.is_symlink() for p in entries),
            "Unexpected or missing publication file")
    doc = {k: load(folder, k) for k in sorted(CORE | OPTIONAL)}
    for name, data in doc.items():
        try:
            safe_tree(data)
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from None
    news, status = doc["latest-24h"], doc["source-status"]
    created = stamp(news["generated_at"])
    require(created and -300 <= ((now or datetime.now(timezone.utc)) - created).total_seconds() <= 3600,
            "Stale or future-dated collection")
    if previous is not None:
        require(created > stamp(load(previous, "latest-24h")["generated_at"]), "Snapshot did not advance")
    require(all(doc[k]["generated_at"] == news["generated_at"] for k in CORE), "Mixed collection dates")
    require(news.get("window_hours") == 24 and news["items"] and
            news["total_items"] == len(news["items"]) and news["items"] == news["items_ai"] and
            news["total_items"] == status["items_in_24h"], "Headline counts or mirror are inconsistent")
    require(news["all_mode_data_url"] == "data/latest-24h-all.json" and news["stories_data_url"] == "data/stories-merged.json")
    all_news = doc["latest-24h-all"]
    require(len(all_news["items_all"]) == all_news["total_items_all_mode"] == news["total_items_all_mode"])
    require(len(all_news["items_all_raw"]) == all_news["total_items_raw"] == news["total_items_raw"])
    for name, rows, total in [("stories-merged", "stories", "total_stories"),
                              ("merge-log", "events", "total_events"), ("daily-brief", "items", "total_items")]:
        require(isinstance(doc[name][rows], list) and len(doc[name][rows]) == doc[name][total], "Inconsistent edition counts")
    ids = {x["site_id"] for x in status["sites"]}
    require(len(ids) == len(status["sites"]) and CRITICAL <= ids, "Missing or duplicate source status")
    if previous is not None:
        previous_ids = {x["site_id"] for x in load(previous, "source-status")["sites"]}
        require(len(ids & previous_ids) >= len(previous_ids) * 0.8, "Unexpected drop in source coverage")
    canonical = public_status(status, status)
    require(all(status.get(k) == v for k, v in canonical.items()) and
            not (set(status) - set(canonical) - {"translation", "previous_headlines", "held_sections"}),
            "Unapproved or inconsistent status fields")
    expected = dict(news)
    report_news(expected, canonical)
    require(expected == news and status.get("translation") == canonical["translation"], "Inconsistent freshness or translation counts")
    require(doc["stories-merged"]["stories"] and doc["daily-brief"]["items"])
    require(status["sites"] and status["successful_sites"] == sum(s["ok"] is True for s in status["sites"]))
    require(status["successful_sites"] >= len(status["sites"]) / 2, "Widespread source outage")
    require(all(not isinstance(n, (dict, list, str)) for n in status["rss_opml"].values()), "Subscription metadata exposed")
    require(any(date_label(x, created) == "published" for x in news["items"]), "No dated news in 24 hours")
    require(all(x.get("title") and http_url(x.get("url")) and x.get("site_id") in ALLOWED_NEWS
                for k in (news["items"], doc["latest-24h-all"]["items_all_raw"], doc["latest-24h-all"]["items_all"]) for x in k),
            "Unexpected news source or link")
    require(all(valid_section(k, doc[k]) for k in OPTIONAL), "Incomplete optional section")
    for row in status["sites"]:
        if row.get("last_success_at"):
            success = stamp(row["last_success_at"])
            require(success and success <= created, "Invalid source timestamp")
    print(f"Verified {len(entries)} files, {news['total_items']} articles, {len(status['failed_sites'])} source failures")
    return doc


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(raw, previous, state):
    """Take a known-good baseline. A missing cache is never a reason to erase history."""
    previous.mkdir(parents=True, exist_ok=False)
    require(all((raw / f).is_file() for f in PUBLIC))
    for name in PUBLIC:
        shutil.copyfile(raw / name, previous / name)
    save(previous, "_baseline", {p.name: digest(p) for p in raw.iterdir() if p.is_file()})
    current = load(raw, "latest-24h")["generated_at"]
    try:
        saved = load(state, "index")
        require(saved["generated_at"] == current)
        for name in STATE:
            file = state / name
            require(file.is_file() and not file.is_symlink() and file.stat().st_size < 90_000_000)
            require(digest(file) == saved[name])
        shutil.copyfile(state / "archive.json", raw / "archive.json")
        titles = load(raw, "title-zh-cache")
        titles.update(load(state, "title-zh-cache"))
        save(raw, "title-zh-cache", titles)
        print("Restored matching public deduplication state")
    except (KeyError, ValueError, TypeError, OSError):
        # Reuse yesterday's first-seen markers when the optional accelerator is cold.
        past = load(raw, "archive")
        items = {x["id"]: x for x in past.get("items", []) if x.get("site_id") in ALLOWED_NEWS}
        for x in load(raw, "latest-24h-all")["items_all_raw"]:
            if x.get("site_id") in ALLOWED_NEWS:
                items[x["id"]] = x
        past["items"] = list(items.values())
        past["total_items"] = len(items)
        save(raw, "archive", past)
        print("Using published baseline and last public edition")


def remember(raw, state):
    """Cache only deduplication state for public stories. No credentials, errors or configuration."""
    state.mkdir(parents=True, exist_ok=True)
    news = load(raw, "latest-24h")
    past = load(raw, "archive")
    prior = load(raw, "title-zh-cache")
    keys = ("site_id", "site_name", "id", "title", "source", "url", "published_at", "first_seen_at", "last_seen_at")
    public = [{k: x.get(k) for k in keys} for x in past["items"]
              if allowed_public_item(x.get("site_id"), x.get("url"), x.get("title"), x.get("source"))]
    titles = {row["title"]: prior[row["title"]] for row in public if row["title"] in prior}
    # Missing cache entries are recoverable from the immutable seed and yesterday's edition.
    data = {"generated_at": news["generated_at"], "total_items": len(public), "items": public}
    safe_tree(data)
    for k, v in titles.items():
        safe_tree(k)
        safe_tree(v)
    save(state, "archive", data)
    save(state, "title-zh-cache", titles)
    save(state, "index", {"generated_at": news["generated_at"], **{name: digest(state / name) for name in STATE}})


def export(raw, previous, folder):
    """Hold broken optional sections back; each has its own check time."""
    baseline = load(previous, "_baseline")
    for path in raw.iterdir():
        if path.name in PUBLIC | PRIVATE:
            continue
        require(path.is_file() and not path.is_symlink() and path.name in baseline and digest(path) == baseline[path.name],
                "An unapproved file was added or changed; manual review required")
    require(set(baseline).issubset({p.name for p in raw.iterdir()}), "Unexpected removal")
    folder.mkdir(parents=True, exist_ok=False)
    docs = {n: load(raw, n) for n in CORE}
    old = load(previous, "source-status")
    status = public_status(docs["source-status"], old)
    docs["source-status"] = status
    keep_previous_heads(load(previous, "latest-24h"), old, status)
    report_news(docs["latest-24h"], status)
    held = {}
    for k in sorted(OPTIONAL):
        last = load(previous, k)
        try:
            obj = load(raw, k)
            require(valid_section(k, obj))
            if k in {"github-projects", "latest-grants-24h"}:
                require(stamp(obj["generated_at"]) >= stamp(last["generated_at"]))
                preserve_sources(k, obj, last, status)
            if k == "latest-grants-24h" and last.get("calls"):
                require(obj.get("calls") and stamp(obj["calls"]["checked"]) >= stamp(last["calls"]["checked"]))
            if k == "research-craft":
                require({x["id"] for x in last["items"]} <= {x["id"] for x in obj["items"]})
            compress_errors(obj)
            safe_tree(obj)
            unchanged = obj == last and k != "latest-slow-professor-3d"
            if k == "model-scores":
                refresh = obj.get("refresh_status") or {}
                checked = stamp(refresh.get("checked_at"))
                # A manual rerun on the same UTC day intentionally reuses a successful daily check.
                same_day = checked and checked.astimezone(timezone.utc).date() == stamp(status["generated_at"]).astimezone(timezone.utc).date()
                unchanged = not refresh.get("ok") or not same_day
            if unchanged:
                held[k] = TOPICS[k]
        except (ValueError, TypeError, KeyError, OSError, AttributeError):
            obj = last
            compress_errors(obj)
            held[k] = TOPICS[k]
        docs[k] = obj
    if held:
        status["held_sections"] = sorted(set(held.values()))
        print("::warning::Retained previous edition for " + ", ".join(sorted(held)))
    if status["critical_failures"]:
        print("::warning::Priority funding source missing; review source status.")
    if not status["rss_opml"]["enabled"]:
        print("::warning::Public subscriptions unavailable.")
    if status["translation"]["pending"]:
        print("::warning::Pending translations: " + str(status["translation"]["pending"]))
    for k, v in docs.items():
        save(folder, k, v)
    check_public(folder, previous)


def publish(folder, destination):
    check_public(folder, destination)
    for name in sorted(PUBLIC):
        path = destination / name
        require(path.is_file() and not path.is_symlink())
        shutil.copyfile(folder / name, path)


if __name__ == "__main__":
    commands = {"prepare": prepare, "export": export, "remember": remember, "publish": publish}
    try:
        commands[sys.argv[1]](*(Path(p) for p in sys.argv[2:]))
    except Exception as exc:
        # Errors from untrusted content, user configuration or URLs must not reach Actions logs.
        if type(exc) is ValueError and re.fullmatch(r"[A-Za-z0-9 :;._-]{1,130}", str(exc)):
            print("::error::" + str(exc))
        else:
            print("::error::Invalid or incomplete data. Preserving the last publication.")
        raise SystemExit(1) from None
