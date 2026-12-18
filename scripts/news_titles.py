"""Chinese-first headlines. Only approved, already-public titles are eligible.
No page bodies, search input, URLs, account data or secret values go to translation.
"""
import re
import time
from urllib.parse import urlsplit

CJK = re.compile(r"[\u3400-\u9fff]")
RESTRICTED = re.compile(r"@|https?://|www\.|[<>]|[\r\n]|(?:password|secret|token|key)\s*[=:]|\[redacted-", re.I)
APPROVED = frozenset("""
official_ai curated_media aibreakfast followbuilders techurls buzzing iris tophub
zeli hackernews aihubtoday aibase aihot newsnow waytoagi opmlrss
""".split())
PREFERRED = ("official_ai", "curated_media", "opmlrss", "hackernews", "techurls")
BRANDS = {
    "Gemini": ("双子座", "双子星"),
    "Claude": ("克劳德",),
    "Hugging Face": ("拥抱脸", "拥抱的脸"),
    "DeepMind": ("深度思维",),
    "Apple": ("苹果公司",),
    "Anthropic": ("人类学公司",),
    "GitHub Copilot": ("GitHub 副驾驶", "GitHub 副驾"),
    "Claude Code": ("Claude 代码", "Claude代码"),
    "Grok": ("格罗克",),
    "ChatGPT": ("聊天GPT", "聊天 GPT"),
    "GitHub Code Quality": ("GitHub 代码质量",),
    "OpenAI": ("开放人工智能公司",),
}


def needs_chinese(title):
    return bool(title and not CJK.search(title) and re.search(r"[A-Za-z]", title))


def clean_translation(title, zh):
    if not isinstance(zh, str) or not CJK.search(zh) or len(zh) > 260 or re.search(r"[\r\n<>]|https?://", zh):
        return ""
    zh = zh.strip()
    for name, errors in BRANDS.items():
        if name.lower() in title.lower():
            for bad in errors:
                zh = zh.replace(bad, name)
    if re.search(r"\bpull requests?\b", title, re.I):
        zh = zh.replace("拉取请求", "合并请求")
    if re.search(r"\bagents?\b", title, re.I):
        zh = zh.replace("AI 代理", "AI 智能体").replace("AI代理", "AI 智能体").replace("VS Code 代理", "VS Code 智能体")
    # A new release number must survive translation without rounding or substitution.
    for ver in re.findall(r"(?<![\d$€£¥])\d+(?:\.\d+){1,3}\b(?!\s*(?:million|billion|trillion|percent|%))", title, re.I):
        if ver not in zh:
            return ""
    return zh if CJK.search(zh) else ""


def fixed_title(item):
    title = item.get("title", "").strip()
    source = item.get("source", "")
    if re.fullmatch(r"v?\d+\.\d+(?:\.\d+){0,2}[\w.-]*", title, re.I) and source.endswith(" Releases"):
        return f"{source[:-9]} 更新至 {title}"
    if re.fullmatch(r"[\w.-]+\s+/\s+[\w.-]+", title):
        return "开源项目 · " + re.sub(r"\s+/\s+", " / ", title)
    return ""


def public_title(item):
    title = item.get("title", "")
    if item.get("site_id") not in APPROVED or not needs_chinese(title) or RESTRICTED.search(title) or len(title) > 480:
        return False
    try:
        u = urlsplit(item.get("url") or "")
        return bool(u.scheme in ("http", "https") and u.hostname and u.username is None and
                    not re.search(r"(?i)(token|key|secret|auth|sign|password|session)=", u.query))
    except ValueError:
        return False


def decode_group(batch, translated):
    """Never pair a translation by position alone. Reject missing/extra/duplicated markers."""
    if not batch or not translated or not isinstance(translated, str):
        return {}
    markers = list(re.finditer(r"\[\s*(\d{3})\s*\]", translated))
    if [int(m[1]) for m in markers] != list(range(101, 101 + len(batch))) or translated[:markers[0].start()].strip():
        return {}
    result = {}
    for i, (title, mark) in enumerate(zip(batch, markers)):
        end = markers[i+1].start() if i+1 < len(markers) else len(translated)
        zh = clean_translation(title, translated[mark.end():end].strip())
        if zh:
            result[title] = zh
    return result


def translate_public_titles(items, cache, translate, *, budget=600, seconds=105):
    """Share the existing service, bound total time and stop on persistent service errors."""
    stop = time.monotonic() + seconds
    waiting = {}
    for item in items:
        t = item.get("title", "").strip()
        if not public_title(item):
            continue
        if fixed_title(item) and not cache.get(t):
            cache[t] = fixed_title(item)
        zh = clean_translation(t, cache.get(t))
        if zh:
            cache[t] = zh
            continue
        cache.pop(t, None)
        sid = item.get("site_id")
        rank = PREFERRED.index(sid) if sid in PREFERRED else len(PREFERRED)
        waiting[t] = min(waiting.get(t, (999, 0)), (rank, -float(item.get("ai_score") or 0)))
    queue = sorted(waiting, key=waiting.get)[:max(0, budget)]
    misses, failures, attempts, updated = [], 0, 0, 0
    while queue and time.monotonic() < stop:
        batch = [queue.pop(0)]
        while queue and len(batch) < 8 and sum(map(len, batch)) + len(queue[0]) < 1050:
            batch.append(queue.pop(0))
        packet = "\n".join(f"[{101+i}] {t}" for i, t in enumerate(batch))
        attempts += 1
        response = translate(packet)
        decoded = decode_group(batch, response)
        cache.update(decoded)
        updated += len(decoded)
        misses.extend(t for t in batch if t not in decoded)
        failures = 0 if response else failures + 1
        if failures >= 3:
            break
        # Stop bulk calls if the service is changing its formatting.
        if not updated and attempts >= 3:
            break
    if failures < 3:
        for title in misses[:24]:
            if time.monotonic() >= stop:
                break
            attempts += 1
            zh = clean_translation(title, translate(title))
            if zh:
                cache[title] = zh
                updated += 1
                failures = 0
            else:
                failures += 1
                if failures >= 3:
                    break
    return {"attempts": attempts, "added": updated, "remaining": len(waiting) - updated}


def project(rows, translations):
    """Apply exact-title translations only. Keep stable IDs, URLs, source titles and dates."""
    for x in rows:
        t = x.get("title", "").strip()
        if not needs_chinese(t):
            continue
        zh = translations.get(t)
        if zh and CJK.search(zh):
            x.update(title_original=t, title_en=t, title_zh=zh, title_bilingual=zh + " / " + t)


def align_stories(stories, rows):
    by_id = {x["id"]: x for x in rows if x.get("id") and x.get("title_zh") and x.get("title_en")}
    for story in stories:
        primary = story.get("primary_item") or {}
        for item in [primary, *story.get("items", ())]:
            if item.get("id") in by_id:
                item["title"] = by_id[item["id"]]["title_bilingual"]
        if primary.get("id") in by_id:
            story["title"] = primary["title"]
