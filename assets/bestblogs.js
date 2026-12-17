/* BestBlogs issues are a reading list, separate from the rolling 24-hour news feed. */
globalThis.RadarWeekly = (() => {
  "use strict";
  const site = "BestBlogs 精选周刊";
  const firstPage = 3;
  const address = /^https?:\/\/(?:www\.)?bestblogs\.dev\/(?:(?:en|zh)\/)?newsletter\/issue([1-9]\d{0,7})\/?(?:[?#].*)?$/i;
  const clean = s => typeof s === "string" ? s.replace(/\s+/g, " ").trim() : "";
  function number(item) {
    const n = item?.issue;
    if (Number.isInteger(n) && n > 0 && n < 1e8 && (item.site_id === "bestblogs" || !item.site_id)) return n;
    const fromUrl = address.exec(item?.url || item?.primary_url)?.[1];
    const fromTitle = item?.site_id === "bestblogs" && /^(?:BestBlogs(?:\.dev)?\s*)?(?:Issue|问题|第)\s*#?\s*([1-9]\d{0,7})\b/i.exec(item.title)?.[1];
    return Number(fromUrl || fromTitle) || 0;
  }
  function isIssue(item) {
    return (item?.site_id === "bestblogs" && (item.source === "Weekly Newsletter" || item.source === site))
      || address.test(item?.url) || address.test(item?.primary_url) || address.test(item?.primary_item?.url);
  }
  function dateLabel(value) {
    const m = /^(\d{2})-(\d{2})$/.exec(value);
    return m && +m[1] >= 1 && +m[1] <= 12 && +m[2] >= 1 && +m[2] <= new Date(2000, +m[1], 0).getDate() ? value : "";
  }
  function heading(value) {
    const text = clean(value);
    // Old snapshots stored the entire bilingual newsletter in title fields.
    const short = /(?:问题|Issue)\s*#\s*\d+\s*[:：]\s*(.{1,96}?)\s+BestBlogs\s*\.dev/i.exec(text)?.[1] || text;
    return short.length <= 96 && !/https?:\/\/|欢迎(?:阅读|来到)|Welcome to BestBlogs|^问题\s*\d|^Issue\s*#?\d/i.test(short)
      ? short : "";
  }
  function normalized(item) {
    const issue = number(item);
    if (!issue) return null;
    const legacyDate = /^(?:问题|Issue)\s*#?\s*\d+\s+(\d{2}-\d{2})(?:\s|$)/i.exec(item.title || "")?.[1];
    const lang = item.lang === "en" ? "en" : "zh";
    const title = heading(item.title_zh) || heading(item.title) || heading(item.title_en) || "查看本期内容";
    const note = clean(item.guide || item.summary);
    const summary = note.length <= 96 && note !== title && !/https?:\/\/|欢迎阅读|Welcome to BestBlogs|下周见/i.test(note) ? note : "";
    return {
      id: "bestblogs-" + issue, issue, site_id: "bestblogs", source: site, title, summary,
      title_en: heading(item.title_en), lang, date_label: dateLabel(item.date_label) || dateLabel(legacyDate),
      url: "https://www.bestblogs.dev/" + lang + "/newsletter/issue" + issue
    };
  }
  function collection(data, legacy = []) {
    const byNumber = new Map();
    const add = item => {
      const row = normalized(item);
      if (row && !byNumber.has(row.issue)) byNumber.set(row.issue, row);
    };
    if (Array.isArray(data?.items)) data.items.forEach(add);
    if (!byNumber.size) legacy.filter(isIssue).forEach(add);
    return {
      items: [...byNumber.values()].sort((a,b) => b.issue-a.issue).slice(0,10),
      cached: !!data?.cached, retained: data?.status === "retained", lastSuccess: data?.last_success
    };
  }
  function resolveSaved(item, collection) {
    if (!isIssue(item)) return item;
    return collection?.items?.find(x => x.issue === number(item)) || normalized(item) ||
      {id:item.id || item.url, source:site, title:"请在周刊目录中查看原文", url:"https://www.bestblogs.dev/zh/newsletter"};
  }
  const compact = s => s.toLowerCase().replace(/\s+/g,"");
  function matches(item, query) {
    const keys = [site, "Weekly Newsletter", "第" + item.issue + "期", "Issue #" + item.issue, "Issue " + item.issue,
      item.title, item.title_en, item.date_label, item.summary];
    const q = compact(query || "");
    return !q || keys.some(k => k && compact(k).includes(q));
  }
  async function load(url) {
    try {
      const r = await fetch(url, {cache:"no-store", signal:AbortSignal.timeout?.(5000)});
      if (!r.ok) return null;
      const data = await r.json();
      if (Array.isArray(data?.items)) return {...data, cached:r.headers.has("X-Radar-Cache")};
    } catch { /* A missing issue index must not block news or local bookmarks. */ }
    return null;
  }

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    node.className = cls;
    if (text) node.textContent = text;
    return node;
  }
  function issueRow(item, save) {
    const li = el("li", save ? "bb-issue bb-can-save" : "bb-issue");
    const link = el("a","bb-link");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    const meta = el("span","bb-meta");
    meta.append(el("strong","bb-number","第 " + item.issue + " 期"));
    if (item.date_label) {
      const [m,d] = item.date_label.split("-").map(Number);
      meta.append(el("span","bb-date",m + " 月 " + d + " 日"));
    }
    const main = el("span","bb-text");
    main.append(el("strong","bb-heading",item.title));
    if (item.summary) main.append(el("span","bb-guide",item.summary));
    const read = el("span","bb-action", item.lang === "en" ? "读英文原文" : "读原文");
    const arrow = el("span","bb-arrow","↗");
    arrow.setAttribute("aria-hidden","true");
    read.append(arrow);
    link.append(meta, main, read);
    li.append(link);
    if (save) {
      const button = save(item);
      button.title = site + " · 第 " + item.issue + " 期";
      li.append(button);
    }
    return li;
  }
  function jump(count) {
    const button = el("button","bb-jump",count + " 期周刊 ↓");
    button.type = "button";
    button.setAttribute("aria-label","跳到 " + count + " 期 BestBlogs 周刊");
    button.onclick = () => {
      const section = document.querySelector(".bb-weekly");
      section?.scrollIntoView({block:"start"});
      section?.focus({preventScroll:true});
    };
    return button;
  }
  function panel(items, feed = {}, save) {
    const section = el("section","bb-weekly");
    section.setAttribute("aria-label",site);
    section.tabIndex = -1;
    const header = el("div","bb-header");
    const title = el("h3","bb-title",site);
    const icon = el("span","bb-icon");
    icon.setAttribute("aria-hidden","true");
    icon.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18M7 14h4m-4 3h9"/></svg>';
    header.append(icon,title,el("span","bb-count","共 " + items.length + " 期"));
    section.append(header);
    if (feed.retained || feed.cached) {
      const stamp = new Date(feed.lastSuccess || NaN);
      const when = Number.isFinite(stamp.getTime()) ? "（上次获取于 " + stamp.toLocaleDateString("zh-CN") + "）" : "";
      section.append(el("p","bb-note",(feed.cached ? "正在阅读离线周刊" : "本次未取得新目录，保留上次周刊") + when));
    }
    function list(rows) {
      const ol = el("ol","bb-list");
      for (const item of rows) ol.append(issueRow(item,save));
      return ol;
    }
    section.append(list(items.slice(0,firstPage)));
    if (items.length > firstPage) {
      const details = el("details","bb-past");
      const toggle = el("summary","bb-toggle");
      toggle.append(el("span","bb-show","查看其余 " + (items.length-firstPage) + " 期周刊"),
                    el("span","bb-hide","收起往期"));
      details.append(toggle,list(items.slice(firstPage)));
      section.append(details);
    }
    return section;
  }
  return { site, isIssue, number, collection, resolveSaved, matches, load, panel, jump };
})();
