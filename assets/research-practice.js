// Scientific sources and first-person accounts have different time and review rules.
window.RadarPractice = (() => {
  const title = "全球学者的 AI 科研实践";
  const sections = [["weekly","顶刊周选"],["notes","学者手记"],["reports","调查与报告"]];
  const resolve = key => sections.some(([id])=>key===id) ? key : "weekly";
  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function safeURL(value) {
    try {
      const url = new URL(value);
      if (url.protocol === "https:" && !url.username && !url.password) return url;
    } catch {}
    return null;
  }
  function link(url, text, cls) {
    const a = el("a", cls, text);
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }
  function weekly(data, now = new Date()) {
    const day = new Intl.DateTimeFormat("sv-SE", {timeZone:"America/New_York"}).format(now);
    const seen = new Set();
    return (data?.items || []).filter(x => {
      const url = safeURL(x?.url);
      const date = x?.published_date;
      if (!x?.reviewed || !url || !/^(www\.)?(nature\.com|science\.org)$/.test(url.host)) return false;
      if (!/^\d{4}-\d\d-\d\d$/.test(date) || !Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0,10)!==date) return false;
      if (date>day || Date.parse(day)-Date.parse(date)>=7*86400000 || seen.has(url.pathname)) return false;
      seen.add(url.pathname);
      return true;
    }).sort((a,b)=>(a.priority||99)-(b.priority||99)||b.published_date.localeCompare(a.published_date));
  }
  async function fetchData(url) {
    const r = globalThis.RadarCache ? await RadarCache.get(url,10000) : await fetch(url,{cache:"no-store",signal:AbortSignal.timeout?.(10000)});
    if (!r.ok) throw Error("Practice feed unavailable");
    const data = await r.json();
    if (!Array.isArray(data?.items)) throw Error("Invalid practice feed");
    return {...data, cached:r.headers.has("X-Radar-Cache")};
  }
  // The five lines are written against each paper. Never infer results from a tip.
  const briefFields = [
    ["problem", "要解决什么"],
    ["before", "以前怎么做"],
    ["gap", "难在哪里"],
    ["method", "这次怎么做"],
    ["result", "结果怎样"]
  ];
  function readingBrief(x) {
    const brief = x.reading_brief;
    if (x.group === "notes" || x.group === "reports" || !x.published_date || !x.reviewed || !brief) return null;
    const keys = [...briefFields.map(([key]) => key), "basis"];
    return keys.every(key => typeof brief[key] === "string" && brief[key].trim()) ? brief : null;
  }
  function briefPanel(brief) {
    const panel = el("dl", "practice-review practice-brief");
    panel.setAttribute("aria-label", "论文五问");
    for (const [key, label] of briefFields) {
      const row = el("div", "brief-row brief-" + key);
      row.append(el("dt", "", label), el("dd", "", brief[key]));
      panel.append(row);
    }
    return panel;
  }
  function groups(week, archive, query="") {
    const series = {weekly:weekly(week),notes:[],reports:[]};
    const key = u => u.hostname.replace(/^www\./,"")+u.pathname.replace(/\/$/,"");
    const seen = new Set(series.weekly.map(x=>key(new URL(x.url))));
    for (const x of archive?.items||[]) {
      const url = safeURL(x?.url);
      if (!url || !x.reviewed || !x.author || !x.date_label || !["notes","reports"].includes(x.group) || seen.has(key(url))) continue;
      seen.add(key(url));
      series[x.group].push(x);
    }
    const q = query.trim().toLowerCase();
    for (const [id] of sections) {
      if (q) series[id] = series[id].filter(x => {
        const brief = id === "weekly" ? readingBrief(x) : null;
        const terms = [x.author,x.field,x.title,x.title_zh,x.task,x.journal,x.article_type,x.summary,x.application,x.boundary];
        if (brief) terms.push(...briefFields.map(([key]) => brief[key]), brief.basis);
        return terms.join(" ").toLowerCase().includes(q);
      });
      if (!(id==="weekly" ? week : archive)) series[id] = null;
    }
    return series;
  }
  function intro(id,week,archive) {
    if (id==="weekly") return "Nature、Science 及子刊 · 近 7 个纽约自然日" + (week?.reviewed_at ? " · 最近检索 "+week.reviewed_at : "");
    const stamp = archive?.reviewed_at ? " · 最近整理 "+archive.reviewed_at : "";
    return (id==="notes"?"研究者亲述方法、试错与复核过程":"对照样本、使用记录和问卷结果") + stamp;
  }
  function navigation(series,id,choose) {
    const nav = el("div","reader-switch practice-switch");
    nav.setAttribute("role","group");
    nav.setAttribute("aria-label","科研实践分类");
    for (const [key,label] of sections) {
      const button = el("button","",label);
      button.type = "button";
      button.dataset.practice = key;
      button.setAttribute("aria-pressed",String(id===key));
      button.append(el("span","",String(series[key]?.length ?? "—")));
      button.addEventListener("click",()=>choose(key));
      nav.append(button);
    }
    return nav;
  }
  function emptyMessage(series,id,query) {
    if (!series[id]) return "这部分内容暂时无法加载，请稍后刷新。其他分类可继续阅读。";
    if (query.trim()) return "这里没有匹配内容。可切换到有结果的分类，或清空搜索。";
    if (id==="weekly") return "近七天暂无符合条件且已核实的文章。可以翻阅学者手记或调查与报告。";
    return "目前没有已核实的条目。";
  }
  function card(x,archive,save) {
    const article=el("article","research-ai-card practice-card");
    const top=el("div","practice-meta");
    top.append(el("span","practice-kind",x.article_type),el("span","",x.journal),el("span","practice-date",x.date_label||x.published_date));
    if (save) top.append(save);
    const h=el("h3");
    h.append(link(x.url,x.title_zh,"practice-title"));
    const body=el("div","practice-main");
    body.append(h,el("p","practice-who",[x.author,x.field,x.task].filter(Boolean).join(" · ")),el("p","practice-copy",x.summary));
    const brief=readingBrief(x);
    const review=el("div",brief ? "practice-application" : "practice-review");
    for (const [name,text] of [[x.group==="reports"?"怎样读这份调查":"可以怎样借鉴",x.application],["证据与限制",x.boundary]]) {
      if (!text) continue;
      const block=el("div");
      block.append(el("b","",name),el("p","",text));
      review.append(block);
    }
    const grid=el("div","practice-columns");
    grid.append(body,brief ? briefPanel(brief) : review);
    const foot=el("div","practice-foot");
    const details=el("details","practice-proof");
    if (brief) {
      details.append(el("summary","","借鉴建议、证据与原题"),review,
        el("b","","五问依据"),el("p","",brief.basis),
        el("b","","摘要依据"),el("p","",x.evidence_level),
        el("b","","原题"),el("p","",x.title));
    } else {
      details.append(el("summary","","原题与阅读依据"),el("p","",x.title),el("p","",x.evidence_level));
    }
    foot.append(details,link(x.url,"阅读原文 ↗","practice-read"));
    article.append(top,grid,foot);
    const pair=Array.isArray(archive?.related)?archive.related.find(p=>p.reviewed && p.for_url===x.url && safeURL(p.url)):null;
    if (pair) article.append(link(pair.url,pair.label+" ↗","practice-pair"));
    if (x.related_label && safeURL(x.related_url)?.host==="openai.com") article.append(link(x.related_url,x.related_label+" ↗","practice-pair"));
    return article;
  }
  return { title,sections,resolve,weekly,fetchData,groups,intro,navigation,emptyMessage,card };
})();
