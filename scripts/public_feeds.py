"""Project-specific, explicit opt-in for public feeds.

Unapproved entries, private display names, notes and htmlUrl are never passed to
the public collector. This step uses only the standard library. Feed URLs are
supplied separately, never emitted to logs, artifacts or Pages.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

APPROVED = json.loads(Path(__file__).with_name("public-feed-ids.json").read_text("utf-8"))


def approved_opml(raw):
    result = ET.Element("opml", version="2.0")
    body = ET.SubElement(result, "body")
    used = set()
    declined = 0
    if len(raw) > 2_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsupported subscription file")
    for row in ET.fromstring(raw).iter("outline"):
        url = row.get("xmlUrl", "").strip()
        if not url or url in used:
            continue
        name = APPROVED.get(hashlib.sha256(url.encode("utf-8")).hexdigest())
        if not name:
            declined += 1
            continue
        u = urlsplit(url)
        if u.scheme != "https" or u.query or u.fragment or u.username is not None or not u.hostname:
            declined += 1
            continue
        used.add(url)
        ET.SubElement(body, "outline", title=name, text=name, type="rss", xmlUrl=url)
    return ET.tostring(result, encoding="utf-8", xml_declaration=True), len(used), declined


def main():
    target = Path(sys.argv[1])
    try:
        secret = os.environ.pop("FOLLOW_OPML_B64", "")
        raw = base64.b64decode("".join(secret.split()), validate=True) if secret else Path("feeds/follow.example.opml").read_bytes()
        body, count, declined = approved_opml(raw)
    except Exception:
        print("::warning::Subscription settings unavailable; continuing with built-in public feeds.")
        body, count, declined = approved_opml(b"<opml/>")
    if count:
        with target.open("xb") as f:
            f.write(body)
    if declined or not count:
        print("::warning::No approved subscription or unapproved entries omitted.")
    print(f"Approved public subscriptions: {count}")


if __name__ == "__main__":
    main()
