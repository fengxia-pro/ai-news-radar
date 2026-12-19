"""Read the owner's free, approved WeChat cards. Never fetch a WeChat article or write back.

The network step runs under isolated Python before third-party packages are installed.
The collector revalidates the staged JSON without access to either site credential.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import parse_qsl, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

UTC = timezone.utc
MAX_BYTES = 3_000_000
MAX_ITEMS = 2000
# Pin the destination without publishing the private editor's URL.
ORIGIN_SHA256 = "dd9046e966dd760d4b68dafe40c6f8e7f8674d8716bab125f40a8e3cb7b0a734"
FIELDS = {"url", "title", "topic", "summary", "kind", "published_at", "approved", "free"}
BLOCK = re.compile(
    r"[\x00-\x1f\x7f-\x9f<>\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]"
    r"|https?://|www\.|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|\b1[3-9]\d{9}\b"
    r"|(?:access[_-]?token|app[_-]?secret|password|cookie|密钥|验证码)\s*[=：:]"
    r"|\b(?:gh[pousr]_[a-z0-9]{28,}|github_pat_\w{28,}|sk-[a-z0-9_-]{30,}|bearer [a-z0-9._-]{20,})"
    r"|付费(?:阅读|查看|解锁|预览|文章|才能|后(?:可|查|阅))|需付费|购买后(?:可|查|阅)|解锁全文|付费内容|仅供试读",
    re.I,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def require(value):
    if not value:
        raise ValueError("Invalid publication data")


def stable_link(url):
    if not isinstance(url, str) or len(url) > 300:
        return False
    if re.fullmatch(r"https://mp\.weixin\.qq\.com/s/[A-Za-z0-9_-]{22}", url):
        return True
    prefix = "https://mp.weixin.qq.com/s?"
    if not url.startswith(prefix):
        return False
    fields = parse_qsl(url[len(prefix):], keep_blank_values=True)
    if [k for k, _ in fields] != ["__biz", "mid", "idx", "sn"] or url != prefix + urlencode(fields):
        return False
    patterns = [r"[a-zA-Z0-9+/]{6,48}={0,2}", r"[0-9]{5,18}", r"[1-9][0-9]?", r"[0-9a-fA-F]{32}"]
    return all(re.fullmatch(rule, val) for rule, (_, val) in zip(patterns, fields))


def unique_object(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs))
    return data


def decode(raw: bytes, now: datetime) -> dict:
    require(0 < len(raw) <= MAX_BYTES)
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    require(isinstance(data, dict) and set(data) == {"items", "version"})
    require(type(data["version"]) is int and data["version"] == 1)
    rows = data["items"]
    require(isinstance(rows, list) and len(rows) <= MAX_ITEMS)
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == FIELDS)
        require(row["approved"] is True and row["free"] is True)
        require(row["kind"] in ("长文", "图文", "短文"))
        require(stable_link(row["url"]) and row["url"] not in seen)
        seen.add(row["url"])
        for field, low, high in (("title", 1, 120), ("topic", 1, 25), ("summary", 8, 180)):
            value = row[field]
            require(isinstance(value, str) and value == value.strip() and low <= len(value) <= high)
            require(not BLOCK.search(value))
            value.encode("utf-8")
        require(not row["title"].startswith(("标题待核", "待核实", "未命名", "微信公众平台", "环境异常", "该内容已")))
        require(not row["summary"].startswith(("暂无摘要", "待核实")))
        date = row["published_at"]
        require(isinstance(date, str) and re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", date))
        require(datetime(2012, 1, 1, tzinfo=UTC) <= datetime.fromisoformat(date.replace("Z", "+00:00")) <= now)
    return data


def retrieve(origin: str, key: str) -> dict:
    require(re.fullmatch(r"https://[a-z0-9-]+\.[a-z0-9-]+\.chatgpt\.site", origin))
    require(hashlib.sha256(origin.encode("ascii")).hexdigest() == ORIGIN_SHA256)
    require(re.fullmatch(r"[!-~]{10,8192}", key))
    request = Request(origin + "/api/approved", method="GET", headers={
        "Accept": "application/json",
        "User-Agent": "Radar-publication/1.0",
        "X-Radar-Request": "approved-1",
        "OAI-Sites-Authorization": "Bearer " + key,
    })
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        require(response.status == 200 and response.geturl() == request.full_url)
        require(response.headers.get_content_type() == "application/json")
        return decode(response.read(MAX_BYTES + 1), datetime.now(UTC))


def read_approved(path: Path | None, now: datetime) -> list[dict]:
    if path is None:
        return []
    try:
        with path.open("rb") as handle:
            return decode(handle.read(MAX_BYTES + 1), now)["items"]
    except (ValueError, OSError, RecursionError):
        return []


def stage(destination: Path) -> int:
    try:
        data = retrieve(os.environ.get("RADAR_INBOX_ORIGIN", ""), os.environ.get("RADAR_INBOX_READER", ""))
        temp = destination.with_suffix(".part")
        with temp.open("x", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
        temp.replace(destination)
    except Exception:
        # Never log exceptions, headers or URLs. Keep other news and existing archives available.
        print("::warning::Approved articles unavailable or invalid. Keeping previous entries.")
        return 1
    print(f"Approved articles checked: {len(data['items'])}")
    return 0


def check_update(previous: Path, output: Path, path: Path) -> int:
    """Refuse any removal, unreviewed URL, or mismatch between desktop and legacy editions."""
    try:
        def records(directory, window):
            data = json.loads((directory / f"latest-slow-professor-{window}d.json").read_text(encoding="utf-8"))
            by_url = {item["url"]: item for item in data["items"]}
            require(len(by_url) == len(data["items"]) == data["total_items"])
            return by_url

        before = records(previous, 7)
        after = records(output, 7)
        require(after == records(output, 3))
        approved = {x["url"]: x for x in read_approved(path, datetime.now(UTC))}
        require(after.keys() == before.keys() | approved.keys())
        public = {"title": "title", "article_theme": "topic", "article_type": "kind",
                  "published_at": "published_at", "summary": "summary"}
        for url, row in after.items():
            if url in before:
                require(all(row.get(k) == before[url].get(k) for k in public))
            else:
                require(all(row[k] == approved[url][source] for k, source in public.items()))
                require(row["title_zh"] == row["title"] and row["site_id"] == "wechat_slow_professor")
                require(not {"approved", "free", "owner", "revision", "evidence", "approvedAt", "stage"} & row.keys())
        print(f"Archive verified: {len(before)} retained, {len(after) - len(before)} added.")
        return 0
    except Exception:
        # Roll back only this section, before the ordinary snapshot export validations.
        # A failure to restore both versions must still stop the publication.
        for name in ("latest-slow-professor-7d.json", "latest-slow-professor-3d.json"):
            shutil.copyfile(previous / name, output / name)
        print("::warning::Article approval or history check failed. Retained previous article editions.")
        return 0


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "check":
        raise SystemExit(check_update(*map(Path, sys.argv[2:])))
    raise SystemExit(stage(Path(sys.argv[1])))
