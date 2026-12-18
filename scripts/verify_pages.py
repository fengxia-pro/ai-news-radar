"""Verify the published bytes independently of a successful git push."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import sys
import time
from urllib.request import Request, urlopen

if __package__:
    from .public_snapshot import stamp, require, http_url
else:
    from public_snapshot import stamp, require, http_url

ROOT = "https://fengxia-pro.github.io/ai-news-radar/"
CHECKS = ("", "app/", "assets/app.js", "app/mobile.js", "assets/reader-utils.js",
          "app/reader-cache.js", "app/bookmarks.js", "app/sw.js", "data/latest-24h.json", "data/source-status.json")


def retrieve(path):
    request = Request(ROOT + path + "?edition=" + str(time.time_ns()),
                      headers={"Cache-Control": "no-cache", "User-Agent": "AI-News-Radar/reader-check"})
    with urlopen(request, timeout=12) as response:
        require(response.status == 200 and response.geturl().startswith(ROOT))
        body = response.read(16_000_001)
        require(len(body) <= 16_000_000)
        return body.decode("utf-8-sig")


def verify(expected, read=retrieve):
    with ThreadPoolExecutor(5) as pool:
        files = dict(zip(CHECKS, pool.map(read, CHECKS)))
    for page in ("", "app/"):
        require("AI+科研雷达" in files[page] and "reader-utils.js" in files[page])
    require("loadNewsData" in files["assets/app.js"] and "RadarSaved" in files["app/mobile.js"])
    require("RadarReader" in files["assets/reader-utils.js"])
    require("RadarCache" in files["app/reader-cache.js"] and "RadarSaved" in files["app/bookmarks.js"])
    require("reader-cache.js" in files["app/sw.js"] and "bookmarks.js" in files["app/"])
    data = json.loads(files["data/latest-24h.json"])
    status = json.loads(files["data/source-status.json"])
    require(data["generated_at"] == status["generated_at"] == expected)
    require(stamp(expected) and -300 <= (datetime.now(timezone.utc) - stamp(expected)).total_seconds() <= 86400)
    require(data["total_items"] == len(data["items"]) > 0 and status["items_in_24h"] == data["total_items"])
    require(all(http_url(row.get("url")) and row.get("title") for row in data["items"]))
    require(not any(isinstance(n, (list, dict, str)) for n in status["rss_opml"].values()))
    print(f"Confirmed published reader: {data['total_items']} stories, generated {expected}")
    return True


if __name__ == "__main__":
    wanted, tries = sys.argv[1], min(30, max(1, int(sys.argv[2])))
    require(stamp(wanted))
    for attempt in range(tries):
        if attempt:
            time.sleep(15)
        try:
            if verify(wanted):
                raise SystemExit(0)
        except Exception:
            print("Waiting for a consistent edition on both reader URLs.", flush=True)
    raise SystemExit("The public edition could not be verified. Inspect the Pages deployment; do not repeat collection.")
